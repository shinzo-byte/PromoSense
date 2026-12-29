USE promosense;

-- Q39 What lagged sales features are available for weekly forecasting?
SELECT week_no, recorded_sales, LAG(recorded_sales,1) OVER(ORDER BY week_no) lag_1, LAG(recorded_sales,4) OVER(ORDER BY week_no) lag_4 FROM v_weekly_sales;

-- Q40 What is the range of catalog manufacturer diversity by department?
SELECT department, COUNT(DISTINCT manufacturer) distinct_manufacturer_codes FROM dim_product WHERE department IS NOT NULL GROUP BY department ORDER BY distinct_manufacturer_codes DESC LIMIT 10;

-- Q41 What index can support a bounded week-based query?
EXPLAIN SELECT SUM(sales_value) FROM fact_transaction WHERE week_no BETWEEN 20 AND 23;
