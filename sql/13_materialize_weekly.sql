USE promosense;
CREATE TABLE IF NOT EXISTS agg_weekly_sales (
    week_no SMALLINT NOT NULL PRIMARY KEY,
    line_count BIGINT NOT NULL, baskets BIGINT NOT NULL, quantity_raw BIGINT,
    recorded_sales DECIMAL(22,2), discounted_sales DECIMAL(22,2), estimated_customer_paid DECIMAL(22,2)
) ENGINE=InnoDB;

INSERT INTO agg_weekly_sales
SELECT incoming.* FROM (
    SELECT week_no, COUNT(*) AS line_count, COUNT(DISTINCT basket_id) AS baskets,
           SUM(quantity) AS quantity_raw, SUM(sales_value) AS recorded_sales,
           SUM(CASE WHEN is_discounted THEN sales_value ELSE 0 END) AS discounted_sales,
           SUM(sales_value + coupon_disc) AS estimated_customer_paid
    FROM fact_transaction GROUP BY week_no
) AS incoming
ON DUPLICATE KEY UPDATE line_count=incoming.line_count, baskets=incoming.baskets,
    quantity_raw=incoming.quantity_raw, recorded_sales=incoming.recorded_sales,
    discounted_sales=incoming.discounted_sales, estimated_customer_paid=incoming.estimated_customer_paid;
