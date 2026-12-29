USE promosense;

-- Q21 Which campaigns had the most recorded redemption events?
SELECT campaign, description, redemption_events FROM v_campaign_summary ORDER BY redemption_events DESC LIMIT 10;

-- Q22 How do assignment volumes vary by campaign type?
SELECT description, SUM(assigned_households) assignments, SUM(redemption_events) events FROM v_campaign_summary GROUP BY description;

-- Q23 What share of recorded sales came from discounted lines?
SELECT SUM(discounted_sales)/NULLIF(SUM(recorded_sales),0) discounted_sales_share FROM v_weekly_sales;

-- Q24 How does retailer sales differ from estimated customer paid?
SELECT SUM(recorded_sales) recorded_sales, SUM(estimated_customer_paid) estimated_customer_paid FROM v_weekly_sales;

-- Q25 How many product mappings can each campaign coupon cover?
WITH c AS (SELECT campaign,coupon_upc, COUNT(*) mapped_products FROM bridge_coupon_product GROUP BY campaign,coupon_upc) SELECT campaign, MAX(mapped_products) max_eligible_products, AVG(mapped_products) mean_eligible_products FROM c GROUP BY campaign;

-- Q26 Which campaigns ran for longer than their type average?
SELECT campaign, description, end_day-start_day+1 duration FROM dim_campaign AS c WHERE end_day-start_day > (SELECT AVG(i.end_day-i.start_day) FROM dim_campaign i WHERE i.description=c.description);

-- Q27 When did recorded coupon redemptions peak?
SELECT day, COUNT(*) redemption_events FROM fact_coupon_redemption GROUP BY day ORDER BY redemption_events DESC LIMIT 10;

-- Q28 Which source campaigns have no recorded redemption events?
SELECT c.campaign, c.description FROM dim_campaign c WHERE NOT EXISTS (SELECT 1 FROM fact_coupon_redemption r WHERE r.campaign=c.campaign);

-- Q29 How many assignments would a household-only join attach per transaction line?
WITH a AS (SELECT household_key, COUNT(*) assigned FROM bridge_household_campaign GROUP BY household_key) SELECT COUNT(*) line_count, SUM(assigned) naive_join_rows FROM fact_transaction JOIN a USING(household_key);
