import os
import logging
import re
import time
import json
import csv
import base64
from io import StringIO
from typing import Dict, Any, Optional, TypedDict
from contextlib import contextmanager
from dotenv import load_dotenv
from flask import Flask, request, jsonify
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.security import check_password_hash, generate_password_hash
import pandas as pd
from datetime import datetime, timedelta
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from langchain_ollama import OllamaLLM
from langchain_community.utilities import SQLDatabase
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langgraph.graph import StateGraph, END
from flask_cors import CORS
from flask_limiter import Limiter
import jwt

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler()]
)
logger = logging.getLogger(__name__)

# Configuration
CONFIG = {
    "MAX_SQL_ATTEMPTS": 3,
    "MAX_REQUESTS_PER_MINUTE": 10,
    "DB_CONNECTION_TIMEOUT": 10,
    "SESSION_SECRET_KEY": os.getenv("SESSION_SECRET_KEY", "supersecretkey"),
    "PAGINATION_OPTIONS": [10, 20, 50, 100],
    "DEFAULT_PAGE_SIZE": 20,
    "MAX_QUERY_LENGTH": 500,
    "SQL_QUERY_TIMEOUT": 30,
    "JWT_SECRET": os.getenv("JWT_SECRET", "846c3787dc1bbe450c4298894c2023da9b03bca42308ccae47c9c64fa7c1b9e7d6d565b02f4ac435aad60e3d0120c9e293c9b502dd483b9a435bbf15f9cc8f89"),
    "ALLOWED_ORIGINS": os.getenv("ALLOWED_ORIGINS", "http://localhost:*,http://127.0.0.1:*,http://localhost:5500,http://127.0.0.1:5500,http://localhost:5501,http://127.0.0.1:5501").split(",")
}

# Database Schema Description
SCHEMA_DESCRIPTION = """
Database Schema Description (Indian Sales & Distribution System)
Core Tables:
- public.customer (CustomerID: integer, CustomerCode: varchar(50), CustomerName: varchar(100), City: varchar(100), IsActive: boolean, IsDelete: boolean, UserID: integer)
- Product (ProductID: integer, ProductCode: varchar(50), ProductDescription: text, ProductName: varchar(100), IsActive: boolean, UserID: integer)
- Route (RouteID: integer, RouteCode: varchar(50), RouteName: varchar(100), UserID: integer)
- Branch (BranchID: integer, BranchCode: varchar(50), BranchName: varchar(100), UserID: integer)
- QueryHistory (HistoryID: serial, UserID: integer, QueryText: text, SQLQuery: text, Response: text, CreatedAt: timestamp)
- Users (UserID: serial, Username: varchar(50), PasswordHash: varchar(255))
"""

# Initialize Flask app
app = Flask(__name__)
app.secret_key = CONFIG["SESSION_SECRET_KEY"]
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)
CORS(app, resources={r"/*": {"origins": CONFIG["ALLOWED_ORIGINS"]}})

# Initialize rate limiter
limiter = Limiter(
    app=app,
    key_func=lambda: request.headers.get("Authorization", "anonymous"),
    default_limits=[f"{CONFIG['MAX_REQUESTS_PER_MINUTE']} per minute"]
)

# Database Manager
class DatabaseManager:
    _engine = None

    @staticmethod
    def get_engine():
        if DatabaseManager._engine is None:
            db_host = os.getenv("DB_HOST")
            db_port = os.getenv("DB_PORT", "5432")
            db_name = os.getenv("DB_NAME")
            db_user = os.getenv("DB_USER")
            db_password = os.getenv("DB_PASSWORD")
            if not all([db_host, db_name, db_user, db_password]):
                raise ValueError("Missing database credentials")
            connection_string = (
                f"postgresql+psycopg2://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"
            )
            logger.info(f"Creating engine with connection string: {connection_string}")
            DatabaseManager._engine = create_engine(
                connection_string,
                pool_size=5,
                max_overflow=10,
                pool_timeout=60,  # Increased timeout
                connect_args={"options": f"-c statement_timeout={CONFIG['SQL_QUERY_TIMEOUT'] * 1000}"}
            )
        return DatabaseManager._engine

    @staticmethod
    @contextmanager
    def get_connection():
        attempt = 0
        conn = None
        while attempt < CONFIG["MAX_SQL_ATTEMPTS"]:
            try:
                engine = DatabaseManager.get_engine()
                conn = engine.connect()
                logger.info(f"PostgreSQL connection established (attempt {attempt + 1})")
                try:
                    yield conn
                    conn.commit()
                except Exception as e:
                    logger.error(f"Error during connection usage: {e}")
                    conn.rollback()
                    raise
                finally:
                    if conn and not conn.closed:
                        try:
                            conn.close()
                            logger.info("PostgreSQL connection closed")
                        except Exception as e:
                            logger.error(f"Error closing connection: {e}")
                return
            except SQLAlchemyError as e:
                logger.warning(f"Connection attempt {attempt + 1} failed: {e}")
                attempt += 1
                if attempt >= CONFIG["MAX_SQL_ATTEMPTS"]:
                    raise ConnectionError(f"Failed to connect to PostgreSQL after {CONFIG['MAX_SQL_ATTEMPTS']} attempts: {str(e)}")
                time.sleep(1 + attempt)
            except Exception as e:
                logger.error(f"Unexpected error in connection attempt {attempt + 1}: {e}")
                raise
        raise ConnectionError("Failed to connect to PostgreSQL database after maximum attempts")

# Input Validator
class InputValidator:
    @staticmethod
    def validate_query(query: str) -> Dict[str, Any]:
        if not query or not query.strip():
            return {"valid": False, "error": "Query cannot be empty"}
        if len(query) > CONFIG["MAX_QUERY_LENGTH"]:
            return {"valid": False, "error": f"Query exceeds {CONFIG['MAX_QUERY_LENGTH']} characters"}
        sql_injection_patterns = [
            r";\s*(--|#|/\*|\*/)",
            r"\b(ALTER|CREATE|DELETE|DROP|EXEC(UTE)?|INSERT|MERGE|UPDATE|UNION)\b",
            r"\b(SLEEP|WAITFOR|DELAY|BENCHMARK)\b",
            r"\b(XP_|SP_|PG_)\w+\b",
            r"[\x00-\x1F\x7F-\x9F]"
        ]
        prompt_injection_patterns = [
            r"\b(ignore|forget|disregard)\b.*\binstructions\b",
            r"\b(system|admin|root)\b.*\baccess\b",
            r"[\{\}\[\]\<\>]"
        ]
        for pattern in sql_injection_patterns + prompt_injection_patterns:
            if re.search(pattern, query, re.IGNORECASE):
                return {"valid": False, "error": "Invalid or potentially malicious query detected"}
        return {"valid": True}

# Response Formatter
class ResponseFormatter:
    @staticmethod
    def format_error(message: str, status_code: int = 400) -> Dict[str, Any]:
        return {
            "status": "error",
            "message": message,
            "code": status_code,
            "timestamp": datetime.utcnow().isoformat()
        }

    @staticmethod
    def format_success(data: Any = None, message: str = None) -> Dict[str, Any]:
        return {
            "status": "success",
            "data": data,
            "message": message,
            "timestamp": datetime.utcnow().isoformat()
        }

# LangGraph State
class GraphState(TypedDict):
    question: str
    user_id: int
    sql_query: Optional[str]
    results: Optional[list]
    response: Optional[str]
    error: Optional[str]

# SalesBot
class SalesBot:
    def __init__(self):
        self.db = SQLDatabase(DatabaseManager.get_engine())
        attempt = 0
        while attempt < CONFIG["MAX_SQL_ATTEMPTS"]:
            try:
                self.llm = OllamaLLM(model="llama3", timeout=30)
                self.llm.invoke("test")
                logger.info("Ollama LLM initialized")
                break
            except Exception as e:
                logger.warning(f"LLM initialization attempt {attempt + 1} failed: {e}")
                attempt += 1
                if attempt < CONFIG["MAX_SQL_ATTEMPTS"]:
                    time.sleep(1 + attempt)
                else:
                    raise RuntimeError(f"Failed to initialize Ollama LLM: {e}")

        self.sql_prompt = ChatPromptTemplate.from_template(
            """
            You are a SQL expert for an Indian sales distribution database using PostgreSQL. Generate a SQL query based on the user question.

            Database Schema:
            {schema}

            Rules:
            1. Only output the SQL query.
            2. Use LIMIT for pagination.
            3. Use exact table and column names from the schema.
            4. For Customer queries, include: AND IsActive = true AND IsDelete = false AND UserID = {user_id}.
            5. For Product queries, include: AND IsActive = true AND UserID = {user_id}.
            6. For Route and Branch queries, include: AND UserID = {user_id}.
            7. Use ILIKE for case-insensitive string matching.
            8. Ensure valid PostgreSQL syntax.

            Examples:
            - Question: Show active customers in Calicut
              Query: SELECT * FROM public.customer WHERE City ILIKE 'Calicut' AND IsActive = true AND IsDelete = false AND UserID = {user_id} LIMIT 20;
            - Question: Find number of active customers
              Query: SELECT COUNT(*) AS ActiveCustomers FROM public.customer WHERE IsActive = true AND IsDelete = false AND UserID = {user_id};
            - Question: Count of customers by city
              Query: SELECT City, COUNT(*) AS CustomerCount FROM public.customer WHERE IsActive = true AND IsDelete = false AND UserID = {user_id} GROUP BY City LIMIT 20;

            Question: {question}
            """
        )

        self.response_prompt = ChatPromptTemplate.from_template(
            """
            Based on the user question and SQL query results, generate a natural language response.

            Question: {question}
            SQL Query: {sql_query}
            Results: {results}

            If no results, return: "No matching records found."
            For count queries, format as: "There are {count} {subject}."
            For other queries, summarize the results concisely.
            """
        )

        self.workflow = self._build_graph().compile()

    def _build_graph(self):
        graph = StateGraph(GraphState)

        def generate_sql(state: GraphState) -> GraphState:
            try:
                chain = self.sql_prompt | self.llm | StrOutputParser()
                sql_query = chain.invoke({
                    "schema": SCHEMA_DESCRIPTION,
                    "question": state["question"],
                    "user_id": state["user_id"]
                }).strip()
                if not sql_query.lower().startswith("select"):
                    return {"error": "Only SELECT queries are allowed"}
                return {"sql_query": sql_query}
            except Exception as e:
                logger.error(f"SQL generation failed: {e}")
                return {"error": f"Failed to generate SQL: {str(e)}"}

        def execute_sql(state: GraphState) -> GraphState:
            if state.get("error"):
                return state
            try:
                results = self.db.run(state["sql_query"], fetch="all")
                results = [dict(zip([col[0] for col in self.db._cursor.description], row)) for row in results]
                return {"results": results}
            except Exception as e:
                logger.error(f"SQL execution failed: {e}")
                return {"error": f"SQL execution failed: {str(e)}"}

        def generate_response(state: GraphState) -> GraphState:
            if state.get("error"):
                return {"response": state["error"]}
            try:
                chain = self.response_prompt | self.llm | StrOutputParser()
                response = chain.invoke({
                    "question": state["question"],
                    "sql_query": state["sql_query"],
                    "results": state["results"]
                }).strip()
                return {"response": response, "results": state["results"]}
            except Exception as e:
                logger.error(f"Response generation failed: {e}")
                return {"response": f"Failed to generate response: {str(e)}"}

        graph.add_node("generate_sql", generate_sql)
        graph.add_node("execute_sql", execute_sql)
        graph.add_node("generate_response", generate_response)
        graph.set_entry_point("generate_sql")
        graph.add_edge("generate_sql", "execute_sql")
        graph.add_edge("execute_sql", "generate_response")
        graph.add_edge("generate_response", END)
        return graph

    def query(self, question: str, user_id: int) -> Dict[str, Any]:
        logger.info(f"Starting query processing: question='{question}', user_id={user_id}")
        try:
            result = self.workflow.invoke({"question": question, "user_id": user_id})
            logger.info(f"Workflow result: {result}")
            with DatabaseManager.get_connection() as conn:
                logger.info("Inserting query into QueryHistory")
                conn.execute(
                    text("""
                        INSERT INTO QueryHistory (UserID, QueryText, SQLQuery, Response, CreatedAt)
                        VALUES (:user_id, :query_text, :sql_query, :response, :created_at)
                    """),
                    {
                        "user_id": user_id,
                        "query_text": question,
                        "sql_query": result.get("sql_query", ""),
                        "response": result.get("response", ""),
                        "created_at": datetime.utcnow()
                    }
                )
                conn.commit()
                logger.info("QueryHistory insertion successful")
            return {
                "response": result.get("response", "No response generated"),
                "data": result.get("results", []),
                "sql_query": result.get("sql_query", "")
            }
        except Exception as e:
            logger.error(f"Query processing failed: {e}", exc_info=True)
            return {"response": f"Error: {str(e)}", "data": [], "sql_query": ""}

# Initialize components
sales_bot = SalesBot()
input_validator = InputValidator()

# Authentication Decorator
def require_auth(f):
    def decorated(*args, **kwargs):
        token = request.headers.get("Authorization")
        if not token:
            logger.warning("Authorization token missing")
            return jsonify(ResponseFormatter.format_error("Authorization token missing", 401)), 401
        try:
            if token.startswith("Bearer "):
                token = token[7:]
            logger.info(f"Decoding token: {token[:20]}...")  # Log partial token for security
            decoded = jwt.decode(token, CONFIG["JWT_SECRET"], algorithms=["HS256"])
            kwargs["user_id"] = decoded.get("user_id")
        except jwt.InvalidTokenError as e:
            logger.error(f"Invalid token: {e}")
            return jsonify(ResponseFormatter.format_error(f"Invalid token: {str(e)}", 401)), 401
        return f(*args, **kwargs)
    return decorated

# Utility Functions
def is_greeting(text: str) -> bool:
    greetings = ["hi", "hello", "hey", "namaste", "good morning", "good evening"]
    return any(re.search(rf"\b{greeting}\b", text, re.IGNORECASE) for greeting in greetings)

def generate_csv_base64(data: list) -> str:
    if not data:
        return ""
    output = StringIO()
    headers = list(data[0].keys())
    writer = csv.DictWriter(output, fieldnames=headers, quoting=csv.QUOTE_MINIMAL)
    writer.writeheader()
    writer.writerows(data)
    csv_string = output.getvalue()
    output.close()
    return base64.b64encode(csv_string.encode()).decode()

# API Endpoints
@app.route("/api/v1/health", methods=["GET"])
def health_check():
    try:
        with DatabaseManager.get_connection() as conn:
            result = conn.execute(text("SELECT 1")).fetchone()
            if result[0] != 1:
                raise RuntimeError("Database health check failed")
        sales_bot.llm.invoke("test")
        logger.info("Health check successful")
        return jsonify(ResponseFormatter.format_success(message="Service is healthy"))
    except Exception as e:
        logger.error(f"Health check failed: {e}", exc_info=True)
        return jsonify(ResponseFormatter.format_error(f"Service is unhealthy: {str(e)}", 503)), 503

@app.route("/api/v1/query", methods=["POST"], endpoint="query_endpoint")
@require_auth
@limiter.limit(f"{CONFIG['MAX_REQUESTS_PER_MINUTE']}/minute")
def handle_query(user_id: int):
    if not request.is_json:
        logger.error("Request must be JSON")
        return jsonify(ResponseFormatter.format_error("Request must be JSON")), 400
    data = request.get_json()
    user_message = data.get("message", "").strip()
    page = int(data.get("page", 1))
    page_size = int(data.get("page_size", CONFIG["DEFAULT_PAGE_SIZE"]))

    validation = input_validator.validate_query(user_message)
    if not validation["valid"]:
        logger.warning(f"Invalid query: {validation['error']}")
        return jsonify(ResponseFormatter.format_error(validation["error"])), 400

    try:
        start_time = time.time()
        if is_greeting(user_message):
            return jsonify(ResponseFormatter.format_success(
                message="Hello! How can I assist with your sales data?"
            ))

        result = sales_bot.query(user_message, user_id)
        results = result["data"]
        if not results:
            return jsonify(ResponseFormatter.format_success(
                message=result["response"],
                data={
                    "records": [],
                    "total_records": 0,
                    "page": 1,
                    "page_size": page_size,
                    "total_pages": 0
                }
            ))

        df = pd.DataFrame(results)
        total_records = len(df)
        total_pages = (total_records + page_size - 1) // page_size
        page = min(max(1, page), total_pages)
        start_idx = (page - 1) * page_size
        end_idx = min(start_idx + page_size, total_records)
        paginated_df = df.iloc[start_idx:end_idx]

        for col in paginated_df.columns:
            if pd.api.types.is_datetime64_any_dtype(paginated_df[col]):
                paginated_df[col] = paginated_df[col].dt.strftime("%Y-%m-%d %H:%M:%S")

        response_data = {
            "records": json.loads(paginated_df.to_json(orient="records")),
            "total_records": total_records,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
            "pagination_options": CONFIG["PAGINATION_OPTIONS"]
        }
        logger.info(f"Query processed in {time.time() - start_time:.2f}s")
        return jsonify(ResponseFormatter.format_success(
            message=result["response"],
            data=response_data
        ))
    except Exception as e:
        logger.error(f"Query error: {e}", exc_info=True)
        return jsonify(ResponseFormatter.format_error(f"Unexpected error: {str(e)}", 500)), 500

@app.route("/api/v1/query_history", methods=["GET"], endpoint="query_history_endpoint")
@require_auth
@limiter.limit(f"{CONFIG['MAX_REQUESTS_PER_MINUTE']}/minute")
def get_query_history(user_id: int):
    try:
        page = int(request.args.get("page", 1))
        page_size = int(request.args.get("page_size", CONFIG["DEFAULT_PAGE_SIZE"]))
        with DatabaseManager.get_connection() as conn:
            result = conn.execute(
                text("""
                    SELECT HistoryID, QueryText, SQLQuery, Response, CreatedAt
                    FROM QueryHistory
                    WHERE UserID = :user_id
                    ORDER BY CreatedAt DESC
                    LIMIT :limit OFFSET :offset
                """),
                {
                    "user_id": user_id,
                    "limit": page_size,
                    "offset": (page - 1) * page_size
                }
            ).fetchall()
            total_records = conn.execute(
                text("SELECT COUNT(*) FROM QueryHistory WHERE UserID = :user_id"),
                {"user_id": user_id}
            ).scalar()
            records = [dict(zip(["HistoryID", "QueryText", "SQLQuery", "Response", "CreatedAt"], row)) for row in result]
            total_pages = (total_records + page_size - 1) // page_size
            response_data = {
                "records": records,
                "total_records": total_records,
                "page": page,
                "page_size": page_size,
                "total_pages": total_pages,
                "pagination_options": CONFIG["PAGINATION_OPTIONS"]
            }
            logger.info(f"Query history retrieved for user_id={user_id}")
            return jsonify(ResponseFormatter.format_success(data=response_data, message="Query history retrieved"))
    except Exception as e:
        logger.error(f"Query history retrieval failed: {e}", exc_info=True)
        return jsonify(ResponseFormatter.format_error(f"Failed to retrieve query history: {str(e)}", 500)), 500

@app.route("/api/v1/download", methods=["POST"], endpoint="download_endpoint")
@require_auth
@limiter.limit(f"{CONFIG['MAX_REQUESTS_PER_MINUTE']}/minute")
def download_data(user_id: int):
    if not request.is_json:
        logger.error("Request must be JSON")
        return jsonify(ResponseFormatter.format_error("Request must be JSON")), 400
    data = request.get_json().get("data", [])
    if not data:
        logger.warning("No data provided for download")
        return jsonify(ResponseFormatter.format_error("No data to download")), 400
    try:
        csv_base64 = generate_csv_base64(data)
        if not csv_base64:
            logger.error("Failed to generate CSV")
            return jsonify(ResponseFormatter.format_error("Failed to generate CSV")), 500
        logger.info("CSV data generated successfully")
        return jsonify(ResponseFormatter.format_success(
            data={"csv_base64": csv_base64},
            message="CSV data generated successfully"
        ))
    except Exception as e:
        logger.error(f"CSV download failed: {e}", exc_info=True)
        return jsonify(ResponseFormatter.format_error(f"Failed to generate CSV: {str(e)}", 500)), 500

@app.route("/api/v1/auth", methods=["POST"])
def authenticate():
    if not request.is_json:
        logger.error("Request must be JSON")
        return jsonify(ResponseFormatter.format_error("Request must be JSON")), 400
    data = request.get_json()
    username = data.get("username")
    password = data.get("password")
    logger.info(f"Authenticating user: {username}")
    try:
        with DatabaseManager.get_connection() as conn:
            logger.info("Executing SELECT query on Users table")
            result = conn.execute(
                text("SELECT UserID, PasswordHash FROM Users WHERE Username = :username"),
                {"username": username}
            ).fetchone()
            if result:
                logger.info(f"User found: UserID={result[0]}")
                if check_password_hash(result[1], password):
                    user_id = result[0]
                    logger.info(f"Password verified for UserID={user_id}")
                    token = jwt.encode(
                        {"user": username, "user_id": user_id, "exp": datetime.utcnow() + timedelta(hours=24)},
                        CONFIG["JWT_SECRET"],
                        algorithm="HS256"
                    )
                    logger.info(f"JWT token generated for user_id={user_id}")
                    return jsonify(ResponseFormatter.format_success(data={"token": token}))
                else:
                    logger.warning("Password verification failed")
                    return jsonify(ResponseFormatter.format_error("Invalid credentials", 401)), 401
            else:
                logger.warning(f"No user found for username: {username}")
                return jsonify(ResponseFormatter.format_error("Invalid credentials", 401)), 401
    except SQLAlchemyError as e:
        logger.error(f"Database error during authentication: {e}", exc_info=True)
        return jsonify(ResponseFormatter.format_error(f"Authentication error: Database issue - {str(e)}", 500)), 500
    except Exception as e:
        logger.error(f"Authentication failed: {e}", exc_info=True)
        return jsonify(ResponseFormatter.format_error(f"Authentication error: {str(e)}", 500)), 500

def verify_dependencies() -> bool:
    try:
        with DatabaseManager.get_connection() as conn:
            result = conn.execute(text("SELECT 1")).fetchone()
            if result[0] != 1:
                raise ConnectionError("Database test query failed")
        sales_bot.llm.invoke("test")
        logger.info("All dependencies verified successfully")
        return True
    except Exception as e:
        logger.critical(f"Startup check failed: {e}", exc_info=True)
        return False

def validate_config():
    required_vars = ["DB_HOST", "DB_NAME", "DB_USER", "DB_PASSWORD", "JWT_SECRET"]
    missing = [var for var in required_vars if not os.getenv(var)]
    if missing:
        raise ValueError(f"Missing environment variables: {', '.join(missing)}")
    logger.info("Environment variables validated successfully")

if __name__ == "__main__":
    try:
        logger.info("Starting chatbot Backend")
        validate_config()
        if not verify_dependencies():
            raise RuntimeError("Dependency verification failed")
        port = int(os.getenv("PORT", 5000))
        app.run(host="0.0.0.0", port=port, threaded=True)
    except Exception as e:
        logger.critical(f"Application failed: {e}", exc_info=True)
        exit(1)