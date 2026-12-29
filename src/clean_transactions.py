"""Lossless, review-oriented cleaning for Complete Journey transaction chunks.

The cleaner standardizes schema and records data-quality evidence without deleting
rows or rewriting business measures. In particular, ``SALES_VALUE`` is retained as
stored: discount columns are adjustments/evidence and are never subtracted again.

Outlier thresholds are absolute, externally supplied limits. Preferred mapping
keys are ``quantity_abs`` and ``sales_value_abs``; ``quantity`` and ``sales_value``
are accepted aliases. A value is flagged only when ``abs(value) > limit``.
"""

from __future__ import annotations

import math
from typing import Dict, Mapping, Sequence, Tuple

import numpy as np
import pandas as pd


RAW_TRANSACTION_COLUMNS: Tuple[str, ...] = (
    "household_key",
    "BASKET_ID",
    "DAY",
    "PRODUCT_ID",
    "QUANTITY",
    "SALES_VALUE",
    "STORE_ID",
    "RETAIL_DISC",
    "TRANS_TIME",
    "WEEK_NO",
    "COUPON_DISC",
    "COUPON_MATCH_DISC",
)

ORIGINAL_RENAME: Mapping[str, str] = {
    "household_key": "household_key",
    "BASKET_ID": "basket_id",
    "DAY": "day",
    "PRODUCT_ID": "product_id",
    "QUANTITY": "quantity",
    "SALES_VALUE": "sales_value",
    "STORE_ID": "store_id",
    "RETAIL_DISC": "retail_disc",
    "TRANS_TIME": "trans_time",
    "WEEK_NO": "week_no",
    "COUPON_DISC": "coupon_disc",
    "COUPON_MATCH_DISC": "coupon_match_disc",
}

IDENTIFIER_COLUMNS: Tuple[str, ...] = (
    "household_key",
    "BASKET_ID",
    "PRODUCT_ID",
    "STORE_ID",
)

DISCOUNT_COLUMNS: Tuple[str, ...] = (
    "retail_disc",
    "coupon_disc",
    "coupon_match_disc",
)

# Verified Phase 1 source coverage. These are relative indexes, not dates.
OBSERVED_DAY_RANGE = (1, 711)
OBSERVED_WEEK_RANGE = (1, 102)
CURRENCY_DECIMAL_PLACES = 2


def _validate_start_row(start_row: int, row_count: int) -> None:
    if isinstance(start_row, bool) or not isinstance(start_row, (int, np.integer)):
        raise TypeError("start_row must be a non-negative integer row count")
    if start_row < 0:
        raise ValueError("start_row must be non-negative")
    if start_row > np.iinfo(np.int64).max - row_count:
        raise OverflowError("transaction_line_id would exceed int64")


def _absolute_limit(limits: Mapping[str, float], field: str) -> float:
    aliases = (f"{field}_abs", field)
    supplied = [(key, limits[key]) for key in aliases if key in limits]
    if not supplied:
        raise KeyError(
            f"outlier_limits must contain '{field}_abs' "
            f"(preferred) or '{field}'"
        )
    numeric_values = []
    for key, value in supplied:
        if isinstance(value, bool):
            raise TypeError(f"outlier limit '{key}' must be numeric")
        try:
            numeric = float(value)
        except (TypeError, ValueError) as exc:
            raise TypeError(f"outlier limit '{key}' must be numeric") from exc
        if not math.isfinite(numeric) or numeric < 0:
            raise ValueError(f"outlier limit '{key}' must be finite and non-negative")
        numeric_values.append(numeric)
    if len(set(numeric_values)) > 1:
        raise ValueError(f"Conflicting outlier limits supplied for '{field}'")
    return numeric_values[0]


def _coerce_nullable_integer(series: pd.Series) -> Tuple[pd.Series, pd.Series]:
    """Return nullable Int64 values and a non-null invalid-input mask.

    Missing source values stay missing and are not called parse failures. Non-null
    values that are non-numeric, non-finite, fractional, or outside int64 become
    ``pd.NA`` and are marked invalid so the raw layer remains the recovery source.
    """

    source_missing = series.isna()
    numeric = pd.to_numeric(series, errors="coerce", dtype_backend="numpy_nullable")
    invalid = (~source_missing & numeric.isna()).astype(bool)

    present = numeric.notna()
    if present.any():
        as_float = numeric.astype("Float64")
        finite = pd.Series(
            np.isfinite(as_float.to_numpy(dtype="float64", na_value=np.nan)),
            index=series.index,
        )
        fractional = present & finite & as_float.mod(1).ne(0).fillna(False)
        outside = present & finite & (
            as_float.lt(np.iinfo(np.int64).min).fillna(False)
            | as_float.gt(np.iinfo(np.int64).max).fillna(False)
        )
        non_finite = present & ~finite
        invalid = invalid | fractional.astype(bool) | outside.astype(bool) | non_finite.astype(bool)

    cleaned_numeric = numeric.mask(invalid, pd.NA)
    try:
        cleaned = cleaned_numeric.astype("Int64")
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Integer conversion failed after validation") from exc
    return cleaned, invalid.astype(bool)


def _coerce_nullable_float(series: pd.Series) -> Tuple[pd.Series, pd.Series]:
    """Return nullable Float64 values and a non-null invalid-input mask."""

    source_missing = series.isna()
    numeric = pd.to_numeric(series, errors="coerce", dtype_backend="numpy_nullable")
    converted = numeric.astype("Float64")
    finite = pd.Series(
        np.isfinite(converted.to_numpy(dtype="float64", na_value=np.nan)),
        index=series.index,
    )
    invalid = ((~source_missing & numeric.isna()) | (numeric.notna() & ~finite)).astype(bool)
    return converted.mask(invalid, pd.NA).astype("Float64"), invalid


def _nullable_flag(condition: pd.Series, available: pd.Series) -> pd.Series:
    result = pd.Series(pd.NA, index=condition.index, dtype="boolean")
    result.loc[available] = condition.loc[available].astype(bool)
    return result


def _currency_evidence(series: pd.Series) -> pd.Series:
    """Round monetary evidence to cents without changing the stored amount.

    The raw extract contains sub-cent floating-point residue. pandas' deterministic
    decimal rounding prevents that residue from becoming a discount/sign flag while
    the original nullable Float64 series remains available for reconciliation.
    """

    return series.round(CURRENCY_DECIMAL_PLACES).astype("Float64")


def _evidence_any(predicate_frame: pd.DataFrame) -> pd.Series:
    """Three-valued ANY: true with evidence, false only when all inputs are known."""

    any_true = predicate_frame.fillna(False).any(axis=1)
    all_known = predicate_frame.notna().all(axis=1)
    result = pd.Series(pd.NA, index=predicate_frame.index, dtype="boolean")
    result.loc[any_true] = True
    result.loc[~any_true & all_known] = False
    return result


def _true_count(series: pd.Series) -> int:
    return int(series.fillna(False).astype(bool).sum())


def estimate_outlier_limits(
    transactions: pd.DataFrame,
    quantile: float = 0.999,
) -> Dict[str, float]:
    """Estimate deterministic absolute thresholds from a reference data set.

    The estimate is the higher interpolation of the requested quantile of absolute
    non-missing values. Fit this once on a documented reference/training period and
    persist the result; do not recompute it independently for each chunk, because
    chunk-specific thresholds make flags incomparable.

    The input may use raw names (``QUANTITY``, ``SALES_VALUE``) or cleaned names.
    Invalid/non-finite values are excluded from estimation, never replaced by zero.
    """

    if isinstance(quantile, bool) or not isinstance(quantile, (int, float)):
        raise TypeError("quantile must be numeric")
    if not 0 < float(quantile) <= 1:
        raise ValueError("quantile must be in (0, 1]")

    output: Dict[str, float] = {}
    for raw_name, clean_name in (("QUANTITY", "quantity"), ("SALES_VALUE", "sales_value")):
        if raw_name in transactions.columns:
            source = transactions[raw_name]
        elif clean_name in transactions.columns:
            source = transactions[clean_name]
        else:
            raise ValueError(f"Missing '{raw_name}'/'{clean_name}' for threshold estimation")
        numeric = pd.to_numeric(source, errors="coerce").astype("float64")
        finite = numeric[np.isfinite(numeric)].abs()
        if finite.empty:
            raise ValueError(f"No finite values available for '{clean_name}'")
        threshold = float(finite.quantile(float(quantile), interpolation="higher"))
        output[f"{clean_name}_abs"] = threshold
    return output


def clean_transaction_chunk(
    raw: pd.DataFrame,
    start_row: int,
    outlier_limits: Mapping[str, float],
) -> tuple[pd.DataFrame, dict[str, int]]:
    """Clean one raw transaction chunk without deleting or financially rewriting rows.

    ``start_row`` is the number of source rows processed before this chunk. Therefore
    ``transaction_line_id`` is globally stable and 1-based when chunks are passed in
    source order. Review flags are evidence, not ground-truth correction decisions.
    To retain leading zeroes in source HHMM values, the caller should read
    ``TRANS_TIME`` as pandas ``string`` before passing the chunk.
    """

    if not isinstance(raw, pd.DataFrame):
        raise TypeError("raw must be a pandas DataFrame")
    if not raw.columns.is_unique:
        raise ValueError("raw contains duplicate column names")
    missing_columns = [column for column in RAW_TRANSACTION_COLUMNS if column not in raw.columns]
    if missing_columns:
        raise ValueError("Missing required transaction columns: " + ", ".join(missing_columns))
    if not isinstance(outlier_limits, Mapping):
        raise TypeError("outlier_limits must be a mapping")

    quantity_limit = _absolute_limit(outlier_limits, "quantity")
    sales_limit = _absolute_limit(outlier_limits, "sales_value")
    source = raw.loc[:, list(RAW_TRANSACTION_COLUMNS)].copy().reset_index(drop=True)
    row_count = len(source)
    _validate_start_row(start_row, row_count)

    cleaned = pd.DataFrame(index=source.index)
    cleaned["transaction_line_id"] = np.arange(
        start_row + 1, start_row + row_count + 1, dtype=np.int64
    )

    identifier_invalid_masks = []
    identifier_missing_masks = []
    for raw_name in IDENTIFIER_COLUMNS:
        clean_name = ORIGINAL_RENAME[raw_name]
        values, invalid = _coerce_nullable_integer(source[raw_name])
        cleaned[clean_name] = values
        identifier_invalid_masks.append(invalid)
        identifier_missing_masks.append(source[raw_name].isna())

    day, day_parse_invalid = _coerce_nullable_integer(source["DAY"])
    week_no, week_parse_invalid = _coerce_nullable_integer(source["WEEK_NO"])
    quantity, quantity_invalid = _coerce_nullable_integer(source["QUANTITY"])
    sales_value, sales_invalid = _coerce_nullable_float(source["SALES_VALUE"])
    retail_disc, retail_invalid = _coerce_nullable_float(source["RETAIL_DISC"])
    coupon_disc, coupon_invalid = _coerce_nullable_float(source["COUPON_DISC"])
    coupon_match_disc, coupon_match_invalid = _coerce_nullable_float(
        source["COUPON_MATCH_DISC"]
    )

    cleaned["day"] = day
    cleaned["quantity"] = quantity
    cleaned["sales_value"] = sales_value
    cleaned["retail_disc"] = retail_disc
    # Preserve the lexical HHMM evidence separately from the derived minute count.
    cleaned["trans_time"] = source["TRANS_TIME"].astype("string")
    cleaned["week_no"] = week_no
    cleaned["coupon_disc"] = coupon_disc
    cleaned["coupon_match_disc"] = coupon_match_disc

    raw_time_missing = source["TRANS_TIME"].isna()
    parsed_time, time_parse_invalid = _coerce_nullable_integer(source["TRANS_TIME"])
    time_available = parsed_time.notna()
    hour = parsed_time.floordiv(100)
    minute = parsed_time.mod(100)
    time_range_invalid = (
        time_available
        & (
            parsed_time.lt(0).fillna(False)
            | parsed_time.gt(2359).fillna(False)
            | minute.gt(59).fillna(False)
        )
    )
    time_invalid = ((~raw_time_missing) & (time_parse_invalid | time_range_invalid)).astype(bool)
    valid_time = time_available & ~time_range_invalid & ~time_parse_invalid
    minute_of_day = pd.Series(pd.NA, index=source.index, dtype="Int16")
    minute_of_day.loc[valid_time] = (
        hour.loc[valid_time] * 60 + minute.loc[valid_time]
    ).astype("Int16")
    cleaned["minute_of_day"] = minute_of_day

    discount_frame = cleaned.loc[:, list(DISCOUNT_COLUMNS)]
    discount_evidence = discount_frame.apply(_currency_evidence)
    sales_evidence = _currency_evidence(sales_value)
    cleaned["is_discounted"] = _evidence_any(discount_evidence.ne(0))

    cleaned["quantity_outlier"] = _nullable_flag(
        quantity.abs().gt(quantity_limit), quantity.notna()
    )
    cleaned["sales_value_outlier"] = _nullable_flag(
        sales_value.abs().gt(sales_limit), sales_value.notna()
    )
    cleaned["transaction_time_missing"] = raw_time_missing.astype(bool)
    cleaned["transaction_time_invalid"] = time_invalid

    identifier_missing = pd.concat(identifier_missing_masks, axis=1).any(axis=1)
    identifier_invalid = pd.concat(identifier_invalid_masks, axis=1).any(axis=1)
    cleaned["identifier_missing"] = identifier_missing.astype(bool)
    cleaned["identifier_invalid"] = identifier_invalid.astype(bool)

    cleaned["quantity_missing"] = source["QUANTITY"].isna().astype(bool)
    cleaned["quantity_invalid"] = quantity_invalid.astype(bool)
    cleaned["quantity_negative"] = _nullable_flag(quantity.lt(0), quantity.notna())
    cleaned["quantity_zero"] = _nullable_flag(quantity.eq(0), quantity.notna())

    cleaned["sales_value_missing"] = source["SALES_VALUE"].isna().astype(bool)
    cleaned["sales_value_invalid"] = sales_invalid.astype(bool)
    cleaned["sales_value_negative"] = _nullable_flag(
        sales_evidence.lt(0), sales_value.notna()
    )
    cleaned["sales_value_zero"] = _nullable_flag(
        sales_evidence.eq(0), sales_value.notna()
    )

    discount_source_missing = source.loc[
        :, ["RETAIL_DISC", "COUPON_DISC", "COUPON_MATCH_DISC"]
    ].isna().any(axis=1)
    discount_invalid = pd.concat(
        [retail_invalid, coupon_invalid, coupon_match_invalid], axis=1
    ).any(axis=1)
    cleaned["discount_value_missing"] = discount_source_missing.astype(bool)
    cleaned["discount_value_invalid"] = discount_invalid.astype(bool)
    cleaned["discount_sign_unusual"] = _evidence_any(discount_evidence.gt(0))

    discount_magnitude = discount_evidence.abs().sum(
        axis=1, min_count=len(DISCOUNT_COLUMNS)
    )
    discount_comparison_available = discount_frame.notna().all(axis=1) & sales_value.notna()
    cleaned["discount_magnitude_exceeds_sales"] = _nullable_flag(
        discount_magnitude.gt(sales_evidence.abs()), discount_comparison_available
    )

    positive_discount_rounded_to_zero = (
        discount_frame.gt(0) & discount_evidence.eq(0)
    ).fillna(False).any(axis=1)

    day_missing = source["DAY"].isna()
    week_missing = source["WEEK_NO"].isna()
    day_out_of_range = day.notna() & (
        day.lt(OBSERVED_DAY_RANGE[0]).fillna(False)
        | day.gt(OBSERVED_DAY_RANGE[1]).fillna(False)
    )
    week_out_of_range = week_no.notna() & (
        week_no.lt(OBSERVED_WEEK_RANGE[0]).fillna(False)
        | week_no.gt(OBSERVED_WEEK_RANGE[1]).fillna(False)
    )
    day_invalid = ((~day_missing) & (day_parse_invalid | day_out_of_range)).astype(bool)
    week_invalid = ((~week_missing) & (week_parse_invalid | week_out_of_range)).astype(bool)
    cleaned["relative_day_missing"] = day_missing.astype(bool)
    cleaned["relative_day_invalid"] = day_invalid
    cleaned["relative_week_missing"] = week_missing.astype(bool)
    cleaned["relative_week_invalid"] = week_invalid

    valid_relative_pair = day.notna() & week_no.notna() & ~day_invalid & ~week_invalid
    expected_week = day.add(1).floordiv(7).add(1)
    cleaned["day_week_inconsistent"] = _nullable_flag(
        expected_week.ne(week_no), valid_relative_pair
    )

    sign_pair_available = quantity.notna() & sales_value.notna()
    sign_mismatch = (
        (quantity.lt(0) & sales_evidence.ge(0))
        | (quantity.gt(0) & sales_evidence.le(0))
        | (quantity.eq(0) & sales_evidence.ne(0))
    )
    cleaned["quantity_sales_sign_mismatch"] = _nullable_flag(
        sign_mismatch, sign_pair_available
    )

    review_columns: Sequence[str] = (
        "quantity_outlier",
        "sales_value_outlier",
        "transaction_time_missing",
        "transaction_time_invalid",
        "identifier_missing",
        "identifier_invalid",
        "quantity_missing",
        "quantity_invalid",
        "quantity_negative",
        "quantity_zero",
        "sales_value_missing",
        "sales_value_invalid",
        "sales_value_negative",
        "sales_value_zero",
        "discount_value_missing",
        "discount_value_invalid",
        "discount_sign_unusual",
        "discount_magnitude_exceeds_sales",
        "relative_day_missing",
        "relative_day_invalid",
        "relative_week_missing",
        "relative_week_invalid",
        "day_week_inconsistent",
        "quantity_sales_sign_mismatch",
    )
    cleaned["review_required"] = (
        cleaned.loc[:, list(review_columns)].fillna(False).astype(bool).any(axis=1)
    )

    # Stable, explicit column order for reproducible Arrow/Parquet schemas.
    original_clean_names = [ORIGINAL_RENAME[column] for column in RAW_TRANSACTION_COLUMNS]
    derived_names = [
        "minute_of_day",
        "is_discounted",
        "quantity_outlier",
        "sales_value_outlier",
        *review_columns[2:],
        "review_required",
    ]
    cleaned = cleaned.loc[
        :, ["transaction_line_id", *original_clean_names, *derived_names]
    ]

    audit = {
        "source_rows": row_count,
        "output_rows": len(cleaned),
        "rows_removed": row_count - len(cleaned),
        "missing_hhmm_rows": int(cleaned["transaction_time_missing"].sum()),
        "invalid_hhmm_rows": int(cleaned["transaction_time_invalid"].sum()),
        "identifier_missing_rows": int(cleaned["identifier_missing"].sum()),
        "identifier_invalid_rows": int(cleaned["identifier_invalid"].sum()),
        "quantity_missing_rows": int(cleaned["quantity_missing"].sum()),
        "quantity_invalid_rows": int(cleaned["quantity_invalid"].sum()),
        "negative_quantity_rows": _true_count(cleaned["quantity_negative"]),
        "zero_quantity_rows": _true_count(cleaned["quantity_zero"]),
        "negative_sales_value_rows": _true_count(cleaned["sales_value_negative"]),
        "zero_sales_value_rows": _true_count(cleaned["sales_value_zero"]),
        "quantity_outlier_rows": _true_count(cleaned["quantity_outlier"]),
        "sales_value_outlier_rows": _true_count(cleaned["sales_value_outlier"]),
        "discounted_rows": _true_count(cleaned["is_discounted"]),
        "discount_status_unknown_rows": int(cleaned["is_discounted"].isna().sum()),
        "discount_missing_rows": int(cleaned["discount_value_missing"].sum()),
        "discount_invalid_rows": int(cleaned["discount_value_invalid"].sum()),
        "unusual_discount_sign_rows": _true_count(cleaned["discount_sign_unusual"]),
        "positive_discount_rounded_to_zero_rows": int(
            positive_discount_rounded_to_zero.sum()
        ),
        "discount_magnitude_exceeds_sales_rows": _true_count(
            cleaned["discount_magnitude_exceeds_sales"]
        ),
        "relative_day_missing_rows": int(cleaned["relative_day_missing"].sum()),
        "relative_day_invalid_rows": int(cleaned["relative_day_invalid"].sum()),
        "relative_week_missing_rows": int(cleaned["relative_week_missing"].sum()),
        "relative_week_invalid_rows": int(cleaned["relative_week_invalid"].sum()),
        "day_week_inconsistent_rows": _true_count(cleaned["day_week_inconsistent"]),
        "quantity_sales_sign_mismatch_rows": _true_count(
            cleaned["quantity_sales_sign_mismatch"]
        ),
        "review_required_rows": int(cleaned["review_required"].sum()),
    }
    return cleaned, audit


__all__ = [
    "RAW_TRANSACTION_COLUMNS",
    "OBSERVED_DAY_RANGE",
    "OBSERVED_WEEK_RANGE",
    "clean_transaction_chunk",
    "estimate_outlier_limits",
]
