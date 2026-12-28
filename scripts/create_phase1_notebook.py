#!/usr/bin/env python3
"""Generate the teaching-focused Phase 1 notebook.

The notebook is generated from readable Python cell definitions so its structure is
easy to review. Execute it after building the measured inventory reports.
"""

from __future__ import annotations

from pathlib import Path

import nbformat as nbf


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "notebooks" / "01_dataset_understanding.ipynb"


def md(text: str):
    return nbf.v4.new_markdown_cell(text.strip())


def py(text: str):
    return nbf.v4.new_code_cell(text.strip())


def build_notebook():
    notebook = nbf.v4.new_notebook()
    notebook.metadata = {
        "kernelspec": {
            "display_name": "Python 3 (ipykernel)",
            "language": "python",
            "name": "python3",
        },
        "language_info": {"name": "python", "version": "3.9"},
        "promosense": {
            "phase": 1,
            "dataset": "frtgnn/dunnhumby-the-complete-journey",
        },
    }
    notebook.cells = [
        md(
            """
# PromoSense — Phase 1: Project and Dataset Understanding

**Project:** AI-Powered FMCG Promotion Effectiveness, Customer Stockpiling and Product Cannibalization Intelligence

This notebook inspects the real **Dunnhumby — The Complete Journey** files. It explains what each table represents, checks measured metadata, examines relationships, and shows why some joins can inflate results.

It does **not** clean data, estimate causal lift, train a model, or claim that an anonymized identifier belongs to a real company. Those tasks belong to later approved phases.
"""
        ),
        md(
            """
## 1. Business problem in simple English

Retailers use discounts, coupons, displays, and campaigns to increase sales. A sales spike during a promotion can mean genuinely new demand, but it can also mean that customers bought early, switched products, or responded to seasonality.

PromoSense separates three questions:

1. **Promotion effectiveness:** Did the campaign create additional demand, or did sales merely happen at a different time?
2. **Customer stockpiling:** Did households buy an unusually large quantity and then delay the next purchase?
3. **Product cannibalization:** Did one product grow partly because customers moved away from another product?

Before answering any of them, we must understand table grain, keys, time coverage, data quality, and join behavior. A technically valid but grain-invalid join can multiply revenue without raising an error.
"""
        ),
        md(
            """
## 2. Learning objectives

By the end of this notebook, you should be able to:

- explain household, basket, transaction line, product, campaign, coupon, and redemption;
- state the grain of every source table;
- distinguish candidate keys, primary keys, and foreign keys;
- explain one-to-one, one-to-many, and many-to-many relationships;
- identify joins that can duplicate records;
- distinguish measured facts from assumptions and unsupported claims.
"""
        ),
        md(
            """
## 3. Reproducible setup

- **Input** — The repository and installed packages.
- **Processing** — Locate the project root, import shared code, and read the installed versions.
- **Output** — The software versions used for this run.

Relative paths let the notebook run locally or in Google Colab after cloning the repository.
"""
        ),
        py(
            """
from pathlib import Path
import importlib.metadata as metadata
import json
import os
import platform
import sys

import pandas as pd
from IPython.display import Markdown, display


def find_project_root() -> Path:
    candidates = [Path.cwd(), *Path.cwd().parents, Path('/content/PromoSense')]
    for candidate in candidates:
        if (candidate / 'configs' / 'config.yaml').is_file() and (candidate / 'src').is_dir():
            return candidate.resolve()
    raise FileNotFoundError(
        'PromoSense repository root was not found. Start Jupyter from the repository '
        'or clone https://github.com/shinzo-byte/PromoSense in Colab.'
    )


ROOT = find_project_root()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.data_loader import (  # noqa: E402
    EXPECTED_FILES,
    TABLE_PURPOSES,
    validate_expected_files,
)

DATA_DIR = ROOT / 'data' / 'raw'
REPORTS_DIR = ROOT / 'reports'

environment = pd.DataFrame(
    [
        ('Python', platform.python_version()),
        ('pandas', pd.__version__),
        ('NumPy', metadata.version('numpy')),
        ('PyArrow', metadata.version('pyarrow')),
        ('Platform', platform.platform()),
    ],
    columns=['Component', 'Observed value'],
)
display(environment)
"""
        ),
        md(
            """
## 4. Dataset acquisition and raw-data policy

The source is the public Kaggle dataset `frtgnn/dunnhumby-the-complete-journey`. The project stores eight source CSVs in `data/raw/`, preserves them unchanged, and excludes them from Git.

```bash
python scripts/download_dataset.py --output-dir data/raw
```

The script supports KaggleHub and a credential-free public Kaggle API fallback. It validates the expected files and writes a local checksum manifest. Raw files and that manifest stay local.
"""
        ),
        py(
            """
present_files, missing_files = validate_expected_files(DATA_DIR)
if missing_files:
    raise FileNotFoundError(
        'Missing source files: ' + ', '.join(missing_files) +
        '. Run: python scripts/download_dataset.py --output-dir data/raw'
    )

manifest_path = DATA_DIR / 'dataset_manifest.json'
manifest = json.loads(manifest_path.read_text()) if manifest_path.is_file() else {}
file_check = pd.DataFrame(
    {
        'file_name': [path.name for path in present_files],
        'bytes': [path.stat().st_size for path in present_files],
        'MiB': [round(path.stat().st_size / 1024**2, 3) for path in present_files],
        'non_empty': [path.stat().st_size > 0 for path in present_files],
    }
)
print(f'Verified {len(present_files)} of {len(EXPECTED_FILES)} expected source files.')
print('Dataset handle:', manifest.get('dataset_handle', 'manifest not available'))
display(file_check)
"""
        ),
        md(
            """
## 5. Whole-dataset inventory

- **Input** — All eight raw CSVs.
- **Processing** — `build_dataset_inventory.py` streams large files in chunks and writes compact reports. Duplicate checks use 64-bit fingerprints sorted on disk.
- **Output** — File sizes, row and column counts, types, missing values, duplicate checks, memory estimates, time ranges, grain, purpose, and limitations.

```bash
python scripts/build_dataset_inventory.py --data-dir data/raw
```
"""
        ),
        py(
            """
required_reports = {
    'inventory': REPORTS_DIR / 'dataset_inventory.csv',
    'dictionary': REPORTS_DIR / 'data_dictionary.csv',
    'relationships': REPORTS_DIR / 'relationship_checks.csv',
}
missing_reports = [name for name, path in required_reports.items() if not path.is_file()]
if missing_reports:
    raise FileNotFoundError(
        'Missing measured report(s): ' + ', '.join(missing_reports) +
        '. Run: python scripts/build_dataset_inventory.py --data-dir data/raw'
    )

inventory = pd.read_csv(required_reports['inventory'])
dictionary = pd.read_csv(required_reports['dictionary'])
relationships = pd.read_csv(required_reports['relationships'])

inventory_view = inventory[
    [
        'table', 'file_size_human', 'rows', 'columns', 'missing_values',
        'duplicate_records', 'memory_human', 'time_coverage', 'grain'
    ]
].copy()
inventory_display = inventory_view.copy()
for column in ['rows', 'missing_values', 'duplicate_records']:
    inventory_display[column] = inventory_display[column].map(lambda value: f'{int(value):,}')
display(inventory_display)
print(f"Measured total rows across source tables: {inventory['rows'].sum():,}")
print(f"Measured source columns across table schemas: {inventory['columns'].sum():,}")
"""
        ),
        md(
            """
### How to interpret the inventory

- **Rows** exclude the CSV header.
- **Missing values** count empty values across all cells; they are not automatically errors.
- **Duplicate records** count repeated full-row fingerprints beyond the first occurrence.
- **Candidate-key duplicates** test proposed business identifiers.
- **Memory** estimates the full pandas in-memory cost from chunk measurements.
- **Time coverage** uses relative day/week indexes, not verified calendar dates.
"""
        ),
        py(
            """
display(inventory[['table', 'candidate_keys', 'candidate_key_duplicates', 'duplicate_method']])
"""
        ),
        md(
            """
## 6. Safe sample records and table-by-table meaning

The next cell reads three local records per table. The saved public output shows column names, value types, and repeated identifiers through labels such as `<id 1>`, with a separate set of labels for each column. To inspect the non-identifier values on your own computer, set `os.environ['PROMOSENSE_SHOW_SOURCE_SAMPLES'] = '1'` in a separate cell and rerun the sample cell. Keep those outputs local.
"""
        ),
        py(
            """
IDENTIFIER_COLUMNS = {
    'household_key', 'BASKET_ID', 'PRODUCT_ID', 'STORE_ID',
    'MANUFACTURER', 'CAMPAIGN', 'COUPON_UPC'
}


def safe_sample(path: Path, rows: int = 3) -> pd.DataFrame:
    source = pd.read_csv(path, nrows=rows, low_memory=False)
    preview = source.copy()
    show_values = os.environ.get('PROMOSENSE_SHOW_SOURCE_SAMPLES') == '1'
    for column in source.columns:
        if column in IDENTIFIER_COLUMNS:
            codes, _ = pd.factorize(source[column])
            preview[column] = [
                '<missing>' if code < 0 else f'<id {code + 1}>' for code in codes
            ]
        elif not show_values:
            dtype = source[column].dtype
            if pd.api.types.is_integer_dtype(dtype):
                label = '<integer>'
            elif pd.api.types.is_numeric_dtype(dtype):
                label = '<decimal>'
            else:
                label = '<text>'
            preview[column] = source[column].isna().map({True: '<missing>', False: label})
    return preview


for file_name in EXPECTED_FILES:
    table = Path(file_name).stem
    profile = inventory.loc[inventory['table'] == table].iloc[0]
    display(Markdown(f'### `{table}`'))
    print('Business purpose:', TABLE_PURPOSES[table])
    print('Grain:', profile['grain'])
    print(f"Measured shape: {int(profile['rows']):,} rows × {int(profile['columns'])} columns")
    display(safe_sample(DATA_DIR / file_name))
"""
        ),
        md(
            """
## 7. Retail entity glossary

| Entity | Meaning in PromoSense | Source field/table |
|---|---|---|
| Household | An anonymized shopping household followed over time | `household_key` |
| Transaction line | One product entry within a shopping basket | one row of `transaction_data` |
| Basket | A checkout event containing product lines | `BASKET_ID` |
| Product | An anonymized sellable item | `PRODUCT_ID` and product master |
| Manufacturer | An anonymized maker/group code, not a named company | `MANUFACTURER` |
| Store | An anonymized purchase location | `STORE_ID` |
| Campaign | Marketing activity with relative start/end days | campaign tables |
| Promotion | Display, mailer, retail discount, or coupon condition | causal and transaction fields |
| Coupon | Offer code associated with products and campaigns | coupon mapping |
| Coupon redemption | Recorded household use of a coupon | redemption table |
| Product category | Merchandise grouping | department, commodity, sub-commodity |

The package includes store identifiers but no separate store master with location attributes.
"""
        ),
        md(
            """
## 8. Data dictionary

- **Input** — Table headers and measured values.
- **Processing** — Infer physical types, count missing and distinct values, and document the business meaning of each column.
- **Output** — One dictionary row per source column.

Identifier examples are formats rather than raw values. Physical types may change after explicit Phase 2 conversions.
"""
        ),
        py(
            """
for table_name, rows in dictionary.groupby('table', sort=False):
    display(Markdown(f'### `{table_name}` columns'))
    display(
        rows[
            [
                'column', 'physical_dtype', 'business_meaning', 'nullable',
                'missing_count', 'unique_count', 'key_role', 'units_or_encoding', 'caveats'
            ]
        ].reset_index(drop=True)
    )
"""
        ),
        md(
            """
## 9. Initial entity relationship diagram

Cardinality combines source grain with measured key checks. A circle means optional coverage; a crow's foot means many.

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

`HOUSEHOLD` is a logical entity based on distinct transacting household keys. It has no separate source CSV. Dotted links need further validation or a grain-resolution rule. The product + store + week key in `causal_data` repeats, so the promotion-side grain needs to be resolved before a many-to-one join.
"""
        ),
        md(
            """
## 10. One-to-one, one-to-many, and many-to-many

- **Optional one-to-one:** a household has at most one demographics row, but demographics do not cover all transacting households.
- **One-to-many:** one unique product master row can enrich many transaction lines.
- **Many-to-many:** households and campaigns are connected through `campaign_table`; a household can have several campaigns and a campaign has many households.

The next cell measures these examples directly.
"""
        ),
        py(
            """
campaign_table = pd.read_csv(DATA_DIR / 'campaign_table.csv')
product = pd.read_csv(DATA_DIR / 'product.csv', usecols=['PRODUCT_ID'])
hh_demographic = pd.read_csv(DATA_DIR / 'hh_demographic.csv', usecols=['household_key'])

cardinality_evidence = pd.DataFrame(
    [
        (
            'demographic rows per household',
            int(hh_demographic.groupby('household_key').size().max()),
            'at most one demographics row per covered household',
        ),
        (
            'campaigns per assigned household',
            int(campaign_table.groupby('household_key')['CAMPAIGN'].nunique().max()),
            'one household can be assigned to many campaigns',
        ),
        (
            'households per campaign',
            int(campaign_table.groupby('CAMPAIGN')['household_key'].nunique().max()),
            'one campaign can contain many households',
        ),
        (
            'product-master rows per product',
            int(product.groupby('PRODUCT_ID').size().max()),
            'product can be the one-side of a one-to-many join',
        ),
    ],
    columns=['Relationship evidence', 'Maximum matches', 'Meaning'],
)
display(cardinality_evidence)
"""
        ),
        md(
            """
## 11. Referential-integrity coverage

These checks compare distinct child keys with proposed parent domains without building huge joins. A 100% distinct-key coverage rate means every observed child key exists in the proposed parent set; it does not prove every row-level join rule is correct.
"""
        ),
        py(
            """
relationship_display = relationships.copy()
for column in ['child_distinct_values', 'parent_distinct_values', 'orphan_distinct_values']:
    relationship_display[column] = relationship_display[column].map(lambda value: f'{int(value):,}')
relationship_display['referential_coverage_pct'] = relationship_display[
    'referential_coverage_pct'
].map(lambda value: f'{value:.4f}%')
display(relationship_display)
"""
        ),
        md(
            """
## 12. Demonstrating a duplicate-producing join

Joining every household transaction to every campaign assignment on `household_key` alone copies each matching line once per campaign. It also ignores campaign timing and product eligibility. The next cell measures the row inflation without constructing the expanded table.

1. `value_counts()` counts transaction lines per household in each chunk.
2. `add(..., fill_value=0)` aligns the counts by household and carries them forward.
3. `groupby(...).size()` counts campaign assignments per household.
4. `intersection(...)` keeps the households that appear on both sides of the proposed inner join.
5. Multiply the two counts per household and sum them. For example, 10 lines and 3 campaign assignments would create 30 joined rows.
"""
        ),
        py(
            """
transaction_lines_by_household = pd.Series(dtype='int64')
for chunk in pd.read_csv(
    DATA_DIR / 'transaction_data.csv',
    usecols=['household_key'],
    chunksize=500_000,
):
    counts = chunk['household_key'].value_counts()
    transaction_lines_by_household = transaction_lines_by_household.add(counts, fill_value=0)

campaigns_by_household = campaign_table.groupby('household_key').size()
common_households = transaction_lines_by_household.index.intersection(campaigns_by_household.index)
matched_transaction_lines = int(transaction_lines_by_household.loc[common_households].sum())
naive_join_rows = int(
    (transaction_lines_by_household.loc[common_households] * campaigns_by_household.loc[common_households]).sum()
)

join_hazard = pd.DataFrame(
    [
        ('Transaction lines for campaign-assigned households', f'{matched_transaction_lines:,}'),
        ('Rows after naive household-only campaign join', f'{naive_join_rows:,}'),
        ('Extra duplicated rows', f'{naive_join_rows - matched_transaction_lines:,}'),
        ('Row multiplication factor', f'{naive_join_rows / matched_transaction_lines:.3f}×'),
    ],
    columns=['Measure', 'Observed value'],
)
display(join_hazard)
"""
        ),
        md(
            """
### Other joins that can multiply records

| Incomplete join | Why rows multiply | Safer rule |
|---|---|---|
| transaction → campaign assignment on household only | households have several campaigns | add documented time/eligibility logic and preserve output grain |
| transaction → causal data on product only | products occur across stores and weeks | resolve raw duplicates, then use product + store + week |
| redemption → coupon mapping on coupon only | coupons cover products or campaigns | use coupon + campaign and expand to products only when intended |
| basket aggregate → transaction lines | baskets contain many lines | do not re-sum a basket total repeated on each line |

Later joins should reconcile input/output rows, match rate, orphan rate, basket count, and additive measures such as `SALES_VALUE`.
"""
        ),
        md(
            """
## 13. Which questions can the dataset answer?

| Question | Status | Reason |
|---|---|---|
| What products/categories were purchased by relative day/week? | Supported | transaction lines join to product master |
| Which households were recorded against campaigns? | Supported | assignment bridge exists |
| Which coupons were redeemed? | Supported | redemption events exist |
| Were display or mailer conditions recorded for a product-store-week? | Supported | promotion-state table exists |
| Did sales change before, during, and after campaigns? | Supported descriptively | association is not causation |
| Did a promotion cause incremental sales? | Assumption-dependent | needs a credible counterfactual and exposure/control definition |
| Was a promotion profitable? | Unsupported historically | cost, margin, and spend are absent; simulations must label assumptions |
| Did a product launch cannibalize another? | Unsupported as a launch claim | verified launch dates are absent |
| Why did a household choose a product? | Unsupported as fact | behavior is observed, motivation is not |
"""
        ),
        md(
            """
## 14. Limitations and interpretation rules

- Identifiers are anonymized and must not be mapped to named companies or people.
- `DAY` and `WEEK_NO` are relative indexes, not calendar dates.
- Campaign assignment is not guaranteed message exposure.
- Promotion correlations do not prove causal lift.
- First observed sale is not a verified launch date.
- Cost, margin, and campaign expense require visible simulation assumptions.
- A 64-bit duplicate fingerprint has a very small but non-zero collision risk.
- `SALES_VALUE` and discount signs must be validated in Phase 2; never subtract discounts twice.
"""
        ),
        md(
            """
## 15. Phase 1 conclusion

We now have a reproducible, measured view of the source:

- eight verified source tables and a local checksum manifest;
- a whole-file inventory and data dictionary;
- candidate-key and duplicate checks;
- relationship-domain coverage checks;
- a logical ER diagram;
- measured evidence of a duplicate-producing join;
- documented answerability, assumptions, and limitations.

**Business meaning:** this foundation prevents attractive but incorrect later results. Promotion lift, stockpiling, and cannibalization metrics are trustworthy only when tables are joined at the correct grain and unsupported information is not invented.

Phase 2 starts only after explicit approval with **“next phase.”**
"""
        ),
        md(
            """
## 16. Commands to reproduce

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python scripts/download_dataset.py --output-dir data/raw
python scripts/build_dataset_inventory.py --data-dir data/raw
python scripts/create_phase1_notebook.py
jupyter nbconvert --execute --to notebook --inplace notebooks/01_dataset_understanding.ipynb
python scripts/validate_phase1.py
pytest
```

### Google Colab

Open the README badge, clone the repository into the temporary Colab session, install `requirements-dev.txt`, download the dataset, and run cells in order. Never paste Kaggle or API secrets into a public notebook.
"""
        ),
    ]
    return notebook


def main() -> None:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    nbf.write(build_notebook(), OUTPUT)
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    main()
