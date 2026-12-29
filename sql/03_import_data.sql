-- Run the CSV loader first: python scripts/load_mysql.py --stage-only
-- Then run this document in Workbench or let the Python loader run it.
USE promosense;
INSERT IGNORE INTO dim_household SELECT DISTINCT household_key FROM stg_transaction;
INSERT IGNORE INTO dim_store SELECT DISTINCT store_id FROM stg_transaction;
INSERT IGNORE INTO dim_relative_day SELECT DISTINCT day, week_no FROM stg_transaction;
INSERT INTO fact_transaction
SELECT staged.*
FROM stg_transaction AS staged
LEFT JOIN fact_transaction AS final USING (transaction_line_id)
WHERE final.transaction_line_id IS NULL;
