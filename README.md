# Late deliveries and customer ratings at Olist

**Late orders were under 7% of reviewed orders, but about a third of all 1–2 star reviews.**

[Open the interactive dashboard](https://public.tableau.com/app/profile/atharv.shinde1261/viz/OlistLateDeliveries_17982950098050/Dashboard)

![Dashboard](images/dashboard.png)

## Problem

Olist is a Brazilian e-commerce marketplace. This project asks:

1. How strongly are late deliveries linked to poor ratings?
2. Where and when do orders run late?
3. Do delays start before or after the seller hands the parcel to the carrier?

## Data

[Olist Brazilian E-Commerce Public Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) (CC BY-NC-SA 4.0).

I used seven tables: orders, order items, reviews, customers, sellers, products and category translation. Payments and geolocation were not needed for these questions.

## Approach

| Step | What I did |
|---|---|
| Audit | Checked row counts, missing values, date ranges and join risks |
| Filter | Kept delivered orders with a delivery date, January 2017 to August 2018 (96,203 orders) |
| Deduplicate | Kept the latest review where an order had several (547 such orders in the raw data) |
| Model | Built one row per order with SQL in DuckDB |
| Define "late" | Delivery date after the estimated date. Arriving on the promised day is on time |
| Analyse | Compared late rates by state, month, category and seller, and by delay stage |
| Visualise | Published a Tableau Public dashboard |

## Findings

### 1. Ratings fall as delays grow

| Delivery | Orders | Average stars | Gave 1–2 stars |
|---|---|---|---|
| On time or early | 89,672 | 4.29 | 9.2% |
| 1–3 days late | 1,869 | 3.29 | 32.1% |
| 4–7 days late | 1,802 | 2.10 | 67.7% |
| 8+ days late | 2,860 | 1.70 | 79.3% |

Late orders were about 7 times as likely as on-time orders to get 1–2 stars (62.4% vs 9.2%). The share of low ratings roughly doubles once a delay passes 3 days.

### 2. Most late orders were delayed after an on-time handover

72.1% of late orders were handed to the carrier by the seller's deadline and still arrived late. In 27.7%, the seller handed over late. The remaining 0.2% could not be classified.

### 3. Some states are much worse affected

Among states with 500+ orders, the highest late rates were MA (17.5%), CE (13.8%), BA (12.2%) and RJ (12.1%), against 6.8% overall. RJ alone had 1,495 late orders, about 23% of the total.

### 4. Delays spiked in particular months

The worst months were March 2018 (19.0%), February 2018 (14.1%) and November 2017 (12.4%). The best was June 2018 (1.2%).

### 5. Category and seller concentration matter less

- Among categories with 500+ orders, the worst late rate was only 8.3% (baby).
- The 10% of sellers with the most late orders had 73.6% of late orders, but also 63.3% of all orders (single-seller orders only).
- Individual sellers can still stand out. The worst seller with 50+ orders was late on 22 of 72 (30.6%), and all 22 had a late handover.

## Recommendations

| Priority | Action | Based on |
|---|---|---|
| 1 | Flag orders at risk and act before they are more than 3 days late | Finding 1 |
| 2 | Check carrier performance and date estimates, starting with RJ | Findings 2 and 3 |
| 3 | Plan capacity and delivery estimates around busy periods | Finding 4 |
| 4 | Follow up with sellers who repeatedly hand over late | Finding 5 |

## Limitations

- These are associations. They do not prove that lateness alone caused the low ratings.
- "Delayed after handover" cannot separate slow carriers from delivery estimates that were too tight.
- The data covers 20 months, so yearly seasonal patterns cannot be confirmed.
- The data is from 2017–2018 and may not reflect Olist today.
- Not every delivered order has a review.

## Next steps

- Compare promised and actual delivery times by state.
- Use the geolocation table to test the effect of seller-to-customer distance.
- Build a model that estimates late-delivery risk when an order is placed.

## How to run

1. Download the dataset and unzip the CSV files into `data/raw`.
2. Run:

```bash
pip install -r requirements.txt
python scripts/01_audit.py     # data quality checks
python scripts/02_build.py     # one clean row per order
python scripts/03_analysis.py  # summary tables
```

## Tools

Python, DuckDB (SQL) and Tableau Public. I used Claude for help with code and drafting.
