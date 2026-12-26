"""Step 2: build one clean row per delivered order.
Run from the project folder:  python scripts/02_build.py
Creates outputs/orders_clean.csv
"""
from pathlib import Path
import duckdb

RAW = Path("data/raw")
OUT = Path("outputs")
OUT.mkdir(exist_ok=True)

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
for name, file in TABLES.items():
    path = (RAW / file).as_posix()
    con.execute(f"CREATE TABLE {name} AS SELECT * FROM read_csv_auto('{path}', header=true, sample_size=-1)")

con.execute("""
CREATE TABLE orders_clean AS
WITH latest_review AS (          -- one review per order: the most recently answered
    SELECT order_id, review_score
    FROM reviews
    QUALIFY row_number() OVER (
        PARTITION BY order_id
        ORDER BY review_answer_timestamp DESC, review_creation_date DESC, review_id) = 1
),
order_items AS (                 -- collapse items to one row per order
    SELECT i.order_id,
           count(*)                    AS item_count,
           count(DISTINCT i.seller_id) AS seller_count,
           min(i.seller_id)            AS first_seller_id,
           max(i.shipping_limit_date)  AS shipping_deadline,
           round(sum(i.price), 2)         AS order_value,
           round(sum(i.freight_value), 2) AS freight_value,
           count(DISTINCT coalesce(c.product_category_name_english, p.product_category_name, 'unknown')) AS category_count,
           min(coalesce(c.product_category_name_english, p.product_category_name, 'unknown'))            AS first_category
    FROM items i
    LEFT JOIN products p USING (product_id)
    LEFT JOIN categories c USING (product_category_name)
    GROUP BY i.order_id
)
SELECT
    o.order_id,
    CAST(date_trunc('month', o.order_purchase_timestamp) AS DATE) AS purchase_month,
    cu.customer_state,
    CASE WHEN oi.seller_count = 1 THEN oi.first_seller_id ELSE 'multiple' END AS seller_id,
    CASE WHEN oi.seller_count = 1 THEN s.seller_state ELSE 'multiple' END     AS seller_state,
    CASE WHEN oi.category_count = 1 THEN oi.first_category ELSE 'multiple' END AS category,
    oi.item_count,
    oi.order_value,
    oi.freight_value,
    date_diff('day', o.order_purchase_timestamp, o.order_delivered_customer_date) AS delivery_days,
    -- positive = days after the promised date, negative = days early
    date_diff('day', CAST(o.order_estimated_delivery_date AS DATE),
                     CAST(o.order_delivered_customer_date AS DATE)) AS days_vs_estimate,
    CASE WHEN CAST(o.order_delivered_customer_date AS DATE)
            > CAST(o.order_estimated_delivery_date AS DATE) THEN 1 ELSE 0 END AS is_late,
    -- for late orders only: where did the delay show up?
    CASE
        WHEN CAST(o.order_delivered_customer_date AS DATE)
          <= CAST(o.order_estimated_delivery_date AS DATE) THEN 'on time'
        WHEN oi.seller_count > 1 THEN 'unclear: multiple sellers'
        WHEN o.order_delivered_carrier_date IS NULL THEN 'unclear: no handover date'
        WHEN o.order_delivered_carrier_date > oi.shipping_deadline THEN 'seller handed over late'
        ELSE 'delayed after handover'
    END AS delay_stage,
    r.review_score
FROM orders o
JOIN order_items oi        USING (order_id)
JOIN customers cu          USING (customer_id)
LEFT JOIN sellers s        ON s.seller_id = oi.first_seller_id
LEFT JOIN latest_review r  ON r.order_id = o.order_id
WHERE o.order_status = 'delivered'
  AND o.order_delivered_customer_date IS NOT NULL
  AND o.order_purchase_timestamp >= '2017-01-01'
  AND o.order_purchase_timestamp <  '2018-09-01'
""")

# Checks: no duplicated orders, and the headline numbers
rows, unique, late = con.execute(
    "SELECT count(*), count(DISTINCT order_id), sum(is_late) FROM orders_clean").fetchone()
assert rows == unique, "Some orders appear more than once"
print(f"Orders in clean table: {rows:,}")
print(f"Late orders: {late:,} ({late / rows:.1%})")

print("\nReviews: on time (0) vs late (1)")
for flag, reviewed, avg, bad in con.execute("""
    SELECT is_late, count(review_score), round(avg(review_score), 2),
           round(100.0 * count(*) FILTER (WHERE review_score <= 2) / count(review_score), 1)
    FROM orders_clean GROUP BY 1 ORDER BY 1""").fetchall():
    print(f"  {flag}: {reviewed:,} reviews, average {avg}, {bad}% gave 1-2 stars")

print("\nWhere late orders were delayed")
for stage, n in con.execute(
    "SELECT delay_stage, count(*) FROM orders_clean WHERE is_late = 1 GROUP BY 1 ORDER BY 2 DESC").fetchall():
    print(f"  {stage}: {n:,} ({n / late:.1%})")

con.execute(f"COPY orders_clean TO '{(OUT / 'orders_clean.csv').as_posix()}' (HEADER, DELIMITER ',')")
print("\nSaved outputs/orders_clean.csv")
