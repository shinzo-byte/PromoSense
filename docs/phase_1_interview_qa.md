# Phase 1 interview questions and answers

## 1. What problem does PromoSense solve?

PromoSense studies whether FMCG promotions create additional demand, shift future purchases into the promotion period, or move customers between related products. Phase 1 builds a verified data foundation before any business conclusion is made.

## 2. Why did you choose the Dunnhumby Complete Journey dataset?

It connects anonymized household shopping behaviour with products, baskets, campaigns, coupons, and promotional conditions over time. That combination supports the project's three themes better than a single sales table would. It still lacks some financial and causal information, which I document rather than invent.

## 3. What is table grain, and why is it important?

Grain is what one row represents. I establish grain before joining because tables at different grains can multiply rows. A product-level record joined correctly to transaction lines is one-to-many; a campaign assignment joined to all household transactions without timing logic can inflate sales.

## 4. What is the likely grain of the transaction table?

It is expected to be a product line inside a basket, not one entire basket. I verify that by examining repeated basket identifiers, product combinations, and duplicate candidate keys rather than trusting the filename.

## 5. Why is basket ID not automatically a transaction primary key?

A basket normally contains multiple products, so the same basket ID appears on several line rows. A transaction-line key may need basket, product, and an occurrence rule, or a generated line identifier in the designed database.

## 6. What is a bridge table?

A bridge resolves a many-to-many relationship. The campaign assignment table is expected to bridge households and campaigns: many households can belong to one campaign, and a household can be associated with multiple campaigns.

## 7. How can a join inflate revenue?

Suppose one transaction matches three campaign rows because I joined only on household. That transaction's sales value appears three times. Summing after the join reports triple the original revenue. I compare row counts and sales totals before and after joins and join only at a validated grain.

## 8. What is the difference between a candidate key, primary key, and foreign key?

A candidate key is a possible unique identifier found during profiling. A primary key is the identifier selected and enforced in the database design. A foreign key is a column or column set that references a parent key. Phase 1 discovers candidates; Phase 3 will enforce valid database constraints.

## 9. How do you test referential integrity?

I compare distinct child values with the proposed parent key, count unmatched values, and count the child rows affected. For example, I check whether transaction product identifiers exist in the product master. I report exceptions instead of silently removing them.

## 10. Why preserve raw data unchanged?

It keeps the original evidence available, makes cleaning auditable, and allows the pipeline to be rerun when a rule changes. Cleaned and feature data go into separate directories so they cannot be confused with the source.

## 11. Why are the raw files not committed to GitHub?

They are large and governed by the dataset's own license. A reproducible download script is safer and keeps credentials and source records out of Git. The repository stores code, aggregate metadata, and documentation.

## 12. How did you handle a very large CSV in Phase 1?

I profile it in chunks. Each chunk updates counts, missingness, value ranges, and other summaries, then is released. This reduces peak memory while preserving whole-file totals. I avoid claiming that a sample represents full-file quality.

## 13. Why use pandas in Phase 1?

pandas provides transparent table inspection, data types, missing-value summaries, grouping, and joins. It is widely understood in interviews and notebooks. I use chunked reads where a full in-memory DataFrame is not appropriate.

## 14. Why use Parquet later if the source is CSV?

Parquet stores types, compresses data, and can read selected columns efficiently. That makes repeated analytics faster. I still preserve the raw CSV because Parquet is a derived representation, not the original source.

## 15. Can this dataset prove promotional lift?

Not from a before-and-during comparison alone. Promotions may target particular households or occur during seasonal demand. A causal estimate requires a defensible counterfactual, valid comparison data, timing, and tested assumptions. Phase 1 documents what exposure and control information is actually available.

## 16. Why is campaign assignment not the same as exposure?

Assignment shows that a household was recorded against a campaign. It does not show that the household noticed or understood the message. Treating assignment as exposure would be a measurement assumption that must be stated.

## 17. Can coupon redemption prediction use all non-redemptions as negative examples?

Not safely. A household that did not redeem may never have been eligible or exposed. Later modeling must construct negative examples from verified eligibility when possible; otherwise it should choose a target that the data supports.

## 18. Why do you not call the first observed sale a product launch?

The dataset may start after launch, omit some stores, or miss earlier purchases. The first observed sale only describes this extract. A true launch claim requires external product lifecycle data.

## 19. What is the biggest Phase 1 risk?

The biggest risk is a plausible-looking but grain-invalid join. It can corrupt every later metric while producing no software error. That is why the inventory, candidate keys, relationship checks, and join warnings are deliverables, not optional documentation.

## 20. Which questions require additional data?

Historical profitability needs product cost, margin, and campaign expense. Stronger causal analysis may need reliable exposure, control groups, inventory, availability, and external calendar factors. Product-launch cannibalization needs verified launch dates. These inputs are marked unsupported or simulated until supplied.

## 21. How did you make the project reproducible?

I use a dataset identifier, an idempotent download script, pinned dependencies, repository-relative paths, reusable loaders, generated inventory reports, tests, and an executable notebook. Secrets and raw data are excluded, so another user can rebuild the evidence from the documented source.

## 22. What did Phase 1 deliver, and what did it intentionally not deliver?

It delivered acquisition, profiling, a dictionary, relationship design, an ER diagram, an executed understanding notebook, and documentation. It intentionally did not clean data, create MySQL tables, calculate final KPIs, train models, or claim business impact. Those tasks start only in their approved phases.
