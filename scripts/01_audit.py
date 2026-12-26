"""Step 1: audit the raw Olist CSVs (rows, columns, types, missing values, dates).
Run from the project folder:  python scripts/01_audit.py
"""
from pathlib import Path
import duckdb

RAW = Path("data/raw")
TABLES = {
    "orders": "olist_orders_dataset.csv",
    "items": "olist_order_items_dataset.csv",
    "reviews": "olist_order_reviews_dataset.csv",
    "customers": "olist_customers_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "products": "olist_products_dataset.csv",
    "categories": "product_category_name_translation.csv",
}

con = duckdb.connect()

# Load each CSV into a table; sample_size=-1 reads the whole file to guess types
for name, file in TABLES.items():
    path = (RAW / file).as_posix()
    con.execute(f"CREATE TABLE {name} AS SELECT * FROM read_csv_auto('{path}', header=true, sample_size=-1)")

# Per-table profile: type, missing values, and min/max for date columns
for name in TABLES:
    rows = con.execute(f"SELECT count(*) FROM {name}").fetchone()[0]
    print(f"\n=== {name}: {rows:,} rows ===")
    for col, dtype, *_ in con.execute(f"DESCRIBE {name}").fetchall():
        missing = con.execute(f'SELECT count(*) - count("{col}") FROM {name}').fetchone()[0]
        line = f"  {col:32} {dtype:10} missing={missing:,}"
        if dtype in ("TIMESTAMP", "DATE"):
            low, high = con.execute(f'SELECT min("{col}"), max("{col}") FROM {name}').fetchone()
            line += f"  [{low:%Y-%m-%d} to {high:%Y-%m-%d}]"
        print(line)

# Checks that affect how we join the tables
CHECKS = {
    "Orders by status":
        "SELECT order_status, count(*) FROM orders GROUP BY 1 ORDER BY 2 DESC",
    "Delivered orders with no delivery date":
        "SELECT count(*) FROM orders WHERE order_status='delivered' AND order_delivered_customer_date IS NULL",
    "Orders with more than one review":
        "SELECT count(*) FROM (SELECT order_id FROM reviews GROUP BY 1 HAVING count(*) > 1)",
    "Orders with more than one seller":
        "SELECT count(*) FROM (SELECT order_id FROM items GROUP BY 1 HAVING count(DISTINCT seller_id) > 1)",
    "Delivered orders per month (first 6, last 3)":
        """WITH m AS (SELECT strftime(order_purchase_timestamp, '%Y-%m') AS month, count(*) AS n
                      FROM orders WHERE order_status='delivered' GROUP BY 1)
           (SELECT * FROM m ORDER BY month LIMIT 6)
           UNION ALL (SELECT * FROM m ORDER BY month DESC LIMIT 3)""",
}
for title, sql in CHECKS.items():
    print(f"\n--- {title} ---")
    for row in con.execute(sql).fetchall():
        print(" ", *row)
