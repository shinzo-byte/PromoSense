USE promosense;
SELECT 'staged' AS layer_name, COUNT(*) AS line_count, SUM(sales_value) AS recorded_sales
FROM stg_transaction
UNION ALL
SELECT 'fact', COUNT(*), SUM(sales_value) FROM fact_transaction;

SELECT COUNT(*) AS lines_with_missing_product
FROM stg_transaction s LEFT JOIN dim_product p USING (product_id)
WHERE p.product_id IS NULL;
