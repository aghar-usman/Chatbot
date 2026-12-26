# ERP Sales Data Access & Operations Analytics

**An internship prototype story, paired with a PostgreSQL analytics case study that can be reviewed and run locally.**

## Portfolio demo

The static site at the repository root presents a small sales operations analysis with fictional data. It has no backend, no API, and no connection to company systems. The site displays precomputed results; the underlying PostgreSQL queries and sample database are in [`postgres/`](postgres/).

The files are ready for a static host such as Vercel. `index.html` is the entry point, and `postgres/index.html` makes the PostgreSQL demo files browsable.

## Internship project context

During my internship, I worked with my team on an employee-facing ERP chatbot prototype. The idea was to let employees ask questions in plain language and retrieve database information as a table or CSV. The team experimented with frontier AI models and later shifted the prototype to local models through Ollama. I handed the working prototype to the company, and the company team is continuing development.

This repository's public demo is a separate portfolio case study using synthetic records. It demonstrates PostgreSQL and analytical reasoning without exposing the company's data or implying that this demo is the production chatbot.

## Case study: sales operations, Q1 2025

The synthetic dataset contains 12 orders, five products, eight customers, and three branches. Analysis focuses on delivered order value, monthly trends, branch delivery performance, product contribution, repeat customers, and order status mix.

| Finding | Sample result |
| --- | ---: |
| Delivered order value | ₹4,225 |
| Delivered orders | 9 |
| Average delivered order value | ₹469.44 |
| On-time delivery | 6 of 9 (66.7%) |
| Repeat customers | 2 of 6 with delivered orders |

The measure is `quantity × unit_price` for delivered order lines. It is an operational order-value measure, not accounting revenue. The sample is intentionally small; branch comparisons are descriptive and should not be treated as benchmarks.

## Explore and run

- [Open the live-ready analysis site](index.html)
- [Open the PostgreSQL files page](postgres/)
- [Read the SQL setup and definitions](postgres/README.md)
- [Review the schema](postgres/schema.sql)
- [Review the fictional sample data](postgres/sample_data.sql)
- [Review the analysis queries](postgres/analysis.sql)

To load and run the demo locally, with PostgreSQL installed:

```bash
createdb erp_sales_demo
psql -d erp_sales_demo -f postgres/schema.sql
psql -d erp_sales_demo -f postgres/sample_data.sql
psql -d erp_sales_demo -f postgres/analysis.sql
```

## Interview summary

> During my internship, I worked with my team on a prototype that helped internal employees ask plain-language questions about ERP data and receive query results as tables or CSV. We experimented with frontier AI models, then shifted to locally served Ollama models. I handed the prototype over to the company, which is continuing development. For my portfolio, I built a separate PostgreSQL case study with synthetic sales data to show how I define metrics, write analysis queries, and communicate results.

Keep the contribution description specific to the parts you personally implemented. The repository does not claim measured production impact or company-wide adoption.

