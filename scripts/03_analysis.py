"""Step 3: find where orders run late and how that relates to ratings.
Run from the project folder:  python scripts/03_analysis.py
Reads outputs/orders_clean.csv and saves one summary CSV per question.
"""
import duckdb

con = duckdb.connect()
con.execute("""CREATE TABLE o AS SELECT * FROM
               read_csv_auto('outputs/orders_clean.csv', header=true, sample_size=-1)""")

# Columns reused by several summaries
METRICS = """count(*) AS orders,
             sum(is_late) AS late_orders,
             round(100.0 * avg(is_late), 1) AS late_pct"""

def report(title, name, sql, show=8):
    """Save the full result to outputs/<name>.csv and print the first few rows."""
    con.execute(f"COPY ({sql}) TO 'outputs/{name}.csv' (HEADER, DELIMITER ',')")
    result = con.execute(sql)
    print(f"\n=== {title} ===")
    print(" | ".join(col[0] for col in result.description))
    for row in result.fetchmany(show):
        print(" | ".join(str(value) for value in row))

report("Ratings by how late the order was", "by_lateness", """
    SELECT CASE WHEN days_vs_estimate <= 0 THEN '1. on time or early'
                WHEN days_vs_estimate <= 3 THEN '2. 1-3 days late'
                WHEN days_vs_estimate <= 7 THEN '3. 4-7 days late'
                ELSE '4. 8+ days late' END AS lateness,
           count(*) AS orders,
           round(avg(review_score), 2) AS avg_review,
           round(100.0 * count(*) FILTER (WHERE review_score <= 2) / count(review_score), 1) AS pct_1_2_stars
    FROM o GROUP BY 1 ORDER BY 1""")

# Minimum order counts stop tiny groups from topping the rankings
report("Worst customer states (500+ orders)", "by_state", f"""
    SELECT customer_state, {METRICS} FROM o
    GROUP BY 1 HAVING count(*) >= 500 ORDER BY late_pct DESC""")

report("Worst months (500+ orders)", "by_month", f"""
    SELECT purchase_month, {METRICS} FROM o
    GROUP BY 1 HAVING count(*) >= 500 ORDER BY late_pct DESC""", show=5)

report("Worst categories (500+ orders)", "by_category", f"""
    SELECT category, {METRICS} FROM o
    WHERE category <> 'multiple'
    GROUP BY 1 HAVING count(*) >= 500 ORDER BY late_pct DESC""")

report("Worst sellers (50+ orders)", "by_seller", f"""
    SELECT seller_id, seller_state, {METRICS},
           count(*) FILTER (WHERE delay_stage = 'seller handed over late') AS late_with_late_handover
    FROM o WHERE seller_id <> 'multiple'
    GROUP BY 1, 2 HAVING count(*) >= 50 ORDER BY late_pct DESC, orders DESC""", show=5)

report("Are late orders concentrated in a few sellers?", "seller_concentration", """
    WITH s AS (
        SELECT seller_id, count(*) AS orders, sum(is_late) AS late
        FROM o WHERE seller_id <> 'multiple' GROUP BY 1
    ),
    ranked AS (   -- split sellers into 10 equal groups; group 1 has the most late orders
        SELECT *, ntile(10) OVER (ORDER BY late DESC, orders DESC, seller_id) AS tenth FROM s
    )
    SELECT round(100.0 * sum(late)   FILTER (WHERE tenth = 1) / sum(late), 1)   AS top_10pct_share_of_late,
           round(100.0 * sum(orders) FILTER (WHERE tenth = 1) / sum(orders), 1) AS their_share_of_all_orders
    FROM ranked""")
