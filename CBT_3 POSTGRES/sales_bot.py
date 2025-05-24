
import logging
from langchain_community.llms import Ollama
from langchain_core.prompts import ChatPromptTemplate
from sqlalchemy.sql import text

logger = logging.getLogger(__name__)

class SalesBot:
    def __init__(self):
        self.llm = Ollama(model="llama3")
        self.prompt = ChatPromptTemplate.from_template(
            """
            You are a helpful assistant that converts natural language queries into SQL for a sales database.
            The database has a Customer table with columns: CustomerID, CustomerCode, CustomerName, City, IsActive, IsDelete.
            Generate a safe SQL query based on the user's input. Avoid SQL injection and dangerous operations (e.g., DROP, DELETE).
            Return the SQL query as a string. If the query is a greeting or unclear, return a friendly message.
            User query: {query}
            """
        )

    async def query(self, user_message: str) -> dict:
        try:
            # Generate SQL using LLM
            chain = self.prompt | self.llm
            sql_query = chain.invoke({"query": user_message}).strip()

            # Check if response is a greeting or non-SQL
            if not sql_query.lower().startswith("select"):
                return {"response": sql_query, "data": []}

            # Execute SQL query
            from app1 import DatabaseManager  # Import here to avoid circular import
            with DatabaseManager.get_connection() as conn:
                result = conn.execute(text(sql_query))
                rows = result.fetchall()
                columns = result.keys()
                data = [dict(zip(columns, row)) for row in rows]

            response_message = f"Found {len(data)} records matching your query."
            return {"response": response_message, "data": data}
        except Exception as e:
            logger.error(f"Query processing failed: {e}")
            return {"response": f"Error processing query: {str(e)}", "data": []}
