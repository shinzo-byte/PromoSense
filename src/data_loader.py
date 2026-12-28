"""Memory-conscious loading and profiling helpers for the Complete Journey data.

The largest source file has tens of millions of rows, so all full-table operations
stream CSV chunks. The functions here are used by both scripts and the notebook to
avoid duplicated business logic.
"""

from __future__ import annotations

import json
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, Iterator, List, Mapping, Optional, Sequence, Set, Tuple

import numpy as np
import pandas as pd

from src.utils import human_bytes


DATASET_HANDLE = "frtgnn/dunnhumby-the-complete-journey"

EXPECTED_FILES: Tuple[str, ...] = (
    "campaign_desc.csv",
    "campaign_table.csv",
    "causal_data.csv",
    "coupon.csv",
    "coupon_redempt.csv",
    "hh_demographic.csv",
    "product.csv",
    "transaction_data.csv",
)

TABLE_PURPOSES: Mapping[str, str] = {
    "campaign_desc": "Campaign master with campaign labels and relative start/end days.",
    "campaign_table": "Bridge assigning households to marketing campaigns.",
    "causal_data": "Weekly product-store promotion conditions such as display and mailer support.",
    "coupon": "Bridge mapping campaign coupons to eligible products.",
    "coupon_redempt": "Observed coupon-redemption events by household and relative day.",
    "hh_demographic": "Household-level demographic bands for the covered subset of households.",
    "product": "Anonymized product master and merchandising hierarchy.",
    "transaction_data": "Item-level retail purchase lines nested inside shopping baskets.",
}

TABLE_GRAINS: Mapping[str, str] = {
    "campaign_desc": "one row per campaign",
    "campaign_table": "one row per household-campaign assignment",
    "causal_data": "one recorded promotion-state row; product-store-week is a non-unique candidate grain",
    "coupon": "one recorded coupon-product-campaign row; duplicate mappings may exist",
    "coupon_redempt": "one row per observed household coupon-redemption event",
    "hh_demographic": "one row per household with available demographics",
    "product": "one row per product",
    "transaction_data": "one row per product line within a household basket",
}

CANDIDATE_KEYS: Mapping[str, Tuple[Tuple[str, ...], ...]] = {
    "campaign_desc": (("CAMPAIGN",),),
    "campaign_table": (("household_key", "CAMPAIGN"),),
    "causal_data": (("PRODUCT_ID", "STORE_ID", "WEEK_NO"),),
    "coupon": (("COUPON_UPC", "PRODUCT_ID", "CAMPAIGN"),),
    "coupon_redempt": (("household_key", "DAY", "COUPON_UPC", "CAMPAIGN"),),
    "hh_demographic": (("household_key",),),
    "product": (("PRODUCT_ID",),),
    # The source has no explicit transaction-line identifier. BASKET_ID alone is
    # deliberately not claimed as a key because a basket contains many products.
    "transaction_data": (),
}

TIME_COLUMNS: Set[str] = {"DAY", "WEEK_NO", "START_DAY", "END_DAY", "TRANS_TIME"}

COLUMN_MEANINGS: Mapping[str, str] = {
    "household_key": "Anonymized household identifier.",
    "BASKET_ID": "Identifier for a shopping basket/checkout event.",
    "DAY": "Relative day index within the dataset; not a verified calendar date.",
    "PRODUCT_ID": "Anonymized product identifier.",
    "QUANTITY": "Number of units recorded on the transaction line.",
    "SALES_VALUE": "Recorded line sales value after source-system adjustments.",
    "STORE_ID": "Anonymized store identifier.",
    "RETAIL_DISC": "Retail discount amount recorded for the transaction line.",
    "TRANS_TIME": "Source transaction time encoded as HHMM-like numeric text.",
    "WEEK_NO": "Relative week index within the dataset.",
    "COUPON_DISC": "Coupon discount amount recorded for the transaction line.",
    "COUPON_MATCH_DISC": "Coupon match discount recorded for the transaction line.",
    "MANUFACTURER": "Anonymized manufacturer identifier; it is not a real company label.",
    "DEPARTMENT": "Top-level retail department label.",
    "BRAND": "Source brand-type label; not necessarily a consumer-facing brand name.",
    "COMMODITY_DESC": "Product commodity/category description.",
    "SUB_COMMODITY_DESC": "More detailed product sub-category description.",
    "CURR_SIZE_OF_PRODUCT": "Source text describing the current package size.",
    "DESCRIPTION": "Source campaign description or campaign type label.",
    "CAMPAIGN": "Anonymized campaign identifier.",
    "START_DAY": "Relative day on which the campaign starts.",
    "END_DAY": "Relative day on which the campaign ends.",
    "COUPON_UPC": "Anonymized coupon code/identifier.",
    "display": "Code indicating in-store display support for a product-store-week.",
    "mailer": "Code indicating mailer/advertising support for a product-store-week.",
    "AGE_DESC": "Banded age description for the household.",
    "MARITAL_STATUS_CODE": "Coded household marital-status group.",
    "INCOME_DESC": "Banded household income description.",
    "HOMEOWNER_DESC": "Household home-ownership group.",
    "HH_COMP_DESC": "Household composition description.",
    "HOUSEHOLD_SIZE_DESC": "Banded household size description.",
    "KID_CATEGORY_DESC": "Banded presence/number-of-children description.",
}


@dataclass(frozen=True)
class TableProfile:
    """Serializable summary of one source CSV."""

    table: str
    file_name: str
    file_size_bytes: int
    file_size_human: str
    rows: int
    columns: int
    column_names: str
    dtypes: str
    missing_values: int
    duplicate_records: int
    duplicate_method: str
    candidate_keys: str
    candidate_key_duplicates: str
    memory_bytes: int
    memory_human: str
    time_coverage: str
    grain: str
    business_purpose: str
    limitations: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def discover_csv_files(data_dir: Path) -> List[Path]:
    """Return source CSVs in deterministic order."""

    return sorted(Path(data_dir).glob("*.csv"), key=lambda path: path.name.lower())


def validate_expected_files(data_dir: Path) -> Tuple[List[Path], List[str]]:
    """Return non-empty expected files and missing/empty file names."""

    root = Path(data_dir)
    present: List[Path] = []
    missing: List[str] = []
    for name in EXPECTED_FILES:
        path = root / name
        if path.is_file() and path.stat().st_size > 0:
            present.append(path)
        else:
            missing.append(name)
    return present, missing


def read_csv_sample(path: Path, rows: int = 5) -> pd.DataFrame:
    """Read a small sample while preserving source column names."""

    if rows <= 0:
        raise ValueError("rows must be positive")
    return pd.read_csv(Path(path), nrows=rows, low_memory=False)


def iter_csv_chunks(path: Path, chunk_size: int = 500_000) -> Iterator[pd.DataFrame]:
    """Stream a CSV as pandas DataFrames."""

    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    yield from pd.read_csv(Path(path), chunksize=chunk_size, low_memory=False)


def _safe_value(value: Any, column: str) -> str:
    """Return a non-identifying example format for a data-dictionary row."""

    upper = column.upper()
    if upper.endswith("_ID") or upper in {"BASKET_ID", "COUPON_UPC", "CAMPAIGN"} or "KEY" in upper:
        return "<anonymized identifier>"
    if pd.isna(value):
        return "<missing>"
    if isinstance(value, (np.integer, int)):
        return "<integer>"
    if isinstance(value, (np.floating, float)):
        return "<decimal>"
    text = str(value)
    return f"<text; max observed sample length {len(text)}>"


def _column_role(table: str, column: str) -> str:
    keys = CANDIDATE_KEYS.get(table, ())
    if any(len(key) == 1 and key[0] == column for key in keys):
        return "candidate primary key"
    if any(column in key for key in keys):
        return "part of candidate composite key"
    known_foreign = {
        "household_key": "foreign-key candidate to household entities",
        "PRODUCT_ID": "foreign-key candidate to product.PRODUCT_ID",
        "CAMPAIGN": "foreign-key candidate to campaign_desc.CAMPAIGN",
        "COUPON_UPC": "coupon relationship key",
        "STORE_ID": "store relationship key (no separate store master provided)",
    }
    return known_foreign.get(column, "attribute/measure")


def _count_adjacent_duplicates(sorted_hashes: np.memmap, block_size: int = 2_000_000) -> int:
    duplicate_count = 0
    previous: Optional[np.uint64] = None
    length = len(sorted_hashes)
    for start in range(0, length, block_size):
        block = np.asarray(sorted_hashes[start : start + block_size])
        if block.size == 0:
            continue
        if previous is not None and block[0] == previous:
            duplicate_count += 1
        if block.size > 1:
            duplicate_count += int(np.count_nonzero(block[1:] == block[:-1]))
        previous = block[-1]
    return duplicate_count


def _finish_hash_file(path: Path, count: int) -> int:
    """Sort persisted 64-bit row fingerprints and count repeats beyond the first."""

    if count <= 1:
        return 0
    hashes = np.memmap(path, dtype="uint64", mode="r+", shape=(count,))
    hashes.sort(kind="quicksort")
    duplicates = _count_adjacent_duplicates(hashes)
    hashes.flush()
    del hashes
    return duplicates


def profile_csv(
    path: Path,
    chunk_size: int = 500_000,
    temporary_dir: Optional[Path] = None,
) -> Tuple[TableProfile, List[Dict[str, Any]]]:
    """Profile one CSV in chunks and return table and column-level records.

    Duplicate counts use deterministic pandas 64-bit row fingerprints written to
    disk and sorted after the scan. This avoids holding tens of millions of hashes
    in RAM. Hash collision risk is extremely small but non-zero, so the method is
    recorded explicitly instead of being represented as a database constraint.
    """

    source = Path(path)
    table = source.stem
    candidate_keys = CANDIDATE_KEYS.get(table, ())
    temp_root = Path(temporary_dir) if temporary_dir else source.parent
    temp_root.mkdir(parents=True, exist_ok=True)

    row_hash_handle = tempfile.NamedTemporaryFile(
        prefix=f".{table}.rows.", suffix=".uint64", dir=str(temp_root), delete=False
    )
    row_hash_path = Path(row_hash_handle.name)
    row_hash_handle.close()
    key_paths: Dict[Tuple[str, ...], Path] = {}
    key_handles: Dict[Tuple[str, ...], Any] = {}

    row_count = 0
    memory_bytes = 0
    columns: List[str] = []
    dtypes: Dict[str, Set[str]] = {}
    missing: Dict[str, int] = {}
    unique_values: Dict[str, Set[Any]] = {}
    examples: Dict[str, Any] = {}
    minimums: Dict[str, Any] = {}
    maximums: Dict[str, Any] = {}

    try:
        with row_hash_path.open("ab") as row_hash_output:
            for chunk in iter_csv_chunks(source, chunk_size=chunk_size):
                if not columns:
                    columns = list(chunk.columns)
                    for key in candidate_keys:
                        if all(column in columns for column in key):
                            handle = tempfile.NamedTemporaryFile(
                                prefix=f".{table}.key.",
                                suffix=".uint64",
                                dir=str(temp_root),
                                delete=False,
                            )
                            key_paths[key] = Path(handle.name)
                            key_handles[key] = handle
                row_count += len(chunk)
                memory_bytes += int(chunk.memory_usage(index=True, deep=True).sum())

                row_hashes = pd.util.hash_pandas_object(chunk, index=False).to_numpy(
                    dtype="uint64", copy=False
                )
                row_hash_output.write(row_hashes.tobytes())

                for key, handle in key_handles.items():
                    key_hashes = pd.util.hash_pandas_object(
                        chunk.loc[:, list(key)], index=False
                    ).to_numpy(dtype="uint64", copy=False)
                    handle.write(key_hashes.tobytes())

                for column in columns:
                    series = chunk[column]
                    dtypes.setdefault(column, set()).add(str(series.dtype))
                    missing[column] = missing.get(column, 0) + int(series.isna().sum())
                    values = series.dropna().unique()
                    unique_values.setdefault(column, set()).update(values.tolist())
                    if column not in examples and len(values):
                        examples[column] = values[0]
                    if column in TIME_COLUMNS and len(values):
                        current_min = series.min(skipna=True)
                        current_max = series.max(skipna=True)
                        if column not in minimums or current_min < minimums[column]:
                            minimums[column] = current_min
                        if column not in maximums or current_max > maximums[column]:
                            maximums[column] = current_max

        for handle in key_handles.values():
            handle.close()

        duplicate_records = _finish_hash_file(row_hash_path, row_count)
        key_duplicate_parts: List[str] = []
        key_duplicate_counts: Dict[Tuple[str, ...], int] = {}
        for key in candidate_keys:
            if key not in key_paths:
                key_duplicate_parts.append(f"{' + '.join(key)}: columns missing")
                continue
            duplicate_count = _finish_hash_file(key_paths[key], row_count)
            key_duplicate_counts[key] = duplicate_count
            key_duplicate_parts.append(f"{' + '.join(key)}: {duplicate_count}")

        time_parts = [
            f"{column}={minimums[column]}..{maximums[column]}"
            for column in columns
            if column in minimums
        ]
        dtype_text = "; ".join(
            f"{column}: {'|'.join(sorted(dtypes[column]))}" for column in columns
        )
        limitations = (
            "IDs are anonymized; relative day/week values are not verified calendar dates; "
            "record-duplicate counts use 64-bit fingerprints."
        )
        if table == "hh_demographic":
            limitations += " Demographics cover only a subset of transacting households."
        if table in {"campaign_desc", "campaign_table", "coupon", "coupon_redempt", "causal_data"}:
            limitations += " Exposure fields support association analysis but do not alone prove causal lift."
        non_unique_keys = [
            " + ".join(key)
            for key, count in key_duplicate_counts.items()
            if count > 0
        ]
        if non_unique_keys:
            limitations += (
                " Measured candidate key(s) are non-unique: "
                + "; ".join(non_unique_keys)
                + "."
            )

        table_profile = TableProfile(
            table=table,
            file_name=source.name,
            file_size_bytes=source.stat().st_size,
            file_size_human=human_bytes(source.stat().st_size),
            rows=row_count,
            columns=len(columns),
            column_names="; ".join(columns),
            dtypes=dtype_text,
            missing_values=sum(missing.values()),
            duplicate_records=duplicate_records,
            duplicate_method="sorted pandas uint64 row fingerprints",
            candidate_keys="; ".join(" + ".join(key) for key in candidate_keys)
            or "No explicit line-level key supplied",
            candidate_key_duplicates="; ".join(key_duplicate_parts) or "Not applicable",
            memory_bytes=memory_bytes,
            memory_human=human_bytes(memory_bytes),
            time_coverage="; ".join(time_parts) or "No time index in this table",
            grain=TABLE_GRAINS.get(table, "verify from source documentation"),
            business_purpose=TABLE_PURPOSES.get(table, "source table requiring business review"),
            limitations=limitations,
        )

        dictionary_rows: List[Dict[str, Any]] = []
        for position, column in enumerate(columns, start=1):
            dictionary_rows.append(
                {
                    "table": table,
                    "column_position": position,
                    "column": column,
                    "physical_dtype": "|".join(sorted(dtypes[column])),
                    "business_meaning": COLUMN_MEANINGS.get(
                        column, "Meaning not supplied by the source; requires domain validation."
                    ),
                    "nullable": missing[column] > 0,
                    "missing_count": missing[column],
                    "unique_count": len(unique_values[column]),
                    "example_format": _safe_value(examples.get(column, np.nan), column),
                    "key_role": _column_role(table, column),
                    "units_or_encoding": _units_or_encoding(column),
                    "caveats": _column_caveat(column),
                }
            )
        return table_profile, dictionary_rows
    finally:
        for handle in key_handles.values():
            if not handle.closed:
                handle.close()
        for temporary_path in [row_hash_path, *key_paths.values()]:
            try:
                temporary_path.unlink()
            except FileNotFoundError:
                pass


def _units_or_encoding(column: str) -> str:
    mapping = {
        "DAY": "relative day number",
        "WEEK_NO": "relative week number",
        "START_DAY": "relative day number",
        "END_DAY": "relative day number",
        "TRANS_TIME": "HHMM-like source encoding; validate before time arithmetic",
        "QUANTITY": "units",
        "SALES_VALUE": "source currency units (currency not specified)",
        "RETAIL_DISC": "source currency units; sign follows source convention",
        "COUPON_DISC": "source currency units; sign follows source convention",
        "COUPON_MATCH_DISC": "source currency units; sign follows source convention",
    }
    return mapping.get(column, "categorical code/text or identifier")


def _column_caveat(column: str) -> str:
    if column in {"SALES_VALUE", "RETAIL_DISC", "COUPON_DISC", "COUPON_MATCH_DISC"}:
        return "Do not recompute or double-count discounts until Phase 2 validates source semantics."
    if column in {"DAY", "WEEK_NO", "START_DAY", "END_DAY"}:
        return "Relative index only; no authoritative calendar-date mapping is provided."
    if column in {"MANUFACTURER", "PRODUCT_ID", "STORE_ID", "household_key"}:
        return "Anonymized value; never map it to a real company, store, product, or person."
    return "Interpret within the measured table grain."


def profiles_to_json(
    profiles: Sequence[TableProfile], dictionary_rows: Sequence[Mapping[str, Any]]
) -> str:
    """Serialize profiling results for notebook or API use."""

    return json.dumps(
        {
            "tables": [profile.to_dict() for profile in profiles],
            "columns": list(dictionary_rows),
        },
        indent=2,
        default=str,
    )
