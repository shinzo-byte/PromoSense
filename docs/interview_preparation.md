# PromoSense interview preparation

## 30 seconds

I built PromoSense from the Dunnhumby Complete Journey dataset to examine how promotions relate to sales, stockpiling, and product switching. I verified 39.6 million source rows, loaded the retail data into MySQL, compared chronologically validated models, and connected the measured outputs to a React and FastAPI dashboard.

## One minute

PromoSense uses eight anonymized sales, product, household, campaign and coupon tables. I profiled the raw files before cleaning, removed 5,164 duplicate coupon mappings, and retained promotion states whose flags differ. I reconciled $8.06 million in recorded sales between Python and MySQL and ran 41 business SQL queries. The models predict campaign redemption, a baseline sales proxy, product switching, and next purchase. The assistant retrieves cited evidence and uses an aggregate, read-only MySQL account for supported natural-language questions.

## Three-minute outline

1. Describe incremental demand, shifted demand and switching as different business questions.
2. Walk through checksum → raw CSV → cleaned Parquet/CSV → MySQL → analytics and feature sets.
3. Explain one join risk and how reuse of transaction grain protects revenue.
4. Explain the chronological splits, model comparison, SHAP outputs and limits of individual offer eligibility.
5. Show the 53-question retrieval and SQL evaluation. Compare model-only generation with the tested template-assisted path.
6. Finish with data limitations and how a controlled repeat promotion plus finance inputs would improve decisions.

## Questions and short answers

| Question | Answer |
|---|---|
| Why this dataset? | It joins household purchase patterns with coupons and campaign timing in one consistent indexed retail history. |
| How did you handle 36.8 million promotion-state rows? | Streamed the CSV, used Arrow-backed strings and compressed Parquet, and loaded the data in bulk into MySQL. |
| Why use MySQL? | Reproducible typed SQL, constraints, aggregate views and the requested Workbench/Power BI path. |
| What inflated transaction rows? | A household-only campaign join repeated each matching purchase line per campaign assignment. |
| How was promotion performance evaluated? | Compare assigned households and mapped products in fully observed windows using pre-period daily receipts as a descriptive reference. |
| What data is needed for causation? | A valid treatment/control assignment and comparison, exposure data, and alternatives such as stock availability and seasonality. |
| How was stockpiling scored? | Compare both current units and next complete gap with the same household and product's prior behavior. Report threshold sensitivity. |
| How did you check cannibalization? | Identify observed switches, screen same-manufacturer product pairs and compare portfolio totals. Real launches and counterfactual sales require other data. |
| Why include XGBoost and LightGBM? | Boosted trees capture nonlinear effects and are suitable comparators to logistic regression and forests on tabular features. |
| What did deep learning add? | Visit sequences enabled recurrent predictors, and co-baskets enabled embeddings. The measured uplift versus a simple visit baseline was small. |
| How was data leakage reduced? | Point-in-time features, matured labels at split boundaries, and preprocessing fit on training data. |
| What is SHAP? | It expresses how model inputs contribute to a fitted score with respect to a baseline. |
| Why include RAG? | It ties explanations to measured reports and makes citations inspectable. |
| How does FAISS retrieval work? | Encode text as normalized MiniLM vectors and rank by inner product, equal to cosine similarity after normalization. |
| How does the agent choose tools? | Route recognized retail intents into a bounded LangGraph state and validate tool inputs and outputs. |
| How do you reduce unsupported LLM claims? | Display report-derived numbers, approved source excerpts and vetted SQL results. Insufficient-evidence questions abstain. |
| How does Text-to-SQL work? | Supply the approved view schema, validate generated SELECT and execute with narrow permissions. |
| How would you scale? | Incremental loads, indexed materialized aggregates, partitioned facts where justified, shared cache/rate limiting and versioned model artifacts. |

See [Phase 1 questions](phase_1_interview_qa.md) for source-model discussion and [methodology](methodology.md) for exact definitions.

## Resume bullets

- Profiled 39.6M anonymized retail source records, implemented checksum-preserving Parquet/CSV cleaning, and reconciled $8.06M in retailer receipts across Python and MySQL.
- Wrote and executed 41 MySQL business queries and evaluated four chronological prediction tasks covering campaign redemption, weekly baseline units, switching and repurchase timing.
- Built a React and FastAPI retail dashboard with MiniLM/FAISS retrieval, LangGraph routing and guarded, read-only MySQL access, and benchmarked it on 53 business questions.

## Role-specific summaries

- **Data Analyst** — Retail ingestion, SQL analysis, Python charts, KPI definitions, and Power BI model resources.
- **Business Analyst** — Promotion window assessment, stockpiling screens, portfolio transition analysis, and transparent discount scenarios.
- **Data Scientist** — RFM clustering, controlled time-split feature engineering, statistical comparisons, and evaluated predictive models.
- **Machine Learning Engineer** — Reusable training and inference, persisted pipelines, PyTorch experiments, SHAP outputs, and FastAPI serving.
- **Generative AI Engineer** — Persistent FAISS retrieval, approved evidence and citation evaluation, configurable LLMs, and bounded LangGraph workflows.
