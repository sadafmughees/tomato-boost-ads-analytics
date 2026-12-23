# Tomato Boost Ads — Analytics, Incrementality Audit & AI Analyst

End-to-end data audit, Difference-in-Differences (DiD) natural experiment evaluation, interactive executive dashboard, and natural-language SQL API (`POST /api/ask`) for **Tomato Boost Ads** (Apr 6 – Oct 4, 2026).

## Key Findings
- **Data Hygiene:** Identified and deduplicated 1,200 duplicate rows in `orders` (yielding 811,935 unique orders) and standardized legacy city aliases (`Bangalore`, `Bombay`, `Calcutta`, `Madras`, `New Delhi`) across 9 active cities.
- **Sales Attribution vs. True Incrementality:** Sales reports a **3.12x ROAS** using a 24-hour post-click attribution window. However, leveraging the staggered launch natural experiment (Early 4 launch cities vs. Late 5 control cities from Jun 1 – Jul 26), DiD analysis reveals a true **Incremental ROAS of 0.48x** (₹9.22L incremental GMV on ₹19.06L spend) — confirming ~85% organic cannibalization.
- **Kolkata Week 21 Anomaly:** Kolkata GMV dropped **-20.9% (-₹3,96,176)** in Week 21 despite All-India GMV rising +0.67%. Root cause was a payment gateway regression in **Android App v7.4.0** (618 `payment_failed` orders worth ₹3.66L), resolved in v7.4.1.

## Project Structure
- `app/main.py` — FastAPI executive dashboard + `POST /api/ask` NL-to-SQL analyst endpoint
- `sql/01_clean_and_metrics.sql` — Reproducible DuckDB cleaning, 15 business metric queries, and DiD model
- `docs/CFO_Memo_and_Report.md` — 1-page CFO Executive Memo + complete 15-question analytical report
- `analysis/` — Data audit, deduplication, and verification scripts

## Run Locally
```bash
pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```
Open `http://localhost:8000` in your browser.
