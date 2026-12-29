"""Deterministic Phase 2 cleaning for non-transaction source tables.

The functions in this module are deliberately conservative:

* raw DataFrames are never mutated;
* source column names must match the measured Phase 1 headers;
* output names are stable snake_case names;
* nullable pandas extension dtypes remain stable across CSV chunks and convert
  cleanly to Arrow/Parquet;
* relative day and week indexes remain integers, not invented calendar dates;
* causal rows are never collapsed because product-store-week is non-unique;
* coupon rows are deduplicated only when the complete cleaned mapping is equal.

``start_row`` is the number of source data rows processed before the supplied
frame.  ``source_row_id`` is therefore a one-based source-data row number:
the first frame uses ``start_row=0`` and receives identifiers 1..N.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Dict, Mapping, Sequence, Tuple

import numpy as np
import pandas as pd
from pandas.api.types import is_float_dtype, is_integer_dtype


@dataclass(frozen=True)
class ColumnSpec:
    """One raw-to-clean column mapping and its stable logical dtype."""

    raw_name: str
    clean_name: str
    dtype: str


TABLE_SCHEMAS: Mapping[str, Tuple[ColumnSpec, ...]] = {
    "campaign_desc": (
        ColumnSpec("DESCRIPTION", "description", "string"),
        ColumnSpec("CAMPAIGN", "campaign", "Int64"),
        ColumnSpec("START_DAY", "start_day", "Int64"),
        ColumnSpec("END_DAY", "end_day", "Int64"),
    ),
    "campaign_table": (
        ColumnSpec("DESCRIPTION", "description", "string"),
        ColumnSpec("household_key", "household_key", "Int64"),
        ColumnSpec("CAMPAIGN", "campaign", "Int64"),
    ),
    "causal_data": (
        ColumnSpec("PRODUCT_ID", "product_id", "Int64"),
        ColumnSpec("STORE_ID", "store_id", "Int64"),
        ColumnSpec("WEEK_NO", "week_no", "Int64"),
        ColumnSpec("display", "display", "string"),
        ColumnSpec("mailer", "mailer", "string"),
    ),
    "coupon": (
        ColumnSpec("COUPON_UPC", "coupon_upc", "Int64"),
        ColumnSpec("PRODUCT_ID", "product_id", "Int64"),
        ColumnSpec("CAMPAIGN", "campaign", "Int64"),
    ),
    "coupon_redempt": (
        ColumnSpec("household_key", "household_key", "Int64"),
        ColumnSpec("DAY", "day", "Int64"),
        ColumnSpec("COUPON_UPC", "coupon_upc", "Int64"),
        ColumnSpec("CAMPAIGN", "campaign", "Int64"),
    ),
    "hh_demographic": (
        ColumnSpec("AGE_DESC", "age_desc", "string"),
        ColumnSpec("MARITAL_STATUS_CODE", "marital_status_code", "string"),
        ColumnSpec("INCOME_DESC", "income_desc", "string"),
        ColumnSpec("HOMEOWNER_DESC", "homeowner_desc", "string"),
        ColumnSpec("HH_COMP_DESC", "hh_comp_desc", "string"),
        ColumnSpec("HOUSEHOLD_SIZE_DESC", "household_size_desc", "string"),
        ColumnSpec("KID_CATEGORY_DESC", "kid_category_desc", "string"),
        ColumnSpec("household_key", "household_key", "Int64"),
    ),
    "product": (
        ColumnSpec("PRODUCT_ID", "product_id", "Int64"),
        ColumnSpec("MANUFACTURER", "manufacturer", "Int64"),
        ColumnSpec("DEPARTMENT", "department", "string"),
        ColumnSpec("BRAND", "brand", "string"),
        ColumnSpec("COMMODITY_DESC", "commodity_desc", "string"),
        ColumnSpec("SUB_COMMODITY_DESC", "sub_commodity_desc", "string"),
        ColumnSpec("CURR_SIZE_OF_PRODUCT", "curr_size_of_product", "string"),
    ),
}

EXPECTED_RAW_COLUMNS: Mapping[str, Tuple[str, ...]] = {
    table: tuple(spec.raw_name for spec in schema) for table, schema in TABLE_SCHEMAS.items()
}

SOURCE_ROW_ID_TABLES = frozenset({"causal_data", "coupon"})
ARROW_STRING_DTYPE = pd.StringDtype(storage="pyarrow")

# These tokens mean “no value” when they occupy the complete, trimmed field.
# Source categories such as "Unknown", "None/Unknown", and the marital code
# "U" are intentionally absent because they carry source-system information.
KNOWN_NULL_TOKENS = frozenset({"", "<na>", "n/a", "na", "nan", "null"})

STAT_KEYS: Tuple[str, ...] = (
    "input_rows",
    "output_rows",
    "input_missing_values",
    "output_missing_values",
    "column_names_standardized",
    "whitespace_values_trimmed",
    "placeholder_values_to_missing",
    "invalid_integer_values_to_missing",
    "exact_duplicates_removed",
    "source_row_ids_added",
    "causal_rows_retained",
)


def _empty_stats() -> Dict[str, int]:
    return {key: 0 for key in STAT_KEYS}


def _validate_inputs(table: str, raw: pd.DataFrame, start_row: int) -> str:
    if not isinstance(table, str):
        raise TypeError("table must be a source table stem string")
    normalized = table.strip().lower()
    if normalized == "transaction_data":
        raise ValueError("transaction_data is cleaned by the transaction pipeline")
    if normalized not in TABLE_SCHEMAS:
        supported = ", ".join(sorted(TABLE_SCHEMAS))
        raise ValueError(f"Unsupported reference table {table!r}; expected one of: {supported}")
    if not isinstance(raw, pd.DataFrame):
        raise TypeError("raw must be a pandas DataFrame")
    if isinstance(start_row, bool) or not isinstance(start_row, (int, np.integer)):
        raise TypeError("start_row must be a non-negative integer")
    if int(start_row) < 0:
        raise ValueError("start_row must be non-negative")

    expected = EXPECTED_RAW_COLUMNS[normalized]
    actual = tuple(str(column) for column in raw.columns)
    if actual != expected:
        raise ValueError(
            f"Unexpected columns for {normalized}. Expected {list(expected)!r}; "
            f"received {list(actual)!r}"
        )
    if int(start_row) + len(raw) > np.iinfo(np.int64).max:
        raise OverflowError("source_row_id would exceed signed 64-bit integer range")
    return normalized


def _strip_and_mark_placeholders(
    series: pd.Series, stats: Dict[str, int]
) -> pd.Series:
    """Return nullable trimmed text and count conservative null conversions."""

    text = series.astype(ARROW_STRING_DTYPE)
    present = text.notna()
    stripped = text.str.strip()
    trimmed = present & stripped.ne(text).fillna(False)
    stats["whitespace_values_trimmed"] += int(trimmed.sum())

    placeholders = present & stripped.str.casefold().isin(KNOWN_NULL_TOKENS).fillna(False)
    stats["placeholder_values_to_missing"] += int(placeholders.sum())
    return stripped.mask(placeholders, pd.NA).astype(ARROW_STRING_DTYPE)


def _clean_text(series: pd.Series, stats: Dict[str, int]) -> pd.Series:
    return _strip_and_mark_placeholders(series, stats).reset_index(drop=True)


def _clean_integer(series: pd.Series, stats: Dict[str, int]) -> pd.Series:
    """Coerce integer-like data without inventing values for invalid cells."""

    # Actual identifier/day/week columns are normally inferred as int64.  Keep
    # that large-table path fast while still using the nullable extension dtype.
    integer_info = np.iinfo(np.int64)
    if is_integer_dtype(series.dtype):
        invalid = series.notna() & (
            series.lt(integer_info.min) | series.gt(integer_info.max)
        )
        stats["invalid_integer_values_to_missing"] += int(invalid.sum())
        return series.mask(invalid).astype("Int64").reset_index(drop=True)

    if is_float_dtype(series.dtype):
        candidate = series.copy(deep=False)
        values = candidate.to_numpy(dtype="float64", na_value=np.nan)
        source_present = candidate.notna().to_numpy()
        # int64.max rounds to 2**63 as float. The exclusive upper bound avoids
        # allowing that rounded overflow value into the nullable integer cast.
        valid = (
            np.isfinite(values)
            & (np.floor(values) == values)
            & (values >= -(2.0**63))
            & (values < 2.0**63)
        )
        stats["invalid_integer_values_to_missing"] += int(
            np.count_nonzero(source_present & ~valid)
        )
        safe_values = pd.Series(values).where(valid)
        return safe_values.astype("Int64").reset_index(drop=True)

    candidate = _strip_and_mark_placeholders(series, stats)
    parsed = []
    invalid_count = 0
    for value in candidate.tolist():
        if pd.isna(value):
            parsed.append(pd.NA)
            continue
        try:
            number = Decimal(str(value))
        except (InvalidOperation, ValueError):
            parsed.append(pd.NA)
            invalid_count += 1
            continue
        if not number.is_finite() or number != number.to_integral_value():
            parsed.append(pd.NA)
            invalid_count += 1
            continue
        integer = int(number)
        if integer < integer_info.min or integer > integer_info.max:
            parsed.append(pd.NA)
            invalid_count += 1
            continue
        parsed.append(integer)
    stats["invalid_integer_values_to_missing"] += invalid_count
    return pd.Series(pd.array(parsed, dtype="Int64"))


def _source_row_ids(start_row: int, length: int) -> pd.Series:
    values = range(int(start_row) + 1, int(start_row) + length + 1)
    return pd.Series(pd.array(values, dtype="Int64"), name="source_row_id")


def clean_reference_chunk(
    table: str, raw: pd.DataFrame, start_row: int
) -> tuple[pd.DataFrame, dict[str, int]]:
    """Clean one reference-table frame and return it with integer audit counts.

    Parameters
    ----------
    table:
        Source filename stem. ``transaction_data`` is intentionally unsupported.
    raw:
        Frame with the exact original source headers in their original order.
    start_row:
        Count of data rows before this frame; used to make global, one-based
        ``source_row_id`` values for causal and coupon records.

    Notes
    -----
    ``causal_data`` is designed for streaming and every row is retained, including
    repeated product-store-week keys with conflicting flags.  ``coupon`` removes
    only complete duplicate mappings after cleaning; its caller must pass the full
    coupon table in one frame to obtain dataset-wide duplicate removal. Different
    products for the same coupon/campaign remain separate eligibility rows.
    """

    normalized = _validate_inputs(table, raw, start_row)
    schema = TABLE_SCHEMAS[normalized]
    stats = _empty_stats()
    stats["input_rows"] = int(len(raw))
    stats["input_missing_values"] = int(raw.isna().sum().sum())
    stats["column_names_standardized"] = sum(
        spec.raw_name != spec.clean_name for spec in schema
    )

    cleaned_columns: Dict[str, pd.Series] = {}
    for spec in schema:
        source = raw[spec.raw_name]
        if spec.dtype == "Int64":
            cleaned_columns[spec.clean_name] = _clean_integer(source, stats)
        elif spec.dtype == "string":
            cleaned_columns[spec.clean_name] = _clean_text(source, stats)
        else:  # pragma: no cover - schemas are module-owned constants
            raise AssertionError(f"Unhandled dtype {spec.dtype!r}")

    cleaned = pd.DataFrame(cleaned_columns)

    if normalized in SOURCE_ROW_ID_TABLES:
        cleaned.insert(0, "source_row_id", _source_row_ids(int(start_row), len(cleaned)))
        # Count source rows assigned lineage before any exact coupon duplicate is
        # removed; input/output row counts separately explain the dropped rows.
        stats["source_row_ids_added"] = int(len(cleaned))

    if normalized == "coupon":
        # "Exact" means identical source fields. De-duplicating after invalid
        # values become NA could collapse different bad values and would invent
        # an equivalence that is not present in the source.
        duplicate_mask = raw.duplicated(
            subset=list(EXPECTED_RAW_COLUMNS[normalized]), keep="first"
        )
        stats["exact_duplicates_removed"] = int(duplicate_mask.sum())
        cleaned = cleaned.loc[~duplicate_mask.to_numpy()].reset_index(drop=True)
    else:
        cleaned = cleaned.reset_index(drop=True)

    if normalized == "causal_data":
        # No within-chunk de-duplication: duplicates can cross chunk boundaries,
        # and different flags for the same key must be investigated, not chosen.
        stats["causal_rows_retained"] = int(len(cleaned))

    stats["output_rows"] = int(len(cleaned))
    stats["output_missing_values"] = int(cleaned.isna().sum().sum())
    return cleaned, stats


__all__ = [
    "EXPECTED_RAW_COLUMNS",
    "KNOWN_NULL_TOKENS",
    "ARROW_STRING_DTYPE",
    "TABLE_SCHEMAS",
    "clean_reference_chunk",
]
