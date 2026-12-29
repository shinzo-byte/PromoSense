# PromoSense Project Progress

Last updated on 2026-12-29.

Development is authorized through Phase 24. Each phase records measured results and any external access needed for verification.

| Release | Phases | Current status |
|---|---|---|
| V1 — Data Analyst | 1–9 and 16 | Data, SQL and analytics verified. Power BI Desktop verification awaits Windows. |
| V2 — Data Science and ML | 10–15 | Models trained and evaluated. SHAP and simulation outputs executed. |
| V3 — Generative AI and Full Stack | 17–24 | Local model, retrieval, MySQL and app flows verified. Hosted deployment and Docker verification remain open. |

## Phases 2–24 delivery log

| Phase | Evidence and status |
|---|---|
| 2 · Data cleaning | Eight CSV and eight Parquet exports. 5,164 exact coupon mapping repeats removed. Raw checksums unchanged. [Audit](reports/phase2_quality.json) |
| 3 · MySQL | MySQL 8.4 loaded all eight cleaned tables, reconciled 2,595,732 fact rows and $8,057,463.08, and executed 41 queries. [SQL results](reports/sql_cases.json) |
| 4 · EDA | Daily and weekly sales, category and store summaries, customer and basket plots, cohorts, Pareto and switching charts. Calendar dates are unavailable. [Notebook](notebooks/03_exploratory_data_analysis.ipynb) |
| 5 · Business metrics | Implemented core sales, customer, discount and switching metrics. Python/MySQL revenue reconciled. Power BI cross-validation awaits Desktop. [Metric contract](docs/methodology.md) |
| 6 · Segmentation | Compared K-means, hierarchical clustering, and DBSCAN. Reproduced all 2,500 selected segment assignments in the serialized model. [Profiles](reports/segmentation_profiles.csv) |
| 7 · Promotion statistics | Executed before/during/after windows, paired tests, bootstrap intervals, and FDR adjustment. The observed comparison has no verified causal control design. [Results](reports/promotion_windows.csv) |
| 8 · Stockpiling | Executed within-household history comparisons and threshold sensitivity. Completed follow-ups define the evaluation sample. [Results](reports/stockpiling_sensitivity.csv) |
| 9 · Cannibalization | Ran product switching, manufacturer and portfolio screening, cross-price regressions, Apriori and FP-Growth. Portfolio loss remains observational. [Candidates](reports/portfolio_pair_screen.csv) |
| 10 · Features | Built point-in-time training sets with prior-only features and purged label boundaries. [Code](src/feature_engineering.py) |
| 11 · Models | Trained coupon-campaign redemption, sales baseline, switching and next-purchase models. Checked native XGBoost, LightGBM and CatBoost. Uplift needs verifiable treatment and controls. [Report](reports/model_evaluation.json) |
| 12 · Evaluation | Published held-out classification, regression and segmentation metrics, threshold and calibration results, and expanding-window checks for redemption and sales. [Comparison](reports/model_comparison.md) |
| 13 · Deep learning | Trained ANN, LSTM, GRU, co-basket embeddings and next-category GRU. Compared held-out category recommendations with popularity. [Results](reports/deep_learning_evaluation.json) |
| 14 · SHAP | Executed global, dependence, and individual explanations for the redemption forest. [SHAP results](reports/shap_summary.json) |
| 15 · Optimization | Executed a labeled illustrative scenario grid. Real margin, cost, and campaign expense remain external inputs. [Simulation](reports/discount_simulation_example.json) |
| 16 · Power BI | Delivered model guidance, eight page layouts, DAX, Power Query, and theme. PBIX authoring and Desktop interaction checks require Windows. [Build resources](powerbi/dashboard_guide.md) |
| 17 · RAG | Ran pinned MiniLM and FAISS over approved reports, Markdown and metric definitions. [Retrieval code](rag/index.py) |
| 18 · LLM and SQL | Ran Ollama structured generation and read-only MySQL endpoints. Gemini configuration is provided. Template-assisted results and model-only performance are distinguished. [Evaluation](reports/assistant_evaluation.json) |
| 19 · Agent | Ran bounded LangGraph routing and multi-tool evidence on local business questions. [Graph](backend/agents/assistant.py) |
| 20 · API | Verified health, reports, inference, cited retrieval, abstention, and natural-language SQL through the local API. [Backend](backend/main.py) |
| 21 · React | Built production bundle and checked the local React proxy against real API results. Remote rendered QA awaits a reachable preview. [Frontend](frontend/src/main.jsx) |
| 22 · AI evaluation | Ran 53 labeled cases across retrieval, grounded abstention, routing, and SQL. Only three gold SQL cases were used. [Results](reports/assistant_evaluation.json) |
| 23 · Publication and deployment | GitHub repository, CI workflow, Dockerfiles, Compose and Netlify static configuration. Container and hosted verification remain open. [Deployment](deployment/deployment_guide.md) |
| 24 · Business report and interviews | Delivered executive evidence and recommendations, interview narratives, role summaries, and verified résumé bullets. [Interview notes](docs/interview_preparation.md) |

## Phase 1 — Project and dataset understanding

Phase 1 is implemented, verified locally, and published on GitHub.

## Executive status

| Area | Status | Evidence |
|---|---|---|
| Local repository and `main` branch | Complete | Git initialized under the `PromoSense` directory |
| GitHub account verification | Complete | Connected account returned `shinzo-byte` (ID 274495168) |
| Existing repository safety check | Complete | `shinzo-byte/PromoSense` returned 404 before creation; no existing repository was overwritten |
| Professional directory structure | Complete | Required Phase 1 files plus later-phase directory boundaries created |
| Real dataset download | Complete | Eight expected CSVs downloaded from Kaggle and SHA-256 verified |
| Whole-dataset profiling | Complete | 39,609,514 rows scanned in chunks |
| Inventory and data dictionary | Complete | CSV, JSON, and Markdown reports generated |
| ER diagram and relationship audit | Complete | Logical Mermaid ERD and nine domain-coverage checks |
| Phase 1 notebook | Complete | 28 cells, 9 executable code cells, all executed without stored errors |
| Automated tests | Complete locally | 10 tests passed and the artifact validator passed |
| Git commit | Complete | Phase 1 snapshot `c5e86b801646c7a4a442b8d0eab145051501b11d` |
| GitHub push and remote verification | Complete | Public `main` matches the published local Git commit. The README, notebook, schema, reports, and test workflow were checked against their local Git objects. |

## Environment audit

Observed local development environment:

- macOS 26.6.2 on Apple Silicon (`arm64`)
- Python 3.9.6
- Git 2.50.1
- Node.js 24.24.0
- approximately 95 GiB free disk before data download
- GitHub connector authenticated as `shinzo-byte`

Initially unavailable:

- GitHub CLI
- Kaggle CLI and Kaggle credentials
- Jupyter and the Python data stack
- Docker
- MySQL and MySQL Workbench
- Power BI Desktop
- npm

Phase 1 Python dependencies were installed in the isolated `.venv` directory. The public Kaggle API worked without credentials. Missing MySQL, Power BI, Docker, and frontend tooling do not block Phase 1; they remain requirements for later phases.

## Phase 1 checklist

### Completed

- [x] Explain the business problem in simple English.
- [x] Inspect the empty starting workspace and available developer tools.
- [x] Verify the authenticated GitHub account is `shinzo-byte`.
- [x] Confirm no accessible `shinzo-byte/PromoSense` repository existed before setup.
- [x] Initialize a local Git repository with default branch `main`.
- [x] Configure a privacy-preserving local Git author (`shinzo-byte` noreply address).
- [x] Configure the intended `origin` URL.
- [x] Create the requested professional repository structure.
- [x] Create pinned Phase 1 runtime and development dependencies.
- [x] Create `.gitignore`, `.env.example`, MIT code license, and configuration files.
- [x] Implement an idempotent KaggleHub/public-API downloader.
- [x] Safely extract and checksum the eight actual CSVs.
- [x] Preserve and ignore raw data and the local dataset manifest.
- [x] Profile all 39.6 million source rows using chunks.
- [x] Generate file, schema, missingness, duplicate, key, memory, time, purpose, and limitation metadata.
- [x] Generate a professional data dictionary with safe example formats.
- [x] Measure nine referential key-domain relationships.
- [x] Explain household, transaction, basket, product, manufacturer, store, campaign, promotion, coupon, redemption, and category.
- [x] Document table grain and join hazards.
- [x] Create an initial Mermaid ER diagram.
- [x] Create and execute `01_dataset_understanding.ipynb` from top to bottom.
- [x] Create Jupyter and Google Colab instructions.
- [x] Create Phase 1 tests and validation commands.
- [x] Create learning notes and 22 Phase 1 interview questions with answers.
- [x] Keep Phase 2 implementation out of scope.

### Publication

- [x] Create the public GitHub repository using the authenticated `shinzo-byte` account.
- [x] Commit the verified Phase 1 snapshot and push `main` without force.
- [x] Verify the README, notebook, reports, schema, and workflow on GitHub.

### Blocked or unavailable external tools

- MySQL, MySQL Workbench, Docker, Power BI Desktop, and npm were unavailable during the environment audit.
- GitHub CLI 2.108.0 was installed in the ignored project virtual environment for publication.
- Raw data stays local. The repository contains the download code and aggregate metadata.

## Actual dataset results

### Source inventory

| Metric | Verified value |
|---|---:|
| Source files | 8 |
| Total source rows | 39,609,514 |
| Total schema columns across tables | 46 |
| Extracted source bytes | 847,048,344 |
| Extracted source size | 807.81 MiB |
| Transaction lines | 2,595,732 |
| Transacting households | 2,500 |
| Distinct baskets | 276,484 |
| Purchased products | 92,339 |
| Product-master rows | 92,353 |
| Stores in transactions | 582 |
| Relative transaction day range | 1–711 |
| Relative transaction week range | 1–102 |
| Demographic household rows | 801 |
| Campaigns | 30 |
| Campaign-assigned households | 1,584 |
| Coupon codes in mapping | 1,135 |
| Recorded redemption events | 2,318 |

### Data quality and relationship observations

- pandas detected zero empty/NA cells using the source read settings. This does not rule out whitespace or semantic missing codes.
- Seven tables had zero repeated full-row fingerprints.
- `coupon.csv` had 5,164 exact duplicate records and the same number of repeated coupon-product-campaign candidate keys.
- `causal_data.csv` had zero exact full-row duplicates but 15,245 repeated product-store-week candidate keys. Repeats can therefore contain differing display or mailer values.
- Product, campaign, coupon, coupon-campaign, demographic-household, and campaign-household domains had 100% measured distinct-key coverage in nine checks.
- Demographic coverage is partial: 801 demographic households versus 2,500 transacting households.
- A household-only transaction-to-campaign join would create 14,025,241 rows from 2,291,916 matching transaction lines, adding 11,733,325 repeated lines (6.119×).

These are data-foundation findings. They are not claims that a promotion was effective, a customer stockpiled, or a product caused cannibalization.

## What we implemented

### Reproducible acquisition

`scripts/download_dataset.py`:

- accepts the official Kaggle dataset identifier;
- tries KaggleHub and a public API fallback;
- never prints or writes credentials;
- rejects unsafe archive paths;
- atomically extracts expected files;
- validates non-empty files;
- records file sizes and SHA-256 checksums in a local ignored manifest;
- skips valid existing data unless forced.

### Memory-conscious profiling

`src/data_loader.py` and `scripts/build_dataset_inventory.py`:

- read CSVs in configurable chunks;
- accumulate row, missingness, type, uniqueness, and time-range metadata;
- write row and key fingerprints to temporary disk files;
- sort the fingerprints to count repeats beyond the first;
- generate inventory, dictionary, JSON profile, and relationship reports;
- remove temporary fingerprint files even if processing fails.

### Teaching notebook

`notebooks/01_dataset_understanding.ipynb`:

- explains inputs, processing, outputs, and business meaning;
- displays verified inventory and structural previews for every table, with optional local display of actual non-identifier values;
- explains all requested retail entities and table grains;
- shows a logical ERD;
- demonstrates cardinalities with real tables;
- displays relationship-domain checks;
- measures an actual duplicate-producing join;
- separates supported, assumption-dependent, and unsupported questions;
- records limitations and the Phase 2 boundary.

## Why we implemented it

Later promotion, stockpiling, and cannibalization analysis depends on correct grain and keys. Phase 1 makes the evidence auditable before cleaning or modeling begins. It also makes the project reproducible for GitHub reviewers and Google Colab users without redistributing source data or credentials.

## Concepts learned

- business problem framing versus technical implementation;
- row grain and entity definitions;
- candidate, primary, foreign, and composite keys;
- one-to-one, one-to-many, and many-to-many relationships;
- bridge tables;
- referential integrity and orphan checks;
- exact duplicates versus duplicate candidate keys;
- join multiplication and metric reconciliation;
- chunked processing for large CSVs;
- raw/processed/features data zones;
- checksums and data lineage;
- measured fact versus inference, simulation, and unsupported claim;
- correlation versus causation;
- reproducible notebooks and environment isolation.

## Important code explanations

1. `validate_expected_files` verifies exact filenames and non-zero sizes before profiling.
2. `iter_csv_chunks` prevents the 663.62 MiB promotion-state CSV from being loaded as a roughly 4.80 GiB pandas table.
3. `hash_pandas_object(..., index=False)` creates deterministic 64-bit row or key fingerprints without treating the DataFrame index as source data.
4. Fingerprints are persisted and sorted on disk, so duplicate counts do not require one large in-memory hash array.
5. `finally` blocks delete temporary fingerprint files, protecting the workspace after failures.
6. Relationship checks compare distinct child and parent domains; they do not silently remove orphans.
7. The notebook uses per-column sample labels to show repeated identifiers. Public outputs show value types and missingness. Actual non-identifier values are available in local runs.
8. The campaign-join demonstration multiplies per-household counts mathematically instead of materializing a 14-million-row result.

## Files created

Main Phase 1 deliverables:

- `README.md`
- `PROJECT_PROGRESS.md`
- `requirements.txt`, `requirements-dev.txt`
- `.gitignore`, `.env.example`, `LICENSE`
- `configs/config.yaml`, `configs/model_config.yaml`, `configs/financial_assumptions.yaml`
- `scripts/download_dataset.py`
- `scripts/build_dataset_inventory.py`
- `scripts/create_phase1_notebook.py`
- `scripts/validate_phase1.py`
- `src/data_loader.py`, `src/utils.py`
- `notebooks/01_dataset_understanding.ipynb`
- `reports/dataset_inventory.csv`
- `reports/data_dictionary.csv`
- `reports/dataset_profile.json`
- `reports/relationship_checks.csv`
- `reports/source_checksums.sha256`
- `docs/business_problem.md`
- `docs/dataset_inventory.md`
- `docs/data_dictionary.md`
- `docs/database_schema.md`
- `docs/architecture.md`
- `docs/assumptions.md`
- `docs/learning_notes.md`
- `docs/phase_1_interview_qa.md`
- `tests/test_data_loader.py`, `tests/test_phase1_artifacts.py`
- `.github/workflows/tests.yml`

Future-phase folders are tracked but remain intentionally empty.

## Commands to run

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python scripts/download_dataset.py --output-dir data/raw
python scripts/build_dataset_inventory.py --data-dir data/raw
python scripts/create_phase1_notebook.py
jupyter nbconvert --execute --to notebook --inplace \
  --ExecutePreprocessor.timeout=600 notebooks/01_dataset_understanding.ipynb
python scripts/validate_phase1.py
pytest
```

## Business meaning of Phase 1

Phase 1 does not choose a successful campaign. It establishes that later calculations must:

- resolve coupon duplicates before counting eligible mappings;
- resolve promotion-state candidate-key conflicts before transaction joins;
- retain transaction grain when adding campaign data;
- treat demographics as partial enrichment;
- use relative, not calendar, time language;
- avoid causal or profitability claims without the required evidence.

## Common mistakes to avoid

- calling an `ID` column unique without testing it;
- using row count as basket count;
- joining campaign assignments to every household transaction;
- joining causal data on product alone;
- summing basket totals after returning to line grain;
- treating whitespace as meaningful without investigation;
- assuming campaign assignment equals exposure;
- interpreting relative day numbers as dates;
- calling first observed sale a launch;
- committing raw data, `.env`, API keys, or Kaggle credentials;
- reporting expected counts as executed results.

## Interview questions with short answers

1. **Why start with grain?** Because correct code can still produce wrong totals when tables at different grains are joined.
2. **Why is `campaign_table` a bridge?** Households can have many campaigns and campaigns contain many households.
3. **How did you handle 36.8 million rows?** I streamed CSV chunks and used disk-backed hashes for duplicates.
4. **What did duplicate testing reveal?** Coupon mappings contain 5,164 exact repeats, and promotion-state product-store-week keys repeat 15,245 times.
5. **How did you test referential integrity?** I compared distinct child key domains against proposed parent domains and reported orphan counts and coverage.
6. **Why not commit raw files?** They are large and governed by separate dataset terms; a reproducible downloader is safer.
7. **Can this dataset prove promotion lift?** Not from descriptive comparisons alone; a credible counterfactual and causal assumptions are required.
8. **Why is the first sale not a launch?** The extract may begin after launch or omit earlier stores and activity.

See [docs/phase_1_interview_qa.md](docs/phase_1_interview_qa.md) for 22 detailed questions and answers.

## GitHub commit status

- [Public repository](https://github.com/shinzo-byte/PromoSense)
- Default branch `main`, tracked locally as `origin/main`.
- [Published Phase 1 snapshot](https://github.com/shinzo-byte/PromoSense/commit/c5e86b801646c7a4a442b8d0eab145051501b11d)
- [GitHub Actions workflow](https://github.com/shinzo-byte/PromoSense/actions/workflows/tests.yml)

The clean local export passed 10 tests and the artifact validator without the raw dataset. The inventory, dictionary, and relationship CSVs also reproduced byte for byte from the complete dataset.

## Next phase

Phase 2 investigates missingness, whitespace and sentinel codes, exact and key duplicates, types, relative days and checkout times, transaction signs, recorded discounts, referential coverage, outliers, and memory optimization.
