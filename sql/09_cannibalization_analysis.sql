USE promosense;

-- Q34 Which manufacturer codes have the most products in a category?
SELECT p.commodity_desc, p.manufacturer, COUNT(*) products FROM dim_product p WHERE p.commodity_desc IS NOT NULL AND p.manufacturer<>0 GROUP BY p.commodity_desc,p.manufacturer ORDER BY products DESC LIMIT 10;

-- Q35 Which products lead within each of the ten largest manufacturers?
WITH p AS (SELECT d.manufacturer,t.product_id,SUM(t.sales_value) revenue FROM fact_transaction t JOIN dim_product d USING(product_id) WHERE d.manufacturer<>0 GROUP BY d.manufacturer,t.product_id), m AS (SELECT manufacturer,SUM(revenue) total FROM p GROUP BY manufacturer ORDER BY total DESC LIMIT 10), r AS (SELECT p.*,ROW_NUMBER() OVER(PARTITION BY p.manufacturer ORDER BY p.revenue DESC,p.product_id) rank_no FROM p JOIN m USING(manufacturer)) SELECT * FROM r WHERE rank_no=1;

-- Q36 Which top manufacturer sales ranks have ties?
WITH m AS (SELECT p.manufacturer,SUM(t.sales_value) sales FROM fact_transaction t JOIN dim_product p USING(product_id) WHERE p.manufacturer<>0 GROUP BY p.manufacturer), r AS (SELECT *,RANK() OVER(ORDER BY sales DESC) sales_rank FROM m) SELECT * FROM r WHERE sales_rank<=10;

-- Q37 Which product pairs from the same manufacturer and category exist among the first 100 catalog products?
WITH p AS (SELECT * FROM dim_product WHERE manufacturer<>0 AND commodity_desc IS NOT NULL ORDER BY product_id LIMIT 100) SELECT COUNT(*) candidate_pairs FROM p a JOIN p b ON a.manufacturer=b.manufacturer AND a.commodity_desc=b.commodity_desc AND a.product_id<b.product_id;

-- Q38 How does portfolio growth differ across observed week blocks?
WITH m AS (SELECT p.manufacturer,SUM(CASE WHEN t.week_no<=52 THEN t.sales_value ELSE 0 END) first_block,SUM(CASE WHEN t.week_no>52 THEN t.sales_value ELSE 0 END) second_block FROM fact_transaction t JOIN dim_product p USING(product_id) WHERE p.manufacturer<>0 GROUP BY p.manufacturer) SELECT *, (second_block-first_block)/NULLIF(first_block,0) descriptive_growth FROM m ORDER BY second_block DESC LIMIT 10;
