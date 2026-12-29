USE promosense;
-- Run once after loading the 36.8M source rows. The leading columns
-- support products over weeks and preserve repeated source states.
CREATE INDEX ix_state_product_week_store ON stg_promotion_state (product_id, week_no, store_id);
ANALYZE TABLE fact_transaction, dim_product, stg_promotion_state;
EXPLAIN SELECT SUM(sales_value) FROM fact_transaction WHERE week_no = 24;
