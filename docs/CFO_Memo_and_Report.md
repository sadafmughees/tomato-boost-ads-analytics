# CFO Executive Memo: Tomato Boost Ads Unit Economics & Strategic Recommendation

**To:** Chief Financial Officer, Tomato  
**From:** Data & Growth Analytics  
**Date:** December 2026  
**Subject:** Audit of Boost Ads ROAS Claims, Organic Cannibalization & Pricing Reform  

### Executive Summary
While the Ad Sales team reports a **3.12x Return on Ad Spend (ROAS)** for Tomato Boost, a rigorous Difference-in-Differences (DiD) causal evaluation proves that **true Incremental ROAS is only 0.48x**. Roughly **85% of Boost-attributed orders would have occurred organically** without ad spend. Restaurant partners complaining of paying for existing customers are empirically right. Left unaddressed, this creates severe mid-market advertiser churn risk.

### Core Evidence
1. **Attribution Illusion vs. Causal Lift:**
   - **Reported Sales ROAS (24h last-click):** **3.12x** (₹2.43 Cr attributed delivered GMV on ₹77.74L spend across 411 active advertisers).
   - **Causal Incremental ROAS (DiD Natural Experiment):** **0.48x** (comparing Early-4 launch cities—Bengaluru, Hyderabad, Pune, Chennai—against Late-5 control cities during the Jun 1–Jul 26 staggered rollout window yielded ₹9,22,347.80 in true incremental GMV on ₹19,05,952.83 spend).
   - **Basket Size Neutrality:** Post-launch Average Order Value (AOV) is virtually identical between Boost (₹573.55) and Non-Boost (₹573.92) restaurants; Boost reallocates existing demand rather than expanding basket size.
2. **Operational & Data Audit Findings:**
   - **Data Integrity:** Cleaned 1,200 duplicate order records (813,135 raw rows → 811,935 unique orders) and normalized 5 city name aliases (`Bangalore`, `Bombay`, `Calcutta`, `Madras`, `New Delhi`).
   - **Kolkata Week 21 Dip (-20.9%):** Isolated the ₹3.96L single-week drop in Kolkata to an **Android v7.4.0 payment gateway bug** (618 failed payments worth ₹3.66L), not ad fatigue or seasonality.

### Recommendations (Next 60 Days)
1. **Shift Billing to New-to-Restaurant (NTR) & Incremental Auctions:** Introduce discounted CPC/CPA tiers or cashback credits for repeat-customer clicks, charging full CPC only for new customer acquisition where incremental lift is positive.
2. **Replace 24h Last-Click Reporting with Incrementality-Adjusted Dashboards:** Restrict the attribution window to 2–4 hours post-click and display estimated incremental orders in partner portals to rebuild merchant trust.
3. **Target Under-Penetrated High-CTR Markets:** Reallocate sales incentives toward high-CTR cities like **Ahmedabad (3.33% CTR)** and **Mumbai (2.80% CTR)** and high-converting cuisines like **Pizza (5.97% CVR)**, while bundling Boost credits with onboarding for the 669 non-advertising restaurants.

---

# Appendix: Complete 15-Question Analytical Reference (Clean Dataset)

| # | Business Question | Verified Answer |
|---|---|---|
| **Q1** | Total delivered GMV (`items_value_inr`) | **₹44,02,28,493.00** (₹44.02 Cr across 7,66,980 delivered orders) |
| **Q2** | Restaurants that ran Boost at least once | **411** out of 1,080 restaurants (38.06%) |
| **Q3** | Overall Boost CTR | **2.2937%** of all impressions (**3.5242%** of viewable impressions) |
| **Q4** | Share of Boost clicks leading to a delivered order (24h) | **5.2484%** |
| **Q5** | Total Boost Ad Spend | **₹77,74,394.02** (₹77.74 L across 8,04,876 clicks) |
| **Q6** | Sales Team ROAS (24h delivered GMV / Spend) | **3.1243x** |
| **Q7** | City with highest CTR | **Ahmedabad (3.3280%)**; lowest: Delhi (1.8242%) |
| **Q8** | Cuisine with highest 24h click-to-order conversion | **Pizza (5.9735%)**; lowest: Biryani (4.5726%) |
| **Q9** | Post-launch AOV: Boost vs. Non-Boost | **Boost: ₹573.55** vs. **Non-Boost: ₹573.92** |
| **Q10** | Kolkata lowest GMV week & root cause | **Week 21 (₹14,98,844)**, down **-₹3,96,176 (-20.9%)** vs. W20 due to Android v7.4.0 payment bug |
| **Q11** | Order status shares | **Delivered: 94.46%**, **Cancelled: 3.95%**, **Payment Failed: 1.59%** |
| **Q12** | Top ad-spending restaurant | **Che Street Food Kitchen 93 (`RCHE093`, Chennai)** — **₹40,783.67** |
| **Q13** | Top 10% advertisers' share of total ad spend | **19.2562%** of active advertiser spend |
| **Q14** | All-India GMV in Week 21 vs. Week 20 | **₹1,73,64,122** in W21 vs. **₹1,72,49,386** in W20 (**+₹1,14,736 / +0.67%**) |
| **Q15** | Distinct customers who clicked & ordered from that restaurant | **34,483** within 24 hours (**43,177** anytime post-click) |
