const report = {
  months: [
    { label: "Jan", value: 1530 },
    { label: "Feb", value: 1380 },
    { label: "Mar", value: 1315 },
  ],
  branches: [
    { name: "North Hub", value: 2160, orders: 4, onTime: "75.0%" },
    { name: "Central Hub", value: 910, orders: 2, onTime: "50.0%" },
    { name: "South Hub", value: 1155, orders: 3, onTime: "66.7%" },
  ],
  products: [
    { name: "Tea", value: 1680 },
    { name: "Coffee", value: 1080 },
    { name: "Soap", value: 640 },
    { name: "Cooking oil", value: 600 },
    { name: "Spice mix", value: 225 },
  ],
};

const queries = [
  {
    id: "kpis",
    short: "Quarterly KPIs",
    title: "How much value was delivered?",
    description: "Sum order line value for delivered orders only. This is delivered order value, not recognized accounting revenue.",
    sql: `WITH order_totals AS (
  SELECT o.order_id,
         SUM(oi.quantity * oi.unit_price) AS order_value
  FROM orders AS o
  JOIN order_items AS oi USING (order_id)
  WHERE o.status = 'delivered'
  GROUP BY o.order_id
)
SELECT COUNT(*) AS delivered_orders,
       SUM(order_value) AS delivered_order_value,
       ROUND(AVG(order_value), 2) AS average_order_value
FROM order_totals;`,
    columns: ["delivered_orders", "delivered_order_value", "average_order_value"],
    rows: [["9", "4225.00", "469.44"]],
  },
  {
    id: "monthly",
    short: "Monthly trend",
    title: "Is delivered value changing?",
    description: "Group completed order line value by month. The three values are close, with a gradual decline through the quarter.",
    sql: `SELECT DATE_TRUNC('month', o.order_date)::date AS month,
       SUM(oi.quantity * oi.unit_price) AS delivered_order_value,
       COUNT(DISTINCT o.order_id) AS delivered_orders
FROM orders AS o
JOIN order_items AS oi USING (order_id)
WHERE o.status = 'delivered'
GROUP BY 1
ORDER BY 1;`,
    columns: ["month", "delivered_order_value", "delivered_orders"],
    rows: [["2025-01-01", "1530.00", "3"], ["2025-02-01", "1380.00", "3"], ["2025-03-01", "1315.00", "3"]],
  },
  {
    id: "branches",
    short: "Branch delivery",
    title: "Where are late deliveries concentrated?",
    description: "Compare on-time delivery rate with delivered order value. Central Hub has the lowest rate in this small sample, but only two delivered orders.",
    sql: `WITH order_totals AS (
  SELECT o.order_id,
         o.branch_id,
         o.promised_delivery_date,
         o.delivered_at,
         SUM(oi.quantity * oi.unit_price) AS order_value
  FROM orders AS o
  JOIN order_items AS oi USING (order_id)
  WHERE o.status = 'delivered'
  GROUP BY o.order_id
)
SELECT b.branch_name,
       COUNT(*) AS delivered_orders,
       SUM(ot.order_value) AS delivered_order_value,
       ROUND(100.0 * COUNT(*) FILTER (
         WHERE ot.delivered_at <= ot.promised_delivery_date
       ) / NULLIF(COUNT(*), 0), 1) AS on_time_pct
FROM order_totals AS ot
JOIN branches AS b USING (branch_id)
GROUP BY b.branch_id, b.branch_name
ORDER BY on_time_pct, delivered_order_value DESC;`,
    columns: ["branch_name", "delivered_orders", "delivered_order_value", "on_time_pct"],
    rows: [["Central Hub", "2", "910.00", "50.0"], ["South Hub", "3", "1155.00", "66.7"], ["North Hub", "4", "2160.00", "75.0"]],
  },
  {
    id: "products",
    short: "Product mix",
    title: "Which products contribute most?",
    description: "Rank products by delivered order value. Tea contributes about 39.8% of the sample total.",
    sql: `WITH product_sales AS (
  SELECT p.product_name,
         SUM(oi.quantity * oi.unit_price) AS delivered_order_value
  FROM orders AS o
  JOIN order_items AS oi USING (order_id)
  JOIN products AS p USING (product_id)
  WHERE o.status = 'delivered'
  GROUP BY p.product_id, p.product_name
)
SELECT product_name,
       delivered_order_value,
       ROUND(100.0 * delivered_order_value /
         SUM(delivered_order_value) OVER (), 1) AS value_share_pct
FROM product_sales
ORDER BY delivered_order_value DESC;`,
    columns: ["product_name", "delivered_order_value", "value_share_pct"],
    rows: [["Tea", "1680.00", "39.8"], ["Coffee", "1080.00", "25.6"], ["Soap", "640.00", "15.1"], ["Cooking oil", "600.00", "14.2"], ["Spice mix", "225.00", "5.3"]],
  },
  {
    id: "repeat",
    short: "Repeat customers",
    title: "How many buyers came back?",
    description: "Count distinct delivered orders per customer. Two of the six customers with a delivered order bought more than once.",
    sql: `WITH customer_orders AS (
  SELECT c.customer_name,
         COUNT(DISTINCT o.order_id) AS delivered_orders
  FROM customers AS c
  JOIN orders AS o USING (customer_id)
  WHERE o.status = 'delivered'
  GROUP BY c.customer_id, c.customer_name
)
SELECT COUNT(*) AS customers_with_delivered_orders,
       COUNT(*) FILTER (WHERE delivered_orders >= 2) AS repeat_customers
FROM customer_orders;`,
    columns: ["customers_with_delivered_orders", "repeat_customers"],
    rows: [["6", "2"]],
  },
  {
    id: "status",
    short: "Order status mix",
    title: "What share of orders is still in progress?",
    description: "Use all placed orders for this metric. Cancelled and processing orders are excluded from delivered-value metrics.",
    sql: `SELECT status,
       COUNT(*) AS order_count,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS order_share_pct
FROM orders
GROUP BY status
ORDER BY order_count DESC, status;`,
    columns: ["status", "order_count", "order_share_pct"],
    rows: [["delivered", "9", "75.0"], ["processing", "2", "16.7"], ["cancelled", "1", "8.3"]],
  },
];

const money = (value) => `₹${Number(value).toLocaleString("en-IN")}`;

function renderMonthlyChart() {
  const chart = document.querySelector("#monthly-chart");
  const max = Math.max(...report.months.map((item) => item.value));
  chart.replaceChildren(...report.months.map((item) => {
    const bar = document.createElement("div");
    bar.className = "chart-bar";
    bar.style.height = `${(item.value / max) * 80}%`;
    const value = document.createElement("strong");
    value.textContent = money(item.value);
    const label = document.createElement("span");
    label.textContent = item.label;
    bar.append(value, label);
    return bar;
  }));
}

function renderTables() {
  const branchBody = document.querySelector("#branch-rows");
  branchBody.replaceChildren(...report.branches.map((branch) => {
    const row = document.createElement("tr");
    [branch.name, money(branch.value), String(branch.orders), branch.onTime].forEach((value) => {
      const cell = document.createElement("td");
      cell.textContent = value;
      row.append(cell);
    });
    return row;
  }));

  const max = Math.max(...report.products.map((item) => item.value));
  const productList = document.querySelector("#product-rows");
  productList.replaceChildren(...report.products.map((product) => {
    const row = document.createElement("div");
    row.className = "product-row";
    const name = document.createElement("span");
    name.className = "product-name";
    name.textContent = product.name;
    const value = document.createElement("span");
    value.className = "product-value";
    value.textContent = money(product.value);
    const track = document.createElement("span");
    track.className = "product-track";
    const fill = document.createElement("i");
    fill.style.width = `${(product.value / max) * 100}%`;
    track.append(fill);
    row.append(name, value, track);
    return row;
  }));
}

function renderResultTable(query) {
  const wrapper = document.createElement("div");
  wrapper.className = "query-result";
  const table = document.createElement("table");
  const head = document.createElement("thead");
  const headRow = document.createElement("tr");
  query.columns.forEach((column) => {
    const cell = document.createElement("th");
    cell.textContent = column.replaceAll("_", " ");
    headRow.append(cell);
  });
  head.append(headRow);
  const body = document.createElement("tbody");
  query.rows.forEach((values) => {
    const row = document.createElement("tr");
    values.forEach((value) => {
      const cell = document.createElement("td");
      cell.textContent = value;
      row.append(cell);
    });
    body.append(row);
  });
  table.append(head, body);
  wrapper.append(table);
  return wrapper;
}

function selectQuery(id) {
  const query = queries.find((item) => item.id === id) ?? queries[0];
  document.querySelectorAll(".query-tab").forEach((tab) => {
    const selected = tab.dataset.view === query.id;
    tab.setAttribute("aria-selected", String(selected));
    tab.tabIndex = selected ? 0 : -1;
  });
  const content = document.querySelector("#query-content");
  content.setAttribute("aria-labelledby", `tab-${query.id}`);
  content.replaceChildren();
  const eyebrow = document.createElement("p");
  eyebrow.className = "eyebrow";
  eyebrow.textContent = "BUSINESS QUESTION";
  const title = document.createElement("h3");
  title.textContent = query.title;
  const description = document.createElement("p");
  description.className = "query-description";
  description.textContent = query.description;
  const codeHead = document.createElement("div");
  codeHead.className = "code-head";
  const language = document.createElement("span");
  language.textContent = "POSTGRESQL";
  const copy = document.createElement("button");
  copy.className = "copy-button";
  copy.type = "button";
  copy.textContent = "Copy SQL";
  copy.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(query.sql);
      copy.textContent = "Copied";
      window.setTimeout(() => { copy.textContent = "Copy SQL"; }, 1400);
    } catch {
      copy.textContent = "Select query to copy";
    }
  });
  codeHead.append(language, copy);
  const code = document.createElement("pre");
  const codeText = document.createElement("code");
  codeText.textContent = query.sql;
  code.append(codeText);
  const resultLabel = document.createElement("p");
  resultLabel.className = "result-heading";
  resultLabel.textContent = "Sample result · generated from included seed data";
  content.append(eyebrow, title, description, codeHead, code, resultLabel, renderResultTable(query));
}

function renderTabs() {
  const tabs = document.querySelector("#query-tabs");
  tabs.replaceChildren(...queries.map((query, index) => {
    const button = document.createElement("button");
    button.className = "query-tab";
    button.type = "button";
    button.role = "tab";
    button.dataset.view = query.id;
    button.id = `tab-${query.id}`;
    button.setAttribute("aria-selected", String(index === 0));
    button.tabIndex = index === 0 ? 0 : -1;
    const number = document.createElement("span");
    number.textContent = String(index + 1).padStart(2, "0");
    button.append(number, document.createTextNode(query.short));
    button.addEventListener("click", () => selectQuery(query.id));
    button.addEventListener("keydown", (event) => {
      if (!["ArrowDown", "ArrowUp", "Home", "End"].includes(event.key)) return;
      event.preventDefault();
      const current = queries.findIndex((item) => item.id === query.id);
      const next = event.key === "Home" ? 0 : event.key === "End" ? queries.length - 1 : (current + (event.key === "ArrowDown" ? 1 : -1) + queries.length) % queries.length;
      selectQuery(queries[next].id);
      document.querySelector(`[data-view="${queries[next].id}"]`).focus();
    });
    return button;
  }));
  selectQuery(queries[0].id);
}

document.querySelectorAll("[data-view]").forEach((button) => {
  if (button.classList.contains("query-tab")) return;
  button.addEventListener("click", () => {
    selectQuery(button.dataset.view);
    document.querySelector("#sql-lab").scrollIntoView({ behavior: "smooth" });
  });
});

renderMonthlyChart();
renderTables();
renderTabs();

