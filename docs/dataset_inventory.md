# Dataset Inventory

Generated from the downloaded CSV files at **2026-12-28T10:49:07.101722+00:00**. These are measured
results, not estimates. Raw records are intentionally excluded from Git.

## Summary

| table            | file_name            | file_size_human   |     rows |   columns |   missing_values |   duplicate_records | memory_human   | time_coverage                                  | grain                                                                                |
|:-----------------|:---------------------|:------------------|---------:|----------:|-----------------:|--------------------:|:---------------|:-----------------------------------------------|:-------------------------------------------------------------------------------------|
| campaign_desc    | campaign_desc.csv    | 540.00 B          |       30 |         4 |                0 |                   0 | 2.64 KiB       | START_DAY=224..659; END_DAY=264..719           | one row per campaign                                                                 |
| campaign_table   | campaign_table.csv   | 93.63 KiB         |     7208 |         3 |                0 |                   0 | 549.17 KiB     | No time index in this table                    | one row per household-campaign assignment                                            |
| causal_data      | causal_data.csv      | 663.62 MiB        | 36786524 |         5 |                0 |                   0 | 4.80 GiB       | WEEK_NO=9..101                                 | one recorded promotion-state row; product-store-week is a non-unique candidate grain |
| coupon           | coupon.csv           | 2.69 MiB          |   124548 |         3 |                0 |                5164 | 2.85 MiB       | No time index in this table                    | one recorded coupon-product-campaign row; duplicate mappings may exist               |
| coupon_redempt   | coupon_redempt.csv   | 52.84 KiB         |     2318 |         4 |                0 |                   0 | 72.56 KiB      | DAY=225..704                                   | one row per observed household coupon-redemption event                               |
| hh_demographic   | hh_demographic.csv   | 43.31 KiB         |      801 |         8 |                0 |                   0 | 352.66 KiB     | No time index in this table                    | one row per household with available demographics                                    |
| product          | product.csv          | 6.13 MiB          |    92353 |         7 |                0 |                   0 | 31.12 MiB      | No time index in this table                    | one row per product                                                                  |
| transaction_data | transaction_data.csv | 135.18 MiB        |  2595732 |        12 |                0 |                   0 | 237.65 MiB     | DAY=1..711; TRANS_TIME=0..2359; WEEK_NO=1..102 | one row per product line within a household basket                                   |

## Candidate keys and duplicate checks

| table            | candidate_keys                              | candidate_key_duplicates                       | duplicate_method                      |
|:-----------------|:--------------------------------------------|:-----------------------------------------------|:--------------------------------------|
| campaign_desc    | CAMPAIGN                                    | CAMPAIGN: 0                                    | sorted pandas uint64 row fingerprints |
| campaign_table   | household_key + CAMPAIGN                    | household_key + CAMPAIGN: 0                    | sorted pandas uint64 row fingerprints |
| causal_data      | PRODUCT_ID + STORE_ID + WEEK_NO             | PRODUCT_ID + STORE_ID + WEEK_NO: 15245         | sorted pandas uint64 row fingerprints |
| coupon           | COUPON_UPC + PRODUCT_ID + CAMPAIGN          | COUPON_UPC + PRODUCT_ID + CAMPAIGN: 5164       | sorted pandas uint64 row fingerprints |
| coupon_redempt   | household_key + DAY + COUPON_UPC + CAMPAIGN | household_key + DAY + COUPON_UPC + CAMPAIGN: 0 | sorted pandas uint64 row fingerprints |
| hh_demographic   | household_key                               | household_key: 0                               | sorted pandas uint64 row fingerprints |
| product          | PRODUCT_ID                                  | PRODUCT_ID: 0                                  | sorted pandas uint64 row fingerprints |
| transaction_data | No explicit line-level key supplied         | Not applicable                                 | sorted pandas uint64 row fingerprints |

## Business purpose and limitations

| table            | business_purpose                                                              | limitations                                                                                                                                                                                                                                                                                   |
|:-----------------|:------------------------------------------------------------------------------|:----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| campaign_desc    | Campaign master with campaign labels and relative start/end days.             | IDs are anonymized; relative day/week values are not verified calendar dates; record-duplicate counts use 64-bit fingerprints. Exposure fields support association analysis but do not alone prove causal lift.                                                                               |
| campaign_table   | Bridge assigning households to marketing campaigns.                           | IDs are anonymized; relative day/week values are not verified calendar dates; record-duplicate counts use 64-bit fingerprints. Exposure fields support association analysis but do not alone prove causal lift.                                                                               |
| causal_data      | Weekly product-store promotion conditions such as display and mailer support. | IDs are anonymized; relative day/week values are not verified calendar dates; record-duplicate counts use 64-bit fingerprints. Exposure fields support association analysis but do not alone prove causal lift. Measured candidate key(s) are non-unique: PRODUCT_ID + STORE_ID + WEEK_NO.    |
| coupon           | Bridge mapping campaign coupons to eligible products.                         | IDs are anonymized; relative day/week values are not verified calendar dates; record-duplicate counts use 64-bit fingerprints. Exposure fields support association analysis but do not alone prove causal lift. Measured candidate key(s) are non-unique: COUPON_UPC + PRODUCT_ID + CAMPAIGN. |
| coupon_redempt   | Observed coupon-redemption events by household and relative day.              | IDs are anonymized; relative day/week values are not verified calendar dates; record-duplicate counts use 64-bit fingerprints. Exposure fields support association analysis but do not alone prove causal lift.                                                                               |
| hh_demographic   | Household-level demographic bands for the covered subset of households.       | IDs are anonymized; relative day/week values are not verified calendar dates; record-duplicate counts use 64-bit fingerprints. Demographics cover only a subset of transacting households.                                                                                                    |
| product          | Anonymized product master and merchandising hierarchy.                        | IDs are anonymized; relative day/week values are not verified calendar dates; record-duplicate counts use 64-bit fingerprints.                                                                                                                                                                |
| transaction_data | Item-level retail purchase lines nested inside shopping baskets.              | IDs are anonymized; relative day/week values are not verified calendar dates; record-duplicate counts use 64-bit fingerprints.                                                                                                                                                                |

## Full machine-readable output

See `reports/dataset_inventory.csv` and `reports/dataset_profile.json`. Memory is
the sum of pandas deep-memory usage for streamed chunks: it estimates the memory
the full inferred table would consume, without loading that table all at once.
