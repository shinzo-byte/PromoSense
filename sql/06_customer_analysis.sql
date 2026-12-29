USE promosense;

-- Q13 How many households have a demographic match?
SELECT COUNT(*) households, COUNT(d.household_key) with_demographics FROM dim_household h LEFT JOIN household_demographics d USING(household_key);

-- Q14 How many household baskets fall into purchase-frequency bands?
WITH b AS (SELECT household_key, COUNT(DISTINCT basket_id) baskets FROM fact_transaction GROUP BY household_key) SELECT CASE WHEN baskets=1 THEN 'one' WHEN baskets<10 THEN '2–9' ELSE '10+' END band, COUNT(*) households FROM b GROUP BY band;

-- Q15 How much sales activity belongs to each spending quartile?
WITH totals AS (SELECT household_key, SUM(sales_value) spending FROM fact_transaction GROUP BY household_key), tiles AS (SELECT NTILE(4) OVER(ORDER BY spending,household_key) tile, spending FROM totals) SELECT tile, COUNT(*) households, AVG(spending) mean_spending FROM tiles GROUP BY tile;

-- Q16 What are median-range cohort repeat patterns at four weeks?
WITH visit AS (SELECT DISTINCT household_key,week_no FROM fact_transaction), first_visit AS (SELECT household_key, MIN(week_no) cohort FROM visit GROUP BY household_key) SELECT cohort, COUNT(*) observed_household_weeks, COUNT(DISTINCT CASE WHEN week_no=cohort+4 THEN household_key END) active_in_week_four FROM visit JOIN first_visit USING(household_key) GROUP BY cohort ORDER BY cohort;

-- Q17 What is the average gap between distinct household shopping days?
WITH d AS (SELECT DISTINCT household_key, day FROM fact_transaction), g AS (SELECT day, LAG(day) OVER(PARTITION BY household_key ORDER BY day) prior_day FROM d) SELECT AVG(day-prior_day) mean_gap_days FROM g;

-- Q18 Which age bands account for the largest recorded sales in the covered subset?
SELECT d.age_desc, SUM(t.sales_value) recorded_sales FROM fact_transaction t JOIN household_demographics d USING(household_key) GROUP BY d.age_desc ORDER BY recorded_sales DESC;

-- Q19 What is the highest basket-value band by year-like study window?
WITH b AS (SELECT basket_id, MIN(week_no) week_no, SUM(sales_value) recorded_sales FROM fact_transaction GROUP BY basket_id) SELECT CASE WHEN week_no<=52 THEN 'weeks 1–52' ELSE 'weeks 53+' END study_period, MAX(recorded_sales) largest_basket FROM b GROUP BY study_period;

-- Q20 What share of households made repeat basket visits?
WITH b AS (SELECT household_key, COUNT(DISTINCT basket_id) baskets FROM fact_transaction GROUP BY household_key) SELECT AVG(baskets>1) repeat_household_share FROM b;
