"""Run the Phase 2 transformations without modifying the source files."""

from __future__ import annotations

from collections import Counter
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Mapping

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from src.clean_reference import clean_reference_chunk
from src.clean_transactions import clean_transaction_chunk, estimate_outlier_limits
from src.data_loader import EXPECTED_FILES, validate_expected_files
from src.utils import atomic_write_json, sha256_file


MONETARY = ("sales_value", "retail_disc", "coupon_disc", "coupon_match_disc")
SINGLE_KEYS = {
    "campaign_desc": ("campaign",),
    "campaign_table": ("household_key", "campaign"),
    "coupon": ("coupon_upc", "product_id", "campaign"),
    "coupon_redempt": ("household_key", "day", "coupon_upc", "campaign"),
    "hh_demographic": ("household_key",),
    "product": ("product_id",),
}
FULL_READ = set(SINGLE_KEYS)


def source_checksums(raw_dir: Path) -> dict[str, str]:
    present, missing = validate_expected_files(raw_dir)
    if missing:
        raise FileNotFoundError(f"Missing or empty source files: {', '.join(missing)}")
    return {path.name: sha256_file(path) for path in present}


def _domains(raw_dir: Path, chunk_size: int) -> dict:
    def source(table: str, columns: list[str]) -> pd.DataFrame:
        return pd.read_csv(raw_dir / f"{table}.csv", usecols=columns)[columns]

    households: set[int] = set()
    for chunk in pd.read_csv(
        raw_dir / "transaction_data.csv", usecols=["household_key"], chunksize=chunk_size
    ):
        households.update(chunk["household_key"].dropna().unique())

    assignments = source("campaign_table", ["household_key", "CAMPAIGN"])
    mapping = source("coupon", ["COUPON_UPC", "CAMPAIGN"])
    return {
        "product_id": set(source("product", ["PRODUCT_ID"])["PRODUCT_ID"]),
        "campaign": set(source("campaign_desc", ["CAMPAIGN"])["CAMPAIGN"]),
        "household_key": households,
        "demographic_household": set(
            source("hh_demographic", ["household_key"])["household_key"]
        ),
        "household_campaign": pd.MultiIndex.from_frame(assignments.drop_duplicates()),
        "coupon_campaign": pd.MultiIndex.from_frame(mapping.drop_duplicates()),
    }


def relationship_counts(table: str, frame: pd.DataFrame, domains: Mapping) -> dict[str, int]:
    """Count unmatched child rows, retaining the rows in the processed output."""
    metrics: dict[str, int] = {}
    if "product_id" in frame and table != "product":
        metrics["product_not_in_master"] = int((~frame["product_id"].isin(domains["product_id"])).sum())
    if "campaign" in frame and table != "campaign_desc":
        metrics["campaign_not_in_master"] = int((~frame["campaign"].isin(domains["campaign"])).sum())
    if "household_key" in frame and table != "transaction_data":
        metrics["household_not_in_transactions"] = int(
            (~frame["household_key"].isin(domains["household_key"])).sum()
        )
    if table == "transaction_data":
        metrics["lines_without_household_demographics"] = int(
            (~frame["household_key"].isin(domains["demographic_household"])).sum()
        )
    if table == "coupon_redempt":
        for columns, domain in (
            (["coupon_upc", "campaign"], "coupon_campaign"),
            (["household_key", "campaign"], "household_campaign"),
        ):
            codes = pd.MultiIndex.from_frame(frame[columns])
            metrics[f"{domain}_not_in_reference"] = int((~codes.isin(domains[domain])).sum())
    return metrics


def _measure_transaction_reconciliation(raw: pd.DataFrame, clean: pd.DataFrame) -> dict:
    totals = {}
    for column in (*MONETARY, "quantity"):
        before = raw[column.upper()].to_numpy(dtype=float, na_value=np.nan)
        after = clean[column].to_numpy(dtype=float, na_value=np.nan)
        if not np.array_equal(before, after, equal_nan=True):
            raise ValueError(f"Cleaning changed source values in {column}")
        totals[column] = float(np.nansum(after))
    return totals


def _process_table(
    source: Path,
    staging: Path,
    domains: Mapping,
    outliers: Mapping[str, float],
    chunk_size: int,
    csv_output: bool,
) -> dict:
    table = source.stem
    parquet = staging / f"{table}.parquet"
    csv_path = staging / f"{table}.csv"
    raw_rows = cleaned_rows = raw_memory = clean_memory = 0
    before_null: Counter = Counter()
    after_null: Counter = Counter()
    quality: Counter = Counter()
    relationships: Counter = Counter()
    transaction_totals: dict[str, float] = {}
    field_types: dict[str, str] = {}
    key_duplicates = None
    raw_chunks = (
        [pd.read_csv(source, low_memory=False)]
        if table in FULL_READ
        else pd.read_csv(
            source,
            chunksize=chunk_size,
            low_memory=False,
            dtype={"TRANS_TIME": "string"} if table == "transaction_data" else None,
        )
    )

    with ExitStack() as stack:
        writer = None
        for raw in raw_chunks:
            if table == "transaction_data":
                frame, counters = clean_transaction_chunk(raw, raw_rows, outliers)
                for name, value in _measure_transaction_reconciliation(raw, frame).items():
                    transaction_totals[name] = transaction_totals.get(name, 0.0) + value
            else:
                frame, counters = clean_reference_chunk(table, raw, raw_rows)
            for name, value in counters.items():
                if name == "column_names_standardized":
                    quality[name] = max(quality[name], int(value))
                else:
                    quality[name] += int(value)
            relationships.update(relationship_counts(table, frame, domains))
            before_null.update({name: int(value) for name, value in raw.isna().sum().items()})
            after_null.update({name: int(value) for name, value in frame.isna().sum().items()})
            raw_memory += int(raw.memory_usage(index=False, deep=True).sum())
            clean_memory += int(frame.memory_usage(index=False, deep=True).sum())
            raw_rows += len(raw)
            cleaned_rows += len(frame)

            if table in SINGLE_KEYS:
                key_duplicates = int(frame.duplicated(subset=list(SINGLE_KEYS[table])).sum())
                if key_duplicates:
                    raise ValueError(f"{table}: {key_duplicates} rows repeat its cleaned key")
            batch = pa.Table.from_pandas(frame, preserve_index=False)
            if writer is None:
                writer = stack.enter_context(pq.ParquetWriter(parquet, batch.schema, compression="zstd"))
                field_types = {field.name: str(field.type) for field in batch.schema}
            writer.write_table(batch)
            if csv_output:
                frame.to_csv(csv_path, index=False, mode="a", header=not csv_path.exists())

    if writer is None:
        raise ValueError(f"No data read from {source.name}")
    measured_rows = pq.ParquetFile(parquet).metadata.num_rows
    if measured_rows != cleaned_rows:
        raise RuntimeError(f"Parquet row count mismatch for {table}")
    if raw_rows != cleaned_rows and table != "coupon":
        raise RuntimeError(f"Unexpected row-count change for {table}")
    return {
        "table": table,
        "raw_rows": raw_rows,
        "cleaned_rows": cleaned_rows,
        "rows_removed": raw_rows - cleaned_rows,
        "raw_memory_bytes": raw_memory,
        "cleaned_memory_bytes": clean_memory,
        "raw_null_by_column": dict(before_null),
        "cleaned_null_by_column": dict(after_null),
        "raw_null_cells": sum(before_null.values()),
        "cleaned_null_cells": sum(after_null.values()),
        "key_duplicates_after": key_duplicates,
        "quality": dict(quality),
        "relationships": dict(relationships),
        "parquet_bytes": parquet.stat().st_size,
        "csv_bytes": csv_path.stat().st_size if csv_output else None,
        "parquet_schema": field_types,
        "reconciled_totals": {
            name: round(value, 6) for name, value in transaction_totals.items()
        },
    }


def clean_dataset(
    raw_dir: Path,
    output_dir: Path,
    *,
    chunk_size: int = 250_000,
    csv_output: bool = True,
    expected_checksums: Mapping[str, str] | None = None,
) -> dict:
    """Write an all-or-nothing processed snapshot with aggregate audit metadata."""
    raw_dir, output_dir = raw_dir.resolve(), output_dir.resolve()
    if raw_dir == output_dir or raw_dir in output_dir.parents or output_dir in raw_dir.parents:
        raise ValueError("Source and output directories must be separate")
    if output_dir.exists():
        raise FileExistsError(f"{output_dir} exists. Choose a new output directory.")
    if chunk_size < 1:
        raise ValueError("chunk_size must be a positive integer")
    checksums = source_checksums(raw_dir)
    if expected_checksums is not None and checksums != expected_checksums:
        raise ValueError("Source bytes differ from the verified dataset version")
    domains = _domains(raw_dir, chunk_size)
    numeric_base = pd.read_csv(raw_dir / "transaction_data.csv", usecols=["QUANTITY", "SALES_VALUE"])
    outliers = estimate_outlier_limits(numeric_base)
    del numeric_base
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".phase2-", dir=output_dir.parent) as workspace:
        staging = Path(workspace) / "snapshot"
        staging.mkdir()
        tables = []
        for name in EXPECTED_FILES:
            results = _process_table(raw_dir / name, staging, domains, outliers, chunk_size, csv_output)
            tables.append(results)
            print(
                f"{name}: {results['raw_rows']:,} raw rows, {results['cleaned_rows']:,} cleaned rows",
                flush=True,
            )
        if source_checksums(raw_dir) != checksums:
            raise RuntimeError("Raw data changed during the cleaning run")
        audit = {
            "phase": 2,
            "source_checksums": checksums,
            "raw_files_unchanged": True,
            "chunk_rows": chunk_size,
            "outlier_percentile": 99.9,
            "outlier_limits": outliers,
            "csv_output": csv_output,
            "tables": tables,
        }
        atomic_write_json(staging / "quality_audit.json", audit)
        staging.rename(output_dir)
    return audit
