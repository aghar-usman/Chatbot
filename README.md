# Sales Analytics Chatbot: Text-to-SQL System

A production-grade conversational AI system that translates natural language queries into SQL and retrieves data from a PostgreSQL database. Built using LangGraph state machines and Llama 3 LLM for semantic parsing.

## 🎯 Project Overview

This chatbot enables users to query sales and distribution data using natural language instead of writing SQL. It handles multi-table queries, implements robust security measures, and provides real-time analytics through a RESTful API.

### Key Features

- **Natural Language to SQL Translation**: Ask questions in plain English, get structured database results
- **LangGraph State Machine**: 3-node orchestration workflow (generate_sql → execute_sql → generate_response)
- **Multi-Database Support**: Works with both PostgreSQL and MSSQL
- **Security Features**: SQL injection prevention (5 patterns), prompt injection detection (4 patterns), JWT authentication
- **Production Ready**: Rate limiting, pagination, query history tracking, error handling with retry logic
- **IoT Integration**: Real-time monitoring and data ingestion from external sources

## 🏗️ Architecture

### State Machine Workflow
```
User Query → Generate SQL → Execute SQL → Generate Response → Return Results
```

### Database Schema
- **Customers**: CustomerID, CustomerCode, CustomerName, City, IsActive, IsDelete
- **Products**: ProductID, ProductCode, ProductName, IsActive
- **Routes**: RouteID, RouteCode, RouteName
- **Branches**: BranchID, BranchCode, BranchName
- **QueryHistory**: Tracks all queries with timestamps and user IDs

## 🛠️ Technology Stack

- **LLM Framework**: LangChain + LangGraph for orchestration
- **Language Model**: Llama 3 (via Ollama)
- **Databases**: PostgreSQL, MSSQL (via SQLAlchemy)
- **Web Framework**: Flask with CORS support
- **Authentication**: JWT tokens (24-hour validity)
- **Rate Limiting**: Flask-Limiter (10 requests/minute per user)
- **Security**: Werkzeug password hashing, regex-based injection detection

## 📋 Requirements

```
flask
flask-cors
flask-limiter
langchain-ollama
langchain-community
langgraph
sqlalchemy
psycopg2-binary
pandas
python-dotenv
pyjwt
werkzeug
```

## ⚙️ Configuration

Create a `.env` file with the following variables:

```env
# Database Configuration
DB_HOST=your_database_host
DB_PORT=5432
DB_NAME=your_database_name
DB_USER=your_database_user
DB_PASSWORD=your_database_password

# Security
JWT_SECRET=your_jwt_secret_key
SESSION_SECRET_KEY=your_session_secret

# CORS (optional)
ALLOWED_ORIGINS=http://localhost:*,http://127.0.0.1:*
```

## 🚀 Installation & Setup

### 1. Install Ollama and Llama 3
```bash
# Install Ollama
curl -fsSL https://ollama.com/install.sh | sh

# Pull Llama 3 model
ollama pull llama3
```

### 2. Install Python Dependencies
```bash
pip install -r requirements.txt
```

### 3. Initialize Database
```bash
python csv_to_db.py  # Import initial data
```

### 4. Run the Application
```bash
python app.py
```

The server will start on `http://localhost:5000`

## 📡 API Endpoints

### 1. Authentication
**POST** `/api/v1/auth`
```json
{
  "username": "your_username",
  "password": "your_password"
}
```
Returns JWT token for authenticated requests.

### 2. Query Database
**POST** `/api/v1/query`
```json
{
  "message": "Show all customers in Calicut",
  "page": 1,
  "page_size": 20
}
```
Requires: `Authorization: Bearer <token>`

### 3. Query History
**GET** `/api/v1/query_history?page=1&page_size=20`

Requires: `Authorization: Bearer <token>`

### 4. Download Data
**POST** `/api/v1/download`
```json
{
  "data": [...]
}
```
Returns Base64-encoded CSV file.

### 5. Health Check
**GET** `/api/v1/health`

No authentication required.

## 💬 Example Queries

```
"Show all active customers in Calicut"
"How many customers do we have?"
"List customers by city"
"Show products with ProductCode starting with ABC"
"What are the top 10 customers?"
```

## 🔒 Security Features

### Input Validation
- **SQL Injection Prevention**: 5 regex patterns detect malicious SQL
- **Prompt Injection Detection**: 4 patterns catch adversarial prompts
- **Query Length Limit**: Maximum 500 characters
- **Only SELECT Queries**: Blocks INSERT, UPDATE, DELETE, DROP operations

### Authentication & Authorization
- JWT-based authentication with 24-hour token expiry
- Password hashing using Werkzeug
- User-scoped data isolation (queries filtered by UserID)

### Rate Limiting
- 10 requests per minute per user
- Prevents API abuse and DoS attacks

## 📊 Technical Specifications

| Feature | Specification |
|---------|--------------|
| State Machine Nodes | 3 (generate, execute, respond) |
| Supported Databases | PostgreSQL, MSSQL |
| Max Query Length | 500 characters |
| Pagination Options | 10, 20, 50, 100 records |
| Rate Limit | 10 requests/minute |
| JWT Token Validity | 24 hours |
| Connection Pool | 5-10 connections |
| SQL Timeout | 30 seconds |
| Max Retry Attempts | 3 |
| Adversarial Patterns | 9 (5 SQL + 4 prompt injection) |

## 📝 Prompt Engineering

The system uses structured prompts with:
- **Schema Description**: 4-table database structure
- **Few-Shot Examples**: 3 examples per query type
- **Context-Aware Rules**: Dynamic filtering based on user permissions
- **Output Parsing**: Extracts clean SQL from LLM responses

### Example Prompt Template
```
You are a SQL expert for an Indian sales distribution database.

Database Schema:
- Customer (CustomerID, CustomerCode, CustomerName, City, IsActive, IsDelete)
- Product (ProductID, ProductCode, ProductName, IsActive)

Rules:
1. Only output the SQL query
2. For Customer queries, include: AND IsActive = true AND IsDelete = false AND UserID = {user_id}
3. Use ILIKE for case-insensitive matching

Question: {user_question}
```

## 🗄️ Database Setup

### Create Tables
```sql
-- Users table
CREATE TABLE Users (
    UserID SERIAL PRIMARY KEY,
    Username VARCHAR(50) UNIQUE NOT NULL,
    PasswordHash VARCHAR(255) NOT NULL
);

-- Query History
CREATE TABLE QueryHistory (
    HistoryID SERIAL PRIMARY KEY,
    UserID INTEGER REFERENCES Users(UserID),
    QueryText TEXT NOT NULL,
    SQLQuery TEXT,
    Response TEXT,
    CreatedAt TIMESTAMP DEFAULT NOW()
);
```

### Import CSV Data
```bash
python csv_to_db.py
```
Handles batch inserts (100 rows per batch), validates data types, and logs failed rows.

## 🔧 Troubleshooting

### Ollama Connection Issues
```bash
# Check if Ollama is running
ollama serve

# Test Llama 3 availability
ollama run llama3 "test"
```

### Database Connection Errors
- Verify `.env` credentials are correct
- Check PostgreSQL is running: `systemctl status postgresql`
- Test connection: `psql -h localhost -U your_user -d your_db`

### Rate Limit Exceeded
- Wait 1 minute before retrying
- Check if multiple clients are using the same token

## 📈 Performance Optimization

- **Connection Pooling**: Reuses database connections (5-10 pool size)
- **Batch Processing**: Inserts data in 100-row batches
- **Query Timeout**: 30-second limit prevents long-running queries
- **Retry Logic**: Automatic retry with exponential backoff (3 attempts)

## 🧪 Testing

```bash
# Test health endpoint
curl http://localhost:5000/api/v1/health

# Test authentication
curl -X POST http://localhost:5000/api/v1/auth \
  -H "Content-Type: application/json" \
  -d '{"username":"test","password":"test123"}'

# Test query
curl -X POST http://localhost:5000/api/v1/query \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -d '{"message":"Show all customers"}'
```

## 📚 Project Structure

```
.
├── app.py                 # Main Flask application with LangGraph workflow
├── csv_to_db.py          # Database initialization and CSV import
├── requirements.txt       # Python dependencies
├── .env                  # Environment variables (not in repo)
├── sales_bot.log         # Application logs
├── customer_data.csv     # Sample data
└── README.md             # This file
```

## 🤝 Contributing

This is an academic project. For questions or suggestions, please open an issue.

## 📄 License

MIT License - Feel free to use for educational purposes.

## 👤 Author

**Aghar Usman Kannanthodi**
- GitHub: [@aghar-usman](https://github.com/aghar-usman)
- LinkedIn: [aghar-usmankt](https://linkedin.com/in/aghar-usmankt)
- Email: agharusman529@gmail.com

## 📖 Publications

This project is part of research published in:
- International Journal of Scientific Research in Engineering and Management (IJSREM), 2025

## 🙏 Acknowledgments

- Built using LangChain and LangGraph frameworks
- Powered by Llama 3 language model via Ollama
- Inspired by real-world sales analytics needs
