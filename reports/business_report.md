# PromoSense retail evidence

## Retail sales and basket economics

The Complete Journey extract contains 2,595,732 transaction lines, 2,500 transacting households and 276,484 baskets. Retailer recorded sales total $8,057,463.08. Average basket value is $29.14. Discounted lines account for 51.00% of recorded sales. `SALES_VALUE` is retailer receipts. Basket-level estimated customer paid is $8,014,851.54 across the extract. The transaction extract covers relative days 1–711 and weeks 1–102.

## Promotion coverage

There are 76 fully observed campaign and window combinations at 14, 28 and 56 days. The comparison covers campaign-assigned households and coupon-mapped products. For the 14-day reference windows, 17 campaigns showed a positive during-campaign sales difference. Among those, 6 had post-window daily sales below their pre-window reference. These descriptive patterns help prioritize review. Selection, seasonality and overlapping campaigns prevent interpreting the differences as incremental causal sales.

## Stockpiling sensitivity

At the 1.5 ratio threshold, 10,141 of 275,174 discounted household–product purchase-day events met the quantity and next-gap criteria (3.69%). The corresponding rate for non-discounted events was 2.08%. The observation applies to repeat purchasers with enough history and an observed follow-up. The score cannot verify intent and misses right-censored repeat intervals.

## Product switching

Among 1,569,589 observed transitions between the primary products on successive household–category purchase-days, 44.72% crossed manufacturer codes. The supplier and product IDs are anonymized. Within-manufacturer switching highlights candidates for portfolio review. Co-basket support or a switching count cannot estimate a causal cannibalization rate.

## Business decisions and limitations

Evaluate promotional outcomes over a follow-up period and compare regular shelf value, retailer receipts, and basket customer-paid estimates using consistent signs. A repeat test with a defensible control group would improve incrementality estimates. Product cost, media spend, true offer exposure, launch dates and out-of-retailer shopping would improve the decision. Simulation outputs depend on user-supplied financial and demand assumptions.

## One campaign for review

Campaign 3 had the largest positive observed sales difference relative to its 14-day pre-window among the fully observed 14-day comparisons (251.09%). The ranking compares observed daily sales of mapped products. It can favor low pre-period baselines and does not establish profitability or causal lift.
