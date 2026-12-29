# PromoSense methodology

## Grain and checks

Transactions are product lines. Basket counts use distinct basket IDs. Household identifiers are anonymized and restricted to local processing. The MySQL fact table contains 2,595,732 verified lines and $8,057,463.08 in recorded sales, matching the Python aggregate. MySQL currency columns use decimal cents.

The [41 SQL questions](../reports/sql_cases.json) record the expected output columns, actual preview, and execution time. Representative operators include CTEs, window functions, correlated subqueries, self-joins, grouped comparisons, and EXPLAIN. The [database guide](../deployment/deployment_guide.md) explains Workbench, CSV imports and the local socket setup.

## KPI contract

| KPI | Calculation | Interpretation and limitation |
|---|---|---|
| Recorded sales | Sum sales_value | Retailer receipts inclusive of the source's retail discounts |
| Raw quantity | Sum quantity | Mixed source units. Fuel quantities can dominate the sum. |
| Eligible item quantity | Sum positive quantity after explicitly excluding identified gasoline, coupon, and unknown category groups | Analytical packaged-item proxy. Unit comparability within each retained category still needs investigation. |
| Baskets | Distinct basket_id | Distinct counts are non-additive across products |
| Average order value | Recorded sales / baskets | $100 over four baskets gives $25 per basket |
| Average basket lines | Transaction lines / baskets | Line size includes adjustments and differs from physical units |
| Eligible item ASP | Eligible item recorded sales / eligible item quantity | Interpret within a comparable category and unit |
| Weekly growth | Current weekly receipts / prior weekly receipts - 1 | 120 vs 100 gives 20%. Boundary weeks may be partial. |
| Repeat purchase | Households with multiple baskets / all households | The source samples frequent shoppers |
| Discounted sales share | Discount-flagged line receipts / receipts | Discount flags are realized adjustments rather than campaign attribution |
| Observed campaign lift | During daily sales / pre daily sales - 1 | A descriptive difference across the defined cohort |
| Observed post-promotion dip | Post daily sales / pre daily sales - 1 | A descriptive comparison in observed windows |
| Estimated net change | During and post receipts minus corresponding pre-rate extrapolation | Counterfactual assumption is observational and fragile |
| Campaign redemption share | Distinct assigned household redeemers / assigned households | No individual coupon exposure denominator |
| Switching share | Transitions with changed product or manufacturer / qualifying transitions | Depends on the primary-item rule and observed purchase history |
| Simulated ROI | Incremental profit / estimated campaign investment | Requires user-supplied cost and response assumptions |

Equivalent Power BI definitions are in [DAX measures](../powerbi/dax_measures.md). SQL aggregation publishes a small materialized weekly layer and verifies its totals.

## Campaign, stockpiling and cannibalization

Campaign comparisons use the campaign-assignment and product-eligibility bridges. Before/during/after data covers only fully observed windows. The cohort-based bootstrap resamples households. Paired tests and false discovery rate adjustment quantify observed differences. Tracking targeting, baseline demand, overlapping promotions and availability is necessary for credible causal claims. A valid randomized treatment/control design was not established, so uplift is excluded.

Stockpiling uses within-household historical quantities and previous complete purchase gaps. The published sensitivity table uses thresholds 1.25, 1.5, and 2.0. A completed follow-up is necessary to calculate the gap ratio, leading to a repeat-buyer selection boundary.

Switching reports use the primary purchased product per household–category–day. Same-manufacturer candidate pairs are screened using observed transitions and two equal-length sales periods. Cross-price log regressions control for linear trend and annual-period Fourier proxies. The estimated coefficients omit price endogeneity and assortment changes. Apriori and FP-Growth measure co-basket affinity and cannot establish substitution.

## Model validation

Redemption uses the supported alternative household-campaign target. Baseline sales predicts units for observed product-weeks without recorded discounts. Switching predicts the next primary-product change. The next-purchase regression is conditional on an observable return within the extract. Later repeat behavior is right-censored.

Validation and test cutoffs are chronological and label availability is enforced. Earlier-to-later validation folds for campaign redemption and weekly forecasting are recorded separately. Classification thresholds are selected on validation F1 and evaluated on test data. The simple median won the next-purchase comparison by validation MAE. The LSTM and GRU predictions concern seven-day shopping return, a different target from coupon redemption.

PR-AUC emphasizes ranking of positive rows. A Brier score quantifies probability squared error. MAE is a mean absolute distance and RMSE penalizes large errors more. SHAP splits the model score into feature contributions without requiring changes to any real households.

## Evidence and application

The assistant uses a fixed MiniLM checkpoint and normalized FAISS dot-product similarity. Approved text sources have file, section and optional PDF page metadata. The language model can select relevant passages and draft an aggregate SELECT. Numerical output comes from source rows, models or explicit simulation.

Text-to-SQL restricts statements to dedicated aggregate views, limits rows and query time, and uses a database account with only SELECT grants on those views. The 53-question evaluation distinguishes the template-assisted path from unconstrained model generation before validation. The chat graph limits tool planning to four calls per question and returns errors when evidence is unavailable.
