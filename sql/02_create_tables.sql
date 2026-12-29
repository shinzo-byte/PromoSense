USE promosense;

CREATE TABLE IF NOT EXISTS dim_product (
    product_id BIGINT NOT NULL PRIMARY KEY,
    manufacturer BIGINT,
    department VARCHAR(100),
    brand VARCHAR(100),
    commodity_desc VARCHAR(150),
    sub_commodity_desc VARCHAR(150),
    curr_size_of_product VARCHAR(100)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS dim_household (
    household_key BIGINT NOT NULL PRIMARY KEY
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS household_demographics (
    age_desc VARCHAR(30), marital_status_code VARCHAR(20), income_desc VARCHAR(40),
    homeowner_desc VARCHAR(60), hh_comp_desc VARCHAR(80), household_size_desc VARCHAR(20),
    kid_category_desc VARCHAR(40), household_key BIGINT NOT NULL PRIMARY KEY
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS dim_store (store_id BIGINT NOT NULL PRIMARY KEY) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS dim_relative_day (
    day SMALLINT NOT NULL PRIMARY KEY,
    week_no SMALLINT NOT NULL
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS dim_campaign (
    description VARCHAR(40), campaign BIGINT NOT NULL PRIMARY KEY,
    start_day SMALLINT NOT NULL, end_day SMALLINT NOT NULL,
    CHECK (start_day <= end_day)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS bridge_household_campaign (
    description VARCHAR(40), household_key BIGINT NOT NULL, campaign BIGINT NOT NULL,
    PRIMARY KEY (household_key, campaign), FOREIGN KEY (campaign) REFERENCES dim_campaign(campaign)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS bridge_coupon_product (
    source_row_id BIGINT NOT NULL UNIQUE, coupon_upc BIGINT NOT NULL,
    product_id BIGINT NOT NULL, campaign BIGINT NOT NULL,
    PRIMARY KEY (coupon_upc, campaign, product_id),
    FOREIGN KEY (campaign) REFERENCES dim_campaign(campaign),
    FOREIGN KEY (product_id) REFERENCES dim_product(product_id)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS fact_coupon_redemption (
    household_key BIGINT NOT NULL, day SMALLINT NOT NULL, coupon_upc BIGINT NOT NULL,
    campaign BIGINT NOT NULL, PRIMARY KEY (household_key, day, coupon_upc, campaign),
    FOREIGN KEY (campaign) REFERENCES dim_campaign(campaign)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS stg_promotion_state (
    source_row_id BIGINT NOT NULL PRIMARY KEY,
    product_id BIGINT NOT NULL, store_id BIGINT NOT NULL, week_no SMALLINT NOT NULL,
    display VARCHAR(12), mailer VARCHAR(12)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS stg_transaction (
    transaction_line_id BIGINT NOT NULL PRIMARY KEY,
    household_key BIGINT NOT NULL, basket_id BIGINT NOT NULL, day SMALLINT NOT NULL,
    product_id BIGINT NOT NULL, quantity BIGINT NOT NULL, sales_value DECIMAL(16,2) NOT NULL,
    store_id BIGINT NOT NULL, retail_disc DECIMAL(16,2) NOT NULL, trans_time VARCHAR(8),
    week_no SMALLINT NOT NULL, coupon_disc DECIMAL(16,2) NOT NULL,
    coupon_match_disc DECIMAL(16,2) NOT NULL,
    minute_of_day SMALLINT, is_discounted BOOLEAN, review_required BOOLEAN NOT NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS fact_transaction (
    transaction_line_id BIGINT NOT NULL PRIMARY KEY,
    household_key BIGINT NOT NULL, basket_id BIGINT NOT NULL, day SMALLINT NOT NULL,
    product_id BIGINT NOT NULL, quantity BIGINT NOT NULL, sales_value DECIMAL(16,2) NOT NULL,
    store_id BIGINT NOT NULL, retail_disc DECIMAL(16,2) NOT NULL, trans_time VARCHAR(8),
    week_no SMALLINT NOT NULL, coupon_disc DECIMAL(16,2) NOT NULL,
    coupon_match_disc DECIMAL(16,2) NOT NULL,
    minute_of_day SMALLINT, is_discounted BOOLEAN, review_required BOOLEAN NOT NULL,
    CONSTRAINT fk_product_transaction FOREIGN KEY (product_id) REFERENCES dim_product(product_id),
    CONSTRAINT fk_household_transaction FOREIGN KEY (household_key) REFERENCES dim_household(household_key),
    CONSTRAINT fk_store_transaction FOREIGN KEY (store_id) REFERENCES dim_store(store_id),
    CONSTRAINT fk_day_transaction FOREIGN KEY (day) REFERENCES dim_relative_day(day),
    INDEX ix_transaction_week_product (week_no, product_id),
    INDEX ix_transaction_basket (basket_id),
    INDEX ix_transaction_household_day (household_key, day)
) ENGINE=InnoDB;
