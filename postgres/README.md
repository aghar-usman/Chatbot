# PostgreSQL sales operations case study

This is a small, local, SQL-only analytics demo using a fictional ERP-style sales dataset. It has no API, no hosted model, and no connection to company systems. The public site at the repository root shows the same sample results and explains the analysis.

## Run the sample database

With PostgreSQL installed and running, create a local database and load the schema and sample rows:

```bash
createdb erp_sales_demo
psql -d erp_sales_demo -f postgres/schema.sql
psql -d erp_sales_demo -f postgres/sample_data.sql
```

Run the analysis queries:

```bash
psql -d erp_sales_demo -f postgres/analysis.sql
```

The seed script uses fictional records and stable IDs. Its `ON CONFLICT DO NOTHING` clauses make it safe to run again after the schema exists.

## Questions covered

1. What is delivered order value, delivered order count, and average delivered order value?
2. How does delivered order value change by month?
3. Which branches have lower on-time delivery rates?
4. Which products contribute the most delivered order value?
5. How many customers placed more than one delivered order?
6. What share of orders are delivered, processing, or cancelled?

The definition used here is `quantity × unit_price` for delivered order lines. That is an operational order-value measure, not a claim about recognized accounting revenue. On-time delivery means `delivered_at <= promised_delivery_date`.

## Files

- `schema.sql` — table definitions, constraints, and indexes.
- `sample_data.sql` — fully synthetic example rows.
- `analysis.sql` — PostgreSQL queries with comments about the analytical intent.

The site is static and presents precomputed output from these queries. It does not execute SQL in the browser or send data to an API.

