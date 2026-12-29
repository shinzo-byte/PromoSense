USE promosense;

-- Q01 What are total recorded sales, baskets and shoppers?
SELECT SUM(sales_value) recorded_sales, COUNT(DISTINCT basket_id) baskets, COUNT(DISTINCT household_key) households FROM fact_transaction;

-- Q02 How many lines were observed per week?
SELECT week_no, line_count FROM v_weekly_sales ORDER BY week_no;

-- Q03 Which weeks had the highest recorded sales?
SELECT week_no, recorded_sales FROM v_weekly_sales ORDER BY recorded_sales DESC LIMIT 10;

-- Q04 How did average basket value vary by week?
SELECT week_no, ROUND(recorded_sales / NULLIF(baskets,0),2) average_order_value FROM v_weekly_sales;

-- Q05 Which categories contributed most to sales?
SELECT category, SUM(recorded_sales) recorded_sales FROM v_weekly_category_sales GROUP BY category ORDER BY recorded_sales DESC LIMIT 10;

-- Q06 Which stores crossed 100,000 in recorded sales?
SELECT store_id, SUM(sales_value) recorded_sales FROM fact_transaction GROUP BY store_id HAVING SUM(sales_value)>100000 ORDER BY recorded_sales DESC;

-- Q07 Which departments appear in the product catalog?
SELECT DISTINCT department FROM dim_product WHERE department IS NOT NULL ORDER BY department;

-- Q08 What was week-over-week sales growth?
WITH w AS (SELECT *, LAG(recorded_sales) OVER(ORDER BY week_no) prior FROM v_weekly_sales) SELECT week_no, recorded_sales, (recorded_sales-prior)/NULLIF(prior,0) growth FROM w ORDER BY week_no;

-- Q09 What is the four-week average and cumulative recorded sales?
SELECT week_no, AVG(recorded_sales) OVER(ORDER BY week_no ROWS BETWEEN 3 PRECEDING AND CURRENT ROW) moving_average, SUM(recorded_sales) OVER(ORDER BY week_no) cumulative_sales FROM v_weekly_sales;

-- Q10 Which categories ranked highest within the latest week?
WITH c AS (SELECT category, week_no, recorded_sales, DENSE_RANK() OVER(PARTITION BY week_no ORDER BY recorded_sales DESC) position FROM v_weekly_category_sales) SELECT * FROM c WHERE week_no=(SELECT MAX(week_no) FROM dim_relative_day) AND position<=5;

-- Q11 How do inclusive campaign durations differ?
SELECT campaign, end_day-start_day+1 AS days FROM dim_campaign ORDER BY days DESC;

-- Q12 What are the sales by checkout hour?
SELECT HOUR(SEC_TO_TIME(minute_of_day * 60)) checkout_hour, SUM(sales_value) recorded_sales FROM fact_transaction WHERE minute_of_day IS NOT NULL GROUP BY HOUR(SEC_TO_TIME(minute_of_day * 60)) ORDER BY checkout_hour;
