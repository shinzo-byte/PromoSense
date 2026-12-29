USE promosense;
CREATE OR REPLACE VIEW v_weekly_sales AS
SELECT week_no, COUNT(*) AS line_count, COUNT(DISTINCT basket_id) AS baskets,
       SUM(quantity) AS quantity_raw, SUM(sales_value) AS recorded_sales,
       SUM(CASE WHEN is_discounted THEN sales_value ELSE 0 END) AS discounted_sales,
       SUM(sales_value + coupon_disc) AS estimated_customer_paid
FROM fact_transaction GROUP BY week_no;

CREATE OR REPLACE VIEW v_weekly_category_sales AS
SELECT t.week_no, COALESCE(p.commodity_desc, 'Unknown') AS category,
       COUNT(*) AS line_count, COUNT(DISTINCT t.basket_id) AS baskets,
       SUM(t.sales_value) AS recorded_sales
FROM fact_transaction t JOIN dim_product p USING (product_id)
GROUP BY t.week_no, COALESCE(p.commodity_desc, 'Unknown');

CREATE OR REPLACE VIEW v_campaign_summary AS
SELECT c.campaign, c.description, c.start_day, c.end_day,
       COALESCE(a.assigned_households, 0) AS assigned_households,
       COALESCE(r.redemption_events, 0) AS redemption_events
FROM dim_campaign c
LEFT JOIN (
    SELECT campaign, COUNT(*) AS assigned_households FROM bridge_household_campaign GROUP BY campaign
) a USING (campaign)
LEFT JOIN (
    SELECT campaign, COUNT(*) AS redemption_events FROM fact_coupon_redemption GROUP BY campaign
) r USING (campaign);

CREATE OR REPLACE VIEW v_promotion_state_key AS
SELECT product_id, store_id, week_no, COUNT(*) AS state_rows,
       COUNT(DISTINCT display, mailer) AS distinct_flag_pairs,
       MAX(CASE WHEN display <> '0' THEN 1 WHEN display = '0' THEN 0 END) AS any_display,
       MAX(CASE WHEN mailer <> '0' THEN 1 WHEN mailer = '0' THEN 0 END) AS any_mailer
FROM stg_promotion_state GROUP BY product_id, store_id, week_no;
