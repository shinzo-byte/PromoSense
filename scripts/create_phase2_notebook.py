#!/usr/bin/env python3
"""Build the Phase 2 teaching notebook from compact cell definitions."""

from pathlib import Path
from textwrap import dedent

import nbformat as nbf


ROOT = Path(__file__).resolve().parents[1]


def markdown(content: str):
    return nbf.v4.new_markdown_cell(dedent(content).strip())


def code(content: str):
    return nbf.v4.new_code_cell(dedent(content).strip())


def build_notebook():
    return nbf.v4.new_notebook(
        metadata={
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "promosense": {"phase": 2},
        },
        cells=[
            markdown("""
                # PromoSense Phase 2 · Data Cleaning

                PromoSense needs to compare shopping behavior before, during, and after promotions. Cleaning protects those comparisons from data errors such as counting the same coupon mapping twice or treating a checkout time like an elapsed number of minutes.

                We preserve all raw files and build a separate Parquet and CSV snapshot. The notebook uses the published aggregate audit. Run the pipeline locally to create the underlying processed tables.
            """),
            markdown("""
                ## Run the pipeline locally or in Colab

                Clone the repository, use Python 3.9–3.12, and run the commands from the repository root:

                ```bash
                python -m pip install -r requirements.txt
                python scripts/download_dataset.py
                python scripts/clean_dataset.py
                ```

                In Colab, use `!` on shell commands and `%cd PromoSense` after cloning. The cleaned data exports stay local to the runtime. The `--parquet-only` option saves disk space when CSV is unnecessary.
            """),
            code("""
                from pathlib import Path
                import json
                import pandas as pd
                from IPython.display import display

                roots = [Path.cwd(), *Path.cwd().parents, Path("/content/PromoSense")]
                ROOT = next(
                    (p for p in roots if (p / "reports" / "phase2_quality.json").exists()),
                    None,
                )
                if ROOT is None:
                    raise FileNotFoundError("Clone PromoSense or run scripts/clean_dataset.py first.")
                audit = json.loads((ROOT / "reports" / "phase2_quality.json").read_text())
                summary = pd.read_csv(ROOT / "reports" / "phase2_quality_summary.csv")
                tables = {item["table"]: item for item in audit["tables"]}
                assert audit["raw_files_unchanged"]
                print(f"Raw files checked before and after cleaning: {len(audit['source_checksums'])}")
            """),
            markdown("""
                ## Before and after

                **Input** — Unchanged CSVs and the Phase 1 checksums.

                **Processing** — Read large tables in chunks. Apply table-specific rules, write outputs to a temporary directory, verify counts, and move the complete snapshot into place.

                **Output** — The table below shows source rows, output rows, rows removed, and parsed null cells. More nulls after cleaning can be expected when whitespace or documented unknown values become explicit missing values.
            """),
            code("""
                key_columns = [
                    "table", "raw_rows", "cleaned_rows", "rows_removed",
                    "raw_null_cells", "cleaned_null_cells",
                ]
                display(summary[key_columns])
                assert summary["raw_rows"].sum() - summary["cleaned_rows"].sum() == summary["rows_removed"].sum()
            """),
            markdown("""
                ## Text, key, and duplicate decisions

                Standardized column names make join keys easier to recognize. Text used for product attributes can include whitespace and placeholder descriptions. Explicit nulls help later queries measure coverage correctly.

                An exact repeated coupon mapping adds no new eligibility information, so one copy remains. A coupon that covers two different products still needs both mappings. In the promotion-state data, repeated product–store–week keys can hold differing display or mailer codes. Those rows remain available for investigation.

                Lightweight checks confirm candidate keys for the small cleaned tables. A missing primary or foreign key should be investigated before a database constraint is enforced.
            """),
            code("""
                for table in ("product", "hh_demographic", "coupon", "causal_data"):
                    row = tables[table]
                    print(f"{table}: {row['rows_removed']:,} rows removed")
                    display(pd.Series(row["quality"], name="count").to_frame())
            """),
            markdown("""
                ## Relative dates and checkout times

                Dataset day and week are kept as supplied. A conversion from 14:35 encoded as `1435` gives `14 × 60 + 35 = 875` minutes after midnight. An impossible value such as `1465` is flagged and has a missing parsed value. The original representation stays available for correction or review.

                The source's relative dates support time windows. A calendar date or holiday analysis needs an authoritative date mapping.
            """),
            markdown("""
                ## Quantities, returns, and recorded discounts

                A negative or zero sales value can be part of a genuine adjustment, free item, or another special transaction. The source lacks reliable labels for all such cases. Removing those records would change quantities and recorded sales, so we keep them and report the sign patterns.

                We carry the four source monetary columns into the clean snapshot without changing their values. A discount flag captures recorded discount evidence. It does not give us campaign attribution or customer exposure. Subtracting discounts again would create a different metric from recorded sales.
            """),
            code("""
                transaction = tables["transaction_data"]
                display(pd.Series(transaction["quality"], name="lines").to_frame())
                display(pd.Series(transaction["reconciled_totals"], name="unchanged total").to_frame())
            """),
            markdown("""
                ## Outlier review

                Review thresholds use the 99.9th percentile of the absolute quantity and sales values. A percentile tells us where a value sits in the observed distribution. Here it flags unusually large amounts on either side of zero. These flags leave records unchanged and describe this historical extract. A forecasting feature needs a cutoff fitted using training history only.
            """),
            code("""
                print(f"Outlier percentile: {audit['outlier_percentile']}%")
                display(pd.Series(audit["outlier_limits"], name="absolute threshold").to_frame())
            """),
            markdown("""
                ## Referential integrity and storage

                A child row with a product key should usually match to the product master. Count missing matches before taking the decision to filter or enforce a database rule. The household demographics table covers a subset, so missing demographics are reported separately.

                The memory estimates are summed DataFrame column bytes from observed chunks. Derived columns can make a clean table wider. Parquet size is the actual compressed file size and answers a separate storage question.
            """),
            code("""
                checks = [
                    {"table": item["table"], "check": name, "rows": count}
                    for item in audit["tables"]
                    for name, count in item["relationships"].items()
                ]
                display(pd.DataFrame(checks))
                size = summary[["table", "raw_memory_bytes", "cleaned_memory_bytes", "parquet_bytes"]].copy()
                for column in size.columns[1:]:
                    size[column] = (size[column] / 1024**2).round(2)
                display(size.set_index("table").rename(columns=lambda col: col.replace("_bytes", "_MiB")))
            """),
            markdown("""
                ## What the database can use next

                Each transaction now has a stable source-row identifier. Coupon mappings have a checked composite key. Promotion-state flags remain at the source-record grain. These distinctions guide staging tables and prevent sales inflation when a later query brings product, campaign, and promotion information together.

                See `reports/phase2_quality.json` for the output types, per-column missing counts, and reconciliation totals. See `docs/phase_2_data_cleaning.md` for decisions and interview practice.
            """),
        ],
    )


if __name__ == "__main__":
    nbf.write(build_notebook(), ROOT / "notebooks" / "02_data_cleaning.ipynb")
