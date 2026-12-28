#!/usr/bin/env python3
"""Profile the downloaded source data and generate Phase 1 reports."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Sequence, Set

import pandas as pd

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from src.data_loader import (
    EXPECTED_FILES,
    TableProfile,
    iter_csv_chunks,
    profile_csv,
    validate_expected_files,
)
from src.utils import atomic_write_json


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build measured dataset inventory, dictionary, and relationship checks.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--data-dir", type=Path, default=REPOSITORY_ROOT / "data" / "raw"
    )
    parser.add_argument("--reports-dir", type=Path, default=REPOSITORY_ROOT / "reports")
    parser.add_argument("--docs-dir", type=Path, default=REPOSITORY_ROOT / "docs")
    parser.add_argument("--chunk-size", type=int, default=500_000)
    parser.add_argument(
        "--tables",
        nargs="*",
        help="Optional table stems to profile (for development); default is all eight.",
    )
    return parser.parse_args()


def _markdown_table(frame: pd.DataFrame) -> str:
    printable = frame.copy()
    printable = printable.fillna("")
    return printable.to_markdown(index=False)


def _inventory_markdown(inventory: pd.DataFrame, generated_at: str) -> str:
    display_columns = [
        "table",
        "file_name",
        "file_size_human",
        "rows",
        "columns",
        "missing_values",
        "duplicate_records",
        "memory_human",
        "time_coverage",
        "grain",
    ]
    return f"""# Dataset Inventory

Generated from the downloaded CSV files at **{generated_at}**. These are measured
results, not estimates. Raw records are intentionally excluded from Git.

## Summary

{_markdown_table(inventory.loc[:, display_columns])}

## Candidate keys and duplicate checks

{_markdown_table(inventory.loc[:, ['table', 'candidate_keys', 'candidate_key_duplicates', 'duplicate_method']])}

## Business purpose and limitations

{_markdown_table(inventory.loc[:, ['table', 'business_purpose', 'limitations']])}

## Full machine-readable output

See `reports/dataset_inventory.csv` and `reports/dataset_profile.json`. Memory is
the sum of pandas deep-memory usage for streamed chunks: it estimates the memory
the full inferred table would consume, without loading that table all at once.
"""


def _dictionary_markdown(dictionary: pd.DataFrame, generated_at: str) -> str:
    sections = [
        "# Data Dictionary",
        "",
        f"Generated from the downloaded CSV headers and measured values at **{generated_at}**.",
        "Examples show formats rather than raw household, product, basket, coupon, store, or campaign IDs.",
    ]
    columns = [
        "column",
        "physical_dtype",
        "business_meaning",
        "nullable",
        "missing_count",
        "unique_count",
        "key_role",
        "units_or_encoding",
        "caveats",
    ]
    for table, table_rows in dictionary.groupby("table", sort=False):
        sections.extend(["", f"## `{table}`", "", _markdown_table(table_rows.loc[:, columns])])
    sections.extend(
        [
            "",
            "## Interpretation boundary",
            "",
            "Candidate key and foreign-key labels are schema hypotheses supported by measured checks. "
            "They become enforced database constraints only after Phase 2 cleaning and Phase 3 database design.",
            "",
        ]
    )
    return "\n".join(sections)


def _unique_values(path: Path, column: str, chunk_size: int) -> Set[Any]:
    values: Set[Any] = set()
    for chunk in pd.read_csv(path, usecols=[column], chunksize=chunk_size, low_memory=False):
        values.update(chunk[column].dropna().unique().tolist())
    return values


def _unique_tuples(path: Path, columns: Sequence[str], chunk_size: int) -> Set[Any]:
    """Collect a manageable distinct composite-key domain for relationship checks."""

    values: Set[Any] = set()
    for chunk in pd.read_csv(path, usecols=list(columns), chunksize=chunk_size, low_memory=False):
        complete = chunk.dropna(subset=list(columns))
        values.update(complete.loc[:, list(columns)].itertuples(index=False, name=None))
    return values


def _relationship_record(
    relationship: str,
    child_table: str,
    child_column: str,
    child_values: Set[Any],
    parent_table: str,
    parent_column: str,
    parent_values: Set[Any],
    note: str,
) -> Dict[str, Any]:
    orphan_values = child_values.difference(parent_values)
    return {
        "relationship": relationship,
        "child_table": child_table,
        "child_column": child_column,
        "child_distinct_values": len(child_values),
        "parent_table": parent_table,
        "parent_column": parent_column,
        "parent_distinct_values": len(parent_values),
        "orphan_distinct_values": len(orphan_values),
        "referential_coverage_pct": (
            round(100.0 * (len(child_values) - len(orphan_values)) / len(child_values), 4)
            if child_values
            else 100.0
        ),
        "note": note,
    }


def build_relationship_checks(data_dir: Path, chunk_size: int) -> pd.DataFrame:
    """Measure key-domain coverage without materializing large joined tables."""

    cache: Dict[str, Set[Any]] = {}

    def values(table: str, column: str) -> Set[Any]:
        key = f"{table}.{column}"
        if key not in cache:
            cache[key] = _unique_values(data_dir / f"{table}.csv", column, chunk_size)
        return cache[key]

    records = [
        _relationship_record(
            "transaction product -> product master",
            "transaction_data",
            "PRODUCT_ID",
            values("transaction_data", "PRODUCT_ID"),
            "product",
            "PRODUCT_ID",
            values("product", "PRODUCT_ID"),
            "Expected many transaction lines to one product.",
        ),
        _relationship_record(
            "causal product -> product master",
            "causal_data",
            "PRODUCT_ID",
            values("causal_data", "PRODUCT_ID"),
            "product",
            "PRODUCT_ID",
            values("product", "PRODUCT_ID"),
            "Promotion conditions reference products at store-week grain.",
        ),
        _relationship_record(
            "coupon product -> product master",
            "coupon",
            "PRODUCT_ID",
            values("coupon", "PRODUCT_ID"),
            "product",
            "PRODUCT_ID",
            values("product", "PRODUCT_ID"),
            "Coupon mappings may contain multiple eligible products per coupon.",
        ),
        _relationship_record(
            "campaign assignment -> campaign master",
            "campaign_table",
            "CAMPAIGN",
            values("campaign_table", "CAMPAIGN"),
            "campaign_desc",
            "CAMPAIGN",
            values("campaign_desc", "CAMPAIGN"),
            "Expected many household assignments to one campaign.",
        ),
        _relationship_record(
            "coupon mapping -> campaign master",
            "coupon",
            "CAMPAIGN",
            values("coupon", "CAMPAIGN"),
            "campaign_desc",
            "CAMPAIGN",
            values("campaign_desc", "CAMPAIGN"),
            "Expected many coupon-product mappings to one campaign.",
        ),
        _relationship_record(
            "redemption -> coupon mapping",
            "coupon_redempt",
            "COUPON_UPC",
            values("coupon_redempt", "COUPON_UPC"),
            "coupon",
            "COUPON_UPC",
            values("coupon", "COUPON_UPC"),
            "Coupon alone can be non-unique; campaign must also be used when joining rows.",
        ),
        _relationship_record(
            "redemption coupon-campaign -> coupon mapping",
            "coupon_redempt",
            "COUPON_UPC + CAMPAIGN",
            _unique_tuples(
                data_dir / "coupon_redempt.csv", ("COUPON_UPC", "CAMPAIGN"), chunk_size
            ),
            "coupon",
            "COUPON_UPC + CAMPAIGN",
            _unique_tuples(data_dir / "coupon.csv", ("COUPON_UPC", "CAMPAIGN"), chunk_size),
            "Composite coverage is safer than joining coupon redemptions on coupon alone.",
        ),
        _relationship_record(
            "demographic household -> transacting household",
            "hh_demographic",
            "household_key",
            values("hh_demographic", "household_key"),
            "transaction_data",
            "household_key",
            values("transaction_data", "household_key"),
            "Demographics are optional enrichment for a subset of transacting households.",
        ),
        _relationship_record(
            "campaign household -> transacting household",
            "campaign_table",
            "household_key",
            values("campaign_table", "household_key"),
            "transaction_data",
            "household_key",
            values("transaction_data", "household_key"),
            "Campaign assignments identify marketed households, not transaction lines.",
        ),
    ]
    return pd.DataFrame.from_records(records)


def main() -> int:
    args = parse_args()
    data_dir = args.data_dir.expanduser().resolve()
    reports_dir = args.reports_dir.expanduser().resolve()
    docs_dir = args.docs_dir.expanduser().resolve()
    reports_dir.mkdir(parents=True, exist_ok=True)
    docs_dir.mkdir(parents=True, exist_ok=True)

    _, missing = validate_expected_files(data_dir)
    if missing:
        print(
            "Missing or empty raw files: " + ", ".join(missing) +
            "\nRun: python scripts/download_dataset.py",
            file=sys.stderr,
        )
        return 1

    selected = set(args.tables or [Path(name).stem for name in EXPECTED_FILES])
    unknown = selected.difference(Path(name).stem for name in EXPECTED_FILES)
    if unknown:
        print(f"Unknown table(s): {', '.join(sorted(unknown))}", file=sys.stderr)
        return 2

    profiles: List[TableProfile] = []
    dictionary_records: List[Mapping[str, Any]] = []
    for file_name in EXPECTED_FILES:
        path = data_dir / file_name
        if path.stem not in selected:
            continue
        print(f"Profiling {file_name} ...", flush=True)
        profile, dictionary = profile_csv(
            path, chunk_size=args.chunk_size, temporary_dir=reports_dir
        )
        profiles.append(profile)
        dictionary_records.extend(dictionary)
        print(
            f"  {profile.rows:,} rows | {profile.columns} columns | "
            f"{profile.duplicate_records:,} duplicate fingerprints",
            flush=True,
        )

    inventory = pd.DataFrame.from_records([profile.to_dict() for profile in profiles])
    dictionary_frame = pd.DataFrame.from_records(dictionary_records)
    generated_at = datetime.now(timezone.utc).isoformat()

    inventory.to_csv(reports_dir / "dataset_inventory.csv", index=False)
    dictionary_frame.to_csv(reports_dir / "data_dictionary.csv", index=False)
    (docs_dir / "dataset_inventory.md").write_text(
        _inventory_markdown(inventory, generated_at), encoding="utf-8"
    )
    (docs_dir / "data_dictionary.md").write_text(
        _dictionary_markdown(dictionary_frame, generated_at), encoding="utf-8"
    )

    profile_payload = {
        "generated_at_utc": generated_at,
        "profiling_method": "pandas chunked CSV scan with disk-sorted uint64 fingerprints",
        "tables": inventory.to_dict(orient="records"),
        "columns": dictionary_frame.to_dict(orient="records"),
    }
    atomic_write_json(reports_dir / "dataset_profile.json", profile_payload)

    if selected == {Path(name).stem for name in EXPECTED_FILES}:
        print("Measuring referential coverage ...", flush=True)
        relationships = build_relationship_checks(data_dir, args.chunk_size)
        relationships.to_csv(reports_dir / "relationship_checks.csv", index=False)
        print(f"  wrote {len(relationships)} relationship checks")
    else:
        print("Skipping cross-table relationship checks for a partial table selection.")

    print(f"Inventory: {reports_dir / 'dataset_inventory.csv'}")
    print(f"Dictionary: {reports_dir / 'data_dictionary.csv'}")
    print(f"Documentation: {docs_dir / 'dataset_inventory.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
