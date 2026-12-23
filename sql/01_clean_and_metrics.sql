-- 1. Clean & Deduplicated Orders Table (Fixes city aliases & 1,200 duplicate rows)
CREATE OR REPLACE TABLE orders_final AS
WITH normed AS (
    SELECT
        order_id,
        restaurant_id,
        customer_id,
        CASE TRIM(city)
            WHEN 'Bangalore' THEN 'Bengaluru'
            WHEN 'Bombay' THEN 'Mumbai'
            WHEN 'Calcutta' THEN 'Kolkata'
            WHEN 'Madras' THEN 'Chennai'
            WHEN 'New Delhi' THEN 'Delhi'
            ELSE TRIM(city)
        END AS city,
        order_ts,
        platform,
        app_version,
        payment_method,
        items_value_inr,
        delivery_fee_inr,
        discount_inr,
        status
    FROM orders
)
SELECT * EXCLUDE (rn) FROM (
    SELECT *, ROW_NUMBER() OVER (
        PARTITION BY order_id
        ORDER BY (customer_id IS NOT NULL) DESC,
                 CASE status WHEN 'delivered' THEN 1 WHEN 'cancelled' THEN 2 ELSE 3 END,
                 order_ts DESC
    ) AS rn
    FROM normed
) WHERE rn = 1;

-- Q1: Total GMV (Delivered items value) -> 440,228,493.00 INR
SELECT ROUND(SUM(items_value_inr), 2) AS total_gmv_inr
FROM orders_final WHERE status = 'delivered';

-- Q2: Restaurants that ran Boost at least once -> 411
SELECT COUNT(DISTINCT restaurant_id) AS active_boost_restaurants FROM campaigns;

-- Q3: Overall CTR (% of total impressions) -> 2.2937%
SELECT ROUND(100.0 * (SELECT COUNT(*) FROM ad_clicks) / SUM(impressions), 4) AS ctr_pct
FROM ad_impressions;

-- Q4 & Q6: 24h Click-to-Order Share (5.2484%) & Sales ROAS (3.1243x)
WITH click_conv AS (
    SELECT c.click_id, MAX(CASE WHEN o.status = 'delivered' THEN 1 ELSE 0 END) AS conv
    FROM ad_clicks c
    LEFT JOIN orders_final o
      ON c.customer_id = o.customer_id AND c.restaurant_id = o.restaurant_id
     AND o.order_ts BETWEEN c.click_ts AND c.click_ts + INTERVAL '24 hours'
    GROUP BY 1
),
attr_orders AS (
    SELECT DISTINCT o.order_id, o.items_value_inr
    FROM orders_final o
    JOIN ad_clicks c
      ON o.customer_id = c.customer_id AND o.restaurant_id = c.restaurant_id
     AND o.order_ts BETWEEN c.click_ts AND c.click_ts + INTERVAL '24 hours'
    WHERE o.status = 'delivered'
)
SELECT
    (SELECT ROUND(100.0 * AVG(conv), 4) FROM click_conv) AS click_to_order_24h_pct,
    ROUND((SELECT SUM(items_value_inr) FROM attr_orders) / (SELECT SUM(cost_inr) FROM ad_clicks), 4) AS sales_roas_24h;

-- Q5: Total Ad Spend -> 7,774,394.02 INR
SELECT ROUND(SUM(cost_inr), 2) AS total_ad_spend_inr FROM ad_clicks;

-- Q7: Highest CTR City -> Ahmedabad (3.3280%)
WITH imp AS (
    SELECT r.city, SUM(i.impressions) AS imps
    FROM ad_impressions i JOIN campaigns c ON i.campaign_id = c.campaign_id
    JOIN restaurants r ON c.restaurant_id = r.restaurant_id GROUP BY 1
),
clk AS (
    SELECT r.city, COUNT(*) AS clks
    FROM ad_clicks k JOIN restaurants r ON k.restaurant_id = r.restaurant_id GROUP BY 1
)
SELECT imp.city, ROUND(100.0 * clk.clks / imp.imps, 4) AS ctr_pct
FROM imp JOIN clk ON imp.city = clk.city ORDER BY ctr_pct DESC;

-- Q8: Cuisine Conversion Rate (24h delivered) -> Pizza highest (5.9735%)
WITH click_conv AS (
    SELECT c.click_id, r.cuisine, MAX(CASE WHEN o.status = 'delivered' THEN 1 ELSE 0 END) AS conv
    FROM ad_clicks c JOIN restaurants r ON c.restaurant_id = r.restaurant_id
    LEFT JOIN orders_final o ON c.customer_id = o.customer_id AND c.restaurant_id = o.restaurant_id
     AND o.order_ts BETWEEN c.click_ts AND c.click_ts + INTERVAL '24 hours'
    GROUP BY 1, 2
)
SELECT cuisine, ROUND(100.0 * AVG(conv), 4) AS conv_pct
FROM click_conv GROUP BY 1 ORDER BY conv_pct DESC;

-- Q9: Post-Launch AOV (Boost: 573.55 vs Non-Boost: 573.92)
WITH br AS (SELECT DISTINCT restaurant_id FROM campaigns)
SELECT CASE WHEN br.restaurant_id IS NOT NULL THEN 'Boost' ELSE 'Non-Boost' END AS segment,
       ROUND(AVG(o.items_value_inr), 2) AS aov_inr
FROM orders_final o LEFT JOIN br ON o.restaurant_id = br.restaurant_id
WHERE o.status = 'delivered'
  AND ((o.city IN ('Bengaluru','Hyderabad','Pune','Chennai') AND o.order_ts >= '2026-06-01')
    OR (o.city NOT IN ('Bengaluru','Hyderabad','Pune','Chennai') AND o.order_ts >= '2026-07-27'))
GROUP BY 1;

-- Q10 & Q14: Weekly GMV (Kolkata W21 drop: -396,176 INR vs All-India W21: +114,736 INR)
SELECT
    1 + DATE_DIFF('day', DATE '2026-04-06', CAST(order_ts AS DATE)) // 7 AS week_num,
    ROUND(SUM(items_value_inr), 2) AS all_india_gmv,
    ROUND(SUM(CASE WHEN city = 'Kolkata' THEN items_value_inr ELSE 0 END), 2) AS kolkata_gmv
FROM orders_final WHERE status = 'delivered'
GROUP BY 1 ORDER BY 1;

-- Q11: Order Status Breakdown -> Delivered 94.46%, Cancelled 3.95%, Payment Failed 1.59%
SELECT status, COUNT(*) AS orders, ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER(), 4) AS pct
FROM orders_final GROUP BY 1;

-- Q12: Top Spending Restaurant -> RCHE093 (Che Street Food Kitchen 93, 40,783.67 INR)
SELECT c.restaurant_id, r.name, r.city, ROUND(SUM(c.cost_inr), 2) AS spend_inr
FROM ad_clicks c JOIN restaurants r ON c.restaurant_id = r.restaurant_id
GROUP BY 1, 2, 3 ORDER BY spend_inr DESC LIMIT 5;

-- Q13: Top 10% Advertisers Spend Share -> 19.2562%
WITH s AS (SELECT restaurant_id, SUM(cost_inr) AS spend FROM ad_clicks GROUP BY 1),
     rk AS (SELECT spend, NTILE(10) OVER (ORDER BY spend DESC) AS decile FROM s)
SELECT ROUND(100.0 * SUM(CASE WHEN decile = 1 THEN spend ELSE 0 END) / SUM(spend), 4) AS top_10_pct_share
FROM rk;

-- Q15: Distinct Customers Click -> Delivered Order -> 34,483 (24h) / 43,177 (anytime)
SELECT
    COUNT(DISTINCT CASE WHEN o.order_ts <= c.click_ts + INTERVAL '24 hours' THEN c.customer_id END) AS customers_24h,
    COUNT(DISTINCT c.customer_id) AS customers_anytime
FROM ad_clicks c JOIN orders_final o
  ON c.customer_id = o.customer_id AND c.restaurant_id = o.restaurant_id
 AND o.order_ts >= c.click_ts AND o.status = 'delivered';

-- DiD Natural Experiment: Early 4 vs Late 5 Cities -> Incremental ROAS = 0.4839x
WITH daily AS (
    SELECT
        CASE WHEN city IN ('Bengaluru','Hyderabad','Pune','Chennai') THEN 'Early_4' ELSE 'Late_5' END AS grp,
        CASE WHEN CAST(order_ts AS DATE) < DATE '2026-06-01' THEN '1_Pre'
             WHEN CAST(order_ts AS DATE) < DATE '2026-07-27' THEN '2_Mid'
             ELSE '3_Post' END AS period,
        COUNT(DISTINCT CAST(order_ts AS DATE)) AS days,
        COUNT(DISTINCT city) AS cities,
        SUM(CASE WHEN status = 'delivered' THEN items_value_inr ELSE 0 END) AS gmv
    FROM orders_final GROUP BY 1, 2
),
piv AS (
    SELECT grp,
           MAX(CASE WHEN period = '1_Pre' THEN gmv / (days * cities) END) AS pre_cd,
           MAX(CASE WHEN period = '2_Mid' THEN gmv / (days * cities) END) AS mid_cd
    FROM daily GROUP BY 1
)
SELECT
    ROUND((MAX(CASE WHEN grp = 'Early_4' THEN mid_cd - pre_cd END) -
           MAX(CASE WHEN grp = 'Late_5' THEN mid_cd - pre_cd END)) * 4 * 56, 2) AS incremental_gmv_inr,
    1905952.83 AS early4_mid_spend_inr,
    ROUND(((MAX(CASE WHEN grp = 'Early_4' THEN mid_cd - pre_cd END) -
            MAX(CASE WHEN grp = 'Late_5' THEN mid_cd - pre_cd END)) * 4 * 56) / 1905952.83, 4) AS incremental_roas
FROM piv;