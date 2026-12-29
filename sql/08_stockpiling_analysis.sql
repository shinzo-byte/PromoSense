USE promosense;

-- Q30 How long are next recorded visits after discounted versus other shopping days?
WITH d AS (SELECT household_key,day,MAX(is_discounted) has_discount FROM fact_transaction GROUP BY household_key,day), g AS (SELECT has_discount, LEAD(day) OVER(PARTITION BY household_key ORDER BY day)-day gap FROM d) SELECT has_discount, COUNT(gap) completed_gaps, AVG(gap) avg_next_gap FROM g GROUP BY has_discount;

-- Q31 How many discounted positive-quantity lines exceed 12 raw units?
SELECT COUNT(*) observed_lines FROM fact_transaction WHERE is_discounted AND quantity>12;

-- Q32 How does quantity on discounted lines vary by category?
SELECT p.commodity_desc, AVG(t.quantity) mean_raw_quantity, COUNT(*) line_count FROM fact_transaction t JOIN dim_product p USING(product_id) WHERE t.is_discounted AND t.quantity>0 AND p.commodity_desc IS NOT NULL GROUP BY p.commodity_desc ORDER BY line_count DESC LIMIT 15;

-- Q33 What is the distribution of basket sizes by observed discount flag?
WITH b AS (SELECT basket_id,MAX(is_discounted) has_discount,COUNT(*) basket_lines FROM fact_transaction GROUP BY basket_id) SELECT has_discount, AVG(basket_lines) avg_lines, MAX(basket_lines) max_lines FROM b GROUP BY has_discount;
