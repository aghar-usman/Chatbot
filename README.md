# ERP Self-Service Sales Data Assistant

**A natural-language-to-SQL prototype built during an internship to help internal employees retrieve sales and customer information from an ERP database.**

## Project context

Employees often need to find operational information in the ERP database, but answering a question can require knowing SQL and the database schema. This prototype explored a simpler interface: an employee asks a question in plain language, the application generates a database query, and the answer is returned as a table that can be exported to CSV.

I built this as part of my internship team and handed the working prototype over to the company. The company is continuing work on the system. This repository represents the prototype and should not be read as evidence that the system was deployed to production or that it produced a measured business impact.

## Why this project is relevant to data analytics

The project sits between operational data and the employees who need answers from it. It demonstrates work with a sales and distribution data model, translating business questions into SQL, applying basic query checks, and presenting query results in a more accessible format.

It is a data-access and analytics-tooling prototype. It does not, by itself, demonstrate a completed business analysis with validated findings or recommendations. For analyst interviews, pair this project story with a separate analysis that defines a business question, checks the data, calculates metrics, and explains an actionable finding.

## Prototype workflow

```text
Employee question
       ↓
Input checks and user context
       ↓
LLM generates PostgreSQL SQL
       ↓
SQL is executed against the configured database
       ↓
Results are summarized and returned as records
       ↓
The web interface displays a table; results can be exported as CSV
```

The main API implementation is in `CBT_3 POSTGRES/app1.py`. It uses a three-stage LangGraph workflow:

1. Generate SQL from the question and a supplied schema description.
2. Execute the generated query.
3. Summarize the returned rows in natural language.

## Features represented in the code

- Natural-language questions about sales and customer data.
- A schema-aware prompt with example PostgreSQL queries.
- Basic input checks, including a query-length limit and pattern matching for some suspicious text.
- JWT-based authentication endpoints and user ID passed into query generation.
- A per-user request limit configured with Flask-Limiter.
- Query history stored in the database.
- Paginated API responses and CSV export support.
- A simple browser chat interface in `CBT_3 POSTGRES/templates/index.html`.
- A CSV-to-PostgreSQL import utility in `CBT_3 POSTGRES/app.py`.

These are prototype features visible in the code, not a security or production-readiness certification.

## Technology

- Python and Flask
- PostgreSQL and SQLAlchemy
- LangChain and LangGraph
- Llama 3 through Ollama

During development, the team first experimented with frontier AI models and later shifted the prototype to locally served models through Ollama. The current code in this repository uses Llama 3 via Ollama; it does not contain the earlier hosted-model implementation.
- pandas
- HTML, JavaScript, and Tailwind CSS (loaded from a CDN)

## Repository map

- `CBT_3 POSTGRES/app1.py` — Flask API, authentication, input validation, query workflow, query history, and CSV response support.
- `CBT_3 POSTGRES/app.py` — PostgreSQL customer-table creation and CSV import utilities.
- `CBT_3 POSTGRES/sales_bot.py` — an earlier/smaller chatbot implementation.
- `CBT_3 POSTGRES/templates/index.html` — browser chat interface.
- `CBT_2 MSSQL` — a Git submodule entry for a separate MSSQL version; its source is not included in this repository tree.

## Current limitations and follow-up work

This is an internship prototype, so the repository needs cleanup and additional validation before it can serve as a reliable public demo or be connected to sensitive company data.

- The repository does not include a dependency lockfile, a complete schema setup script, or a clean sample database, so a fresh install is not fully reproducible from the README alone.
- The prompt in `app1.py` refers to `public.customer`, while the importer in `app.py` creates `public.customers`. Align the table names and verify the schema before running the full flow.
- The browser template calls a port and API flow that do not line up with the Flask defaults and authenticated endpoint requirements in `app1.py`. The UI/API integration needs to be aligned and tested.
- Regex checks on a user question and checking that generated SQL starts with `SELECT` are not sufficient safeguards for executing model-generated SQL. A production design should use a read-only database role, enforce time and row limits in the database, inspect generated SQL with stronger controls, and audit decisions.
- The query workflow and logs can contain employee questions and returned business data. Use synthetic data in a public demo and avoid logging sensitive values.
- A tracked `.env` file and a hard-coded fallback JWT secret are present in the repository. Remove secrets from version history, rotate any credentials that were real, and require secrets from a secure environment before sharing or deploying.
- The code logs a database connection string and detailed query/workflow information. Redact credentials and sensitive query/result content from logs.
- The README and repository should not claim production-grade security, verified impact, or production deployment without evidence.

## Safe demo direction

To present the idea publicly, use a purpose-built synthetic dataset with fake records. A useful analyst-focused demo could ask questions such as:

- How many active customers are in each city?
- Which branches have the most active customers?
- What share of customer records are missing an email or PIN code?

For each example, show the business question, the SQL generated, a quick validation of the result, and what an employee could learn from it. Do not publish company data, credentials, employee queries, or logs containing business information.

## Suggested interview description

> During my internship, I worked with my team on a prototype that let internal employees ask questions about ERP sales and customer data in plain language. The prototype translated questions into PostgreSQL queries, applied basic input checks, and returned results in a table with CSV export support. I handed the prototype over to the company, which is continuing development. My contribution gave me hands-on experience with SQL, data schemas, query validation, and making database information easier for employees to access.

Adjust the contribution sentence to match the parts you personally implemented. Avoid claiming user adoption, accuracy, time saved, or production operation unless you have evidence for those claims.

