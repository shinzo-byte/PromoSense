# Phase 1 architecture

## Outcome

Phase 1 creates a reproducible path from the official dataset source to verified documentation. It does not clean the raw records, load MySQL, train models, or build dashboards.

```mermaid
flowchart LR
    A[Kaggle dataset] --> B[download_dataset.py]
    B --> C[data/raw<br/>Git ignored and unchanged]
    C --> D[data_loader.py<br/>safe and chunked reads]
    D --> E[build_dataset_inventory.py]
    E --> F[Inventory CSV and Markdown]
    E --> G[Data dictionary CSV and Markdown]
    D --> H[01_dataset_understanding.ipynb]
    F --> H
    G --> H
    H --> I[ERD, limitations, and answerability]
    I --> J[Phase 1 validation and tests]
```

## Components and responsibilities

| Component | Responsibility | Why it exists |
|---|---|---|
| `scripts/download_dataset.py` | Download and locate the dataset reproducibly | A portfolio reviewer can obtain the same source without receiving private credentials or committed raw files |
| `data/raw/` | Preserve extracted source files as received | Cleaning must never destroy the original evidence |
| `src/data_loader.py` | Discover and read source tables safely | Shared loading logic prevents notebooks and scripts from implementing different rules |
| `scripts/build_dataset_inventory.py` | Measure file, schema, quality, key, and relationship metadata | Large profiling work can be rerun and reviewed outside the notebook |
| `reports/` | Store small, Git-friendly generated metadata | Results remain diffable and available to documentation |
| `notebooks/01_dataset_understanding.ipynb` | Teach and display the executed Phase 1 analysis | Markdown explains what each input, calculation, and output means |
| `docs/` | Explain the business problem, dictionary, schema, evidence rules, and lessons | Technical outputs gain business context and interview value |
| `tests/` and `scripts/validate_phase1.py` | Detect missing artifacts and broken reusable logic | A green notebook alone is not enough to prove the project is reproducible |

## Data zones

```text
data/raw/        exact downloaded source; never edited; not committed
data/processed/  cleaned outputs beginning in Phase 2
data/features/   model-ready features beginning in later releases
data/sample/     only license-safe, intentionally created examples
```

Keeping these zones separate prevents accidental overwrites and makes data lineage clear.

## Processing a large table

The promotion-state/causal file is much larger than the other source files. Loading every column and row at once can waste memory. The profiling path therefore uses chunks:

1. read a fixed number of rows;
2. update row, missing-value, uniqueness, and value-range summaries;
3. release the chunk;
4. continue until the file ends;
5. combine the partial summaries.

This trades some extra processing logic for safer memory use. A small table can be read in one operation when that is clearer and efficient.

## Reproducibility controls

- dependencies are pinned to compatible versions;
- repository-relative paths are used instead of one person's absolute path;
- the download command is idempotent;
- raw files are checked for existence and non-zero size;
- generated reports record the file they describe;
- notebook cells fail clearly when required data is absent;
- automated tests do not require network access;
- Git records code and documentation, not secrets or raw licensed data.

## Privacy and security boundary

The dataset uses household identifiers for analysis, but PromoSense treats them as private analytical keys. User-facing outputs should aggregate or mask household-level information unless a detailed record is required for an authorized technical check. `.env`, Kaggle tokens, GitHub tokens, MySQL passwords, and LLM API keys must never be committed.

## Later-phase boundary

The eventual system will add MySQL, Power BI, feature pipelines, trained models, RAG, an agent, FastAPI, React, and deployment. Phase 1 only defines the reliable data foundation those layers will use. Empty future directories do not mean their components are implemented.
