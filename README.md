# PromoSense

## AI-Powered FMCG Promotion Effectiveness, Customer Stockpiling and Product Cannibalization Intelligence

[![Phase](https://img.shields.io/badge/data%20foundation-Phase%201-0f766e)](PROJECT_PROGRESS.md)
[![Python](https://img.shields.io/badge/python-3.9%E2%80%933.12-3776AB?logo=python&logoColor=white)](requirements.txt)
[![Tests](https://github.com/shinzo-byte/PromoSense/actions/workflows/tests.yml/badge.svg)](https://github.com/shinzo-byte/PromoSense/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/code%20license-MIT-yellow.svg)](LICENSE)

[![Open Phase 1 in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/shinzo-byte/PromoSense/blob/main/notebooks/01_dataset_understanding.ipynb)

PromoSense is an end-to-end retail intelligence project for learning and demonstrating data analytics, SQL, statistics, machine learning, deep learning, Power BI, RAG, LLMs, agentic AI, FastAPI, and React. The project studies three questions that matter to FMCG and CPG teams:

1. Did a promotion create genuinely additional demand?
2. Did customers buy early and then delay their next purchase?
3. Did one product grow by taking demand from another product?

The repository contains the data pipeline, MySQL warehouse, measured analytics, trained-model workflows, Power BI construction resources, and a locally verified React and FastAPI application. The progress log records which deliverables were verified and which require an external environment.

## Start here

- [Run the full project locally](deployment/deployment_guide.md)
- [Executive findings](reports/business_report.md) and [recommendations](reports/recommendations.md)
- [Methods, KPI definitions and limitations](docs/methodology.md)
- [Model comparison](reports/model_comparison.md) and [53-case assistant evaluation](reports/assistant_evaluation.json)
- [Power BI build resources](powerbi/dashboard_guide.md)
- [Interview and résumé preparation](docs/interview_preparation.md)

The measured data pipeline retained **2,595,732** transaction lines and reconciled **$8,057,463.08** between Python and MySQL. The [SQL question bank](reports/sql_cases.json) contains 41 executed business queries. The [model report](reports/model_comparison.md) includes held-out benchmarks and gives the conditions behind each number.

![Recorded sales and discounted line sales by week](reports/figures/weekly_sales.png)

## Executed notebooks

| Topic | GitHub | Interactive runtime |
|---|---|---|
| dataset understanding | [Notebook](notebooks/01_dataset_understanding.ipynb) | [Open in Colab](https://colab.research.google.com/github/shinzo-byte/PromoSense/blob/main/notebooks/01_dataset_understanding.ipynb) |
| data cleaning | [Notebook](notebooks/02_data_cleaning.ipynb) | [Open in Colab](https://colab.research.google.com/github/shinzo-byte/PromoSense/blob/main/notebooks/02_data_cleaning.ipynb) |
| exploratory data analysis | [Notebook](notebooks/03_exploratory_data_analysis.ipynb) | [Open in Colab](https://colab.research.google.com/github/shinzo-byte/PromoSense/blob/main/notebooks/03_exploratory_data_analysis.ipynb) |
| customer segmentation | [Notebook](notebooks/04_customer_segmentation.ipynb) | [Open in Colab](https://colab.research.google.com/github/shinzo-byte/PromoSense/blob/main/notebooks/04_customer_segmentation.ipynb) |
| promotion effectiveness | [Notebook](notebooks/05_promotion_effectiveness.ipynb) | [Open in Colab](https://colab.research.google.com/github/shinzo-byte/PromoSense/blob/main/notebooks/05_promotion_effectiveness.ipynb) |
| stockpiling analysis | [Notebook](notebooks/06_stockpiling_analysis.ipynb) | [Open in Colab](https://colab.research.google.com/github/shinzo-byte/PromoSense/blob/main/notebooks/06_stockpiling_analysis.ipynb) |
| product cannibalization | [Notebook](notebooks/07_product_cannibalization.ipynb) | [Open in Colab](https://colab.research.google.com/github/shinzo-byte/PromoSense/blob/main/notebooks/07_product_cannibalization.ipynb) |
| feature engineering | [Notebook](notebooks/08_feature_engineering.ipynb) | [Open in Colab](https://colab.research.google.com/github/shinzo-byte/PromoSense/blob/main/notebooks/08_feature_engineering.ipynb) |
| machine learning | [Notebook](notebooks/09_machine_learning.ipynb) | [Open in Colab](https://colab.research.google.com/github/shinzo-byte/PromoSense/blob/main/notebooks/09_machine_learning.ipynb) |
| deep learning | [Notebook](notebooks/10_deep_learning.ipynb) | [Open in Colab](https://colab.research.google.com/github/shinzo-byte/PromoSense/blob/main/notebooks/10_deep_learning.ipynb) |
| model explainability | [Notebook](notebooks/11_model_explainability.ipynb) | [Open in Colab](https://colab.research.google.com/github/shinzo-byte/PromoSense/blob/main/notebooks/11_model_explainability.ipynb) |
| marketing optimization | [Notebook](notebooks/12_marketing_optimization.ipynb) | [Open in Colab](https://colab.research.google.com/github/shinzo-byte/PromoSense/blob/main/notebooks/12_marketing_optimization.ipynb) |
| rag implementation | [Notebook](notebooks/13_rag_implementation.ipynb) | [Open in Colab](https://colab.research.google.com/github/shinzo-byte/PromoSense/blob/main/notebooks/13_rag_implementation.ipynb) |
| llm integration | [Notebook](notebooks/14_llm_integration.ipynb) | [Open in Colab](https://colab.research.google.com/github/shinzo-byte/PromoSense/blob/main/notebooks/14_llm_integration.ipynb) |
| business recommendations | [Notebook](notebooks/15_business_recommendations.ipynb) | [Open in Colab](https://colab.research.google.com/github/shinzo-byte/PromoSense/blob/main/notebooks/15_business_recommendations.ipynb) |

Clone the repository in Colab before running a notebook. The published outputs use aggregate evidence. Download source data within your own runtime when you need to rerun cleaning or training.

## Why the business problem is difficult

A promotion-week sales spike can be caused by new demand, seasonality, customers buying earlier, product switching, or selection of households that were already likely to buy. Sales growth therefore does not automatically mean incremental profit.

PromoSense will eventually combine transaction history, campaigns, coupons, product attributes, promotional conditions, customer behavior, predictive models, and evidence-grounded AI tools. Phase 1 first establishes reliable table grain, keys, relationships, data limitations, and reproducible acquisition. Without that foundation, a plausible join can silently multiply revenue.

Read the plain-English problem statement in [docs/business_problem.md](docs/business_problem.md).

## Dataset

- **Source:** [Dunnhumby — The Complete Journey](https://www.kaggle.com/datasets/frtgnn/dunnhumby-the-complete-journey)
- **Kaggle identifier:** `frtgnn/dunnhumby-the-complete-journey`
- **Version inspected:** 1
- **Source last updated:** 2019-11-07
- **Kaggle license label:** Database: Open Database, Contents: Database Contents
- **Time representation:** relative `DAY` and `WEEK_NO`; no verified calendar-date mapping

The actual downloaded files were profiled end to end. Raw data is not committed.

| Table | Rows | Columns | Raw size | Primary purpose |
|---|---:|---:|---:|---|
| `campaign_desc` | 30 | 4 | 540 B | Campaign timing and type |
| `campaign_table` | 7,208 | 3 | 93.63 KiB | Household-campaign bridge |
| `causal_data` | 36,786,524 | 5 | 663.62 MiB | Product-store-week promotion state |
| `coupon` | 124,548 | 3 | 2.69 MiB | Coupon-product-campaign mapping |
| `coupon_redempt` | 2,318 | 4 | 52.84 KiB | Recorded coupon redemptions |
| `hh_demographic` | 801 | 8 | 43.31 KiB | Demographics for a household subset |
| `product` | 92,353 | 7 | 6.13 MiB | Product and category master |
| `transaction_data` | 2,595,732 | 12 | 135.18 MiB | Product lines inside baskets |
| **Total** | **39,609,514** | **46 schema columns** | **807.81 MiB** | Eight connected retail tables |

The transaction file covers 2,500 households, 276,484 baskets, 92,339 purchased products, 582 stores, relative days 1–711, and relative weeks 1–102.

## Verified Phase 1 findings

These are executed data-structure findings, not promotion-effectiveness conclusions:

- All eight expected files were downloaded and verified with SHA-256 checksums.
- No empty cells were detected by pandas' default CSV missing-value parser. Phase 2 must still inspect whitespace, sentinel codes, and semantic missingness.
- `coupon.csv` contains **5,164 repeated full rows**; its proposed coupon-product-campaign key is not unique in raw data.
- `causal_data.csv` has **15,245 repeated** product-store-week candidate keys, even though full rows are not exact duplicates. Flag conflicts must be investigated before joining it as a dimension.
- All child keys were found in their corresponding parent domains in the **nine checks** performed. Coverage is directional. Demographics cover 32.04% of transacting households.
- Joining campaign assignments to transactions using only `household_key` would expand 2,291,916 matching transaction lines to 14,025,241 rows: a **6.119×** multiplication. This demonstrates why timing, eligibility, and intended output grain matter.
- Demographics cover 801 of 2,500 transacting households, so demographic analysis must treat coverage as optional rather than complete.

See [the measured inventory](docs/dataset_inventory.md), [data dictionary](docs/data_dictionary.md), and [relationship checks](reports/relationship_checks.csv).

## Phase 1 architecture

```mermaid
flowchart LR
    A[Kaggle dataset] --> B[Reproducible downloader]
    B --> C[data/raw<br/>unchanged and Git ignored]
    C --> D[Chunked Python profiler]
    D --> E[Dataset inventory]
    D --> F[Data dictionary]
    D --> G[Relationship checks]
    E --> H[Executed notebook]
    F --> H
    G --> H
    H --> I[ERD, limitations, learning notes]
    I --> J[Tests and Phase 1 validation]
```

The 36.8-million-row promotion-state file is scanned in chunks. Duplicate checks use deterministic 64-bit fingerprints stored and sorted on disk. This limits memory use and carries a small collision risk.

## Initial entity relationship diagram

```mermaid
erDiagram
    HOUSEHOLD ||--o{ TRANSACTION_DATA : household_key
    HOUSEHOLD ||--o| HH_DEMOGRAPHIC : optional_demographics
    HOUSEHOLD ||--o{ CAMPAIGN_TABLE : household_key
    HOUSEHOLD ||..o{ COUPON_REDEMPT : coverage_pending
    PRODUCT ||--o{ TRANSACTION_DATA : PRODUCT_ID
    PRODUCT ||--o{ COUPON : PRODUCT_ID
    PRODUCT ||--o{ CAUSAL_DATA : PRODUCT_ID
    CAMPAIGN_DESC ||--o{ CAMPAIGN_TABLE : CAMPAIGN
    CAMPAIGN_DESC ||--o{ COUPON : CAMPAIGN
    CAMPAIGN_DESC ||..o{ COUPON_REDEMPT : campaign_coverage_pending
    COUPON }o--o{ COUPON_REDEMPT : COUPON_UPC_and_CAMPAIGN
    TRANSACTION_DATA }o..o{ CAUSAL_DATA : PRODUCT_STORE_WEEK
```

Raw `coupon` and `causal_data` candidate keys are not unique. The diagram is logical; Phase 2 will determine duplicate semantics, and Phase 3 will create enforceable MySQL keys. See [docs/database_schema.md](docs/database_schema.md) for cardinalities and safe join rules.

## Technology choices in Phase 1

| Technology | Why it is used now |
|---|---|
| Python | Reproducible scripts, validation, and notebook execution |
| pandas | Transparent profiling, chunked reads, schema inspection, and relationship checks |
| NumPy | Memory-efficient row fingerprint operations |
| PyArrow | Pinned now for the typed Parquet pipeline beginning in Phase 2 |
| Jupyter | Executable teaching narrative with actual outputs |
| KaggleHub/public Kaggle API | Reproducible acquisition without embedding credentials |
| Markdown and CSV | Git-friendly human and machine-readable reports |
| pytest | Fast, offline checks for loaders, CLI behavior, archive safety, and artifacts |
| Git/GitHub Actions | Version history and automated Phase 1 validation |

See the full-project links at the top for the MySQL, analytics, modeling, retrieval and application stages.

## Repository structure

```text
PromoSense/
├── README.md
├── PROJECT_PROGRESS.md
├── configs/                 # Project, model, and simulation configuration
├── data/                    # Raw/processed/features/sample zones
├── docs/                    # Business, schema, dictionary, assumptions, learning
├── notebooks/               # Fifteen executed teaching notebooks
├── reports/                 # Measured CSV/JSON reports and figures
├── scripts/                 # Download, profile, notebook generation, validation
├── src/                     # Reusable loading and profiling logic
├── tests/                   # Offline unit and artifact tests
├── sql/                     # MySQL schemas, queries, views and indexes
├── powerbi/                 # DAX, Power Query, semantic model and layouts
├── models/                  # Later-phase model artifacts, ignored by default
├── rag/                     # MiniLM and FAISS evidence retrieval
├── backend/                 # FastAPI, read-only SQL and LangGraph agent
├── frontend/                # React analytics console
├── evaluation/              # Labeled evaluation cases
├── deployment/              # Containers and deployment guide
└── .github/workflows/       # Automated tests
```

Empty future directories are planning boundaries, not implemented features.

## Quick start

### 1. Create an isolated environment

Use Python 3.9–3.12 with the pinned Phase 1 dependencies. Local execution was verified on Python 3.9.6. Allow about 3 GiB of free disk space for installed packages, dataset files, and temporary profiling files.

```bash
git clone https://github.com/shinzo-byte/PromoSense.git
cd PromoSense
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
```

### 2. Download and verify the real dataset

```bash
python scripts/download_dataset.py --output-dir data/raw
```

The downloader is idempotent. It skips eight valid existing files unless `--force` is used, rejects unsafe ZIP paths, checks non-empty files, and creates a local checksum manifest. Credentials and raw data remain ignored by Git.

To compare your copy with the dataset profiled here, run `shasum -a 256 -c reports/source_checksums.sha256` from the repository root. The report records the fingerprints of the eight source files for version 1.

### 3. Rebuild the reports

```bash
python scripts/build_dataset_inventory.py --data-dir data/raw --chunk-size 500000
```

Expect roughly 5 GiB of estimated pandas memory if `causal_data` were loaded in full; the script avoids that by streaming chunks and using disk-backed fingerprints. The source files themselves require about 808 MiB after extraction.

### 4. Open the notebook

```bash
jupyter lab
```

Open `notebooks/01_dataset_understanding.ipynb` and run all cells.

For a command-line execution check:

```bash
jupyter nbconvert --execute --to notebook --inplace \
  --ExecutePreprocessor.timeout=600 notebooks/01_dataset_understanding.ipynb
```

### 5. Run validation and tests

```bash
python scripts/validate_phase1.py
pytest
```

## Google Colab

Use the badge at the top or open:

<https://colab.research.google.com/github/shinzo-byte/PromoSense/blob/main/notebooks/01_dataset_understanding.ipynb>

In a fresh Colab runtime:

```python
!git clone https://github.com/shinzo-byte/PromoSense.git
%cd PromoSense
%pip install -r requirements.txt
!python scripts/download_dataset.py --output-dir data/raw
```

Use a Colab runtime with Python 3.12 if the default runtime is outside the supported range. Restart the session if Colab prompts you after installing packages. Colab storage is temporary. Keep credentials and outputs containing actual source records out of public notebooks.

## Documentation map

- [Project progress and actual verification log](PROJECT_PROGRESS.md)
- [Business problem](docs/business_problem.md)
- [Dataset inventory](docs/dataset_inventory.md)
- [Data dictionary](docs/data_dictionary.md)
- [Source database design and join hazards](docs/database_schema.md)
- [Architecture](docs/architecture.md)
- [Assumptions and evidence rules](docs/assumptions.md)
- [Learning notes](docs/learning_notes.md)
- [Phase 1 interview questions and answers](docs/phase_1_interview_qa.md)

## Release roadmap

| Release | Scope | Status |
|---|---|---|
| V1 — Data Analyst | ingestion, cleaning, MySQL, SQL, EDA, statistics, segmentation, promotion, stockpiling, cannibalization, Power BI | Data and SQL verified. Power BI model resources are ready for desktop validation. |
| V2 — Data Science and ML | features, ML, deep learning, SHAP, evaluation, optimization, prediction services | Training, held-out metrics, simulation and local inference verified |
| V3 — Generative AI and Full Stack | RAG, LLM, text-to-SQL, agent, FastAPI, React, Docker, deployment | Local stack and evaluation verified. Hosted full-stack deployment requires external hosting access. |

Published release status and remaining verification are recorded in [PROJECT_PROGRESS.md](PROJECT_PROGRESS.md).

## Limitations

- Identifiers are anonymized; they cannot be mapped to Coca-Cola, HUL, or another real company.
- Dataset time is relative rather than a verified calendar.
- Assignment does not prove campaign exposure.
- Observational promotion fields do not by themselves establish causation.
- Product costs, margins, media costs, and campaign expenses are absent.
- The first observed sale is not a launch date.
- Household motivations and true stockpiling intent are not directly observed.
- Raw duplicate semantics and discount signs require Phase 2 investigation.

## Licensing and attribution

Project code and original documentation are licensed under the [MIT License](LICENSE). That license does **not** replace the dataset's terms. Downloaded data remains governed by the source's Kaggle-listed database/content license and is intentionally excluded from this repository.

## Author

Built for the GitHub account [shinzo-byte](https://github.com/shinzo-byte) as a learning-focused, interview-ready analytics and AI portfolio project.
