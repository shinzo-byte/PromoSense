"""Targeted tests for lossless transaction-chunk cleaning."""

from __future__ import annotations

from typing import Any, Dict, List, Mapping

import pandas as pd
import pyarrow as pa
import pytest

from src.clean_transactions import (
    RAW_TRANSACTION_COLUMNS,
    clean_transaction_chunk,
    estimate_outlier_limits,
)


def _row(**overrides: Any) -> Dict[str, Any]:
    row: Dict[str, Any] = {
        "household_key": 10,
        "BASKET_ID": 26_984_851_472,
        "DAY": 1,
        "PRODUCT_ID": 1_004_906,
        "QUANTITY": 1,
        "SALES_VALUE": 1.39,
        "STORE_ID": 364,
        "RETAIL_DISC": 0.0,
        "TRANS_TIME": "0946",
        "WEEK_NO": 1,
        "COUPON_DISC": 0.0,
        "COUPON_MATCH_DISC": 0.0,
    }
    row.update(overrides)
    return row


def _raw(rows: List[Dict[str, Any]]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=list(RAW_TRANSACTION_COLUMNS))


LIMITS = {"quantity_abs": 10, "sales_value_abs": 100.0}


def test_cleaner_retains_rows_values_and_global_line_ids() -> None:
    raw = _raw(
        [
            _row(),
            _row(
                household_key=11,
                BASKET_ID=26_984_851_999,
                QUANTITY=-2,
                SALES_VALUE=-3.50,
                RETAIL_DISC=-0.60,
                TRANS_TIME=1631,
            ),
        ]
    )
    raw.index = [90, 91]

    cleaned, audit = clean_transaction_chunk(raw, start_row=8, outlier_limits=LIMITS)

    assert len(cleaned) == len(raw)
    assert cleaned["transaction_line_id"].tolist() == [9, 10]
    assert cleaned["basket_id"].tolist() == [26_984_851_472, 26_984_851_999]
    assert cleaned["sales_value"].tolist() == [1.39, -3.5]
    assert cleaned["retail_disc"].tolist() == [0.0, -0.6]
    assert cleaned["minute_of_day"].tolist() == [9 * 60 + 46, 16 * 60 + 31]
    assert cleaned["trans_time"].tolist() == ["0946", "1631"]
    assert cleaned["is_discounted"].tolist() == [False, True]
    assert cleaned["quantity_negative"].tolist() == [False, True]
    assert cleaned["sales_value_negative"].tolist() == [False, True]
    assert cleaned["quantity_sales_sign_mismatch"].tolist() == [False, False]
    assert audit["source_rows"] == audit["output_rows"] == 2
    assert audit["rows_removed"] == 0
    assert audit["negative_quantity_rows"] == 1
    assert audit["negative_sales_value_rows"] == 1
    assert audit["discounted_rows"] == 1


def test_hhmm_parsing_keeps_midnight_missing_and_invalid_distinct() -> None:
    raw = _raw(
        [
            _row(TRANS_TIME=0),
            _row(TRANS_TIME=None),
            _row(TRANS_TIME=2360),
            _row(TRANS_TIME="1260"),
            _row(TRANS_TIME="abc"),
            _row(TRANS_TIME=2359),
        ]
    )

    cleaned, audit = clean_transaction_chunk(raw, start_row=0, outlier_limits=LIMITS)

    assert cleaned["minute_of_day"].tolist() == [0, pd.NA, pd.NA, pd.NA, pd.NA, 1439]
    assert cleaned["transaction_time_missing"].tolist() == [False, True, False, False, False, False]
    assert cleaned["transaction_time_invalid"].tolist() == [False, False, True, True, True, False]
    assert cleaned.loc[0, "trans_time"] == "0"
    assert pd.isna(cleaned.loc[1, "trans_time"])
    assert audit["missing_hhmm_rows"] == 1
    assert audit["invalid_hhmm_rows"] == 3


def test_absolute_outlier_flags_are_strict_and_nullable() -> None:
    raw = _raw(
        [
            _row(QUANTITY=10, SALES_VALUE=100.0),
            _row(QUANTITY=-11, SALES_VALUE=-100.01),
            _row(QUANTITY=None, SALES_VALUE=None),
        ]
    )

    cleaned, audit = clean_transaction_chunk(raw, start_row=0, outlier_limits=LIMITS)

    assert cleaned["quantity_outlier"].tolist() == [False, True, pd.NA]
    assert cleaned["sales_value_outlier"].tolist() == [False, True, pd.NA]
    assert audit["quantity_outlier_rows"] == 1
    assert audit["sales_value_outlier_rows"] == 1
    assert audit["quantity_missing_rows"] == 1


def test_discount_evidence_is_three_valued_and_never_recalculates_sales() -> None:
    raw = _raw(
        [
            _row(SALES_VALUE=5.00, RETAIL_DISC=0, COUPON_DISC=0, COUPON_MATCH_DISC=0),
            _row(SALES_VALUE=5.00, RETAIL_DISC=-2, COUPON_DISC=0, COUPON_MATCH_DISC=0),
            _row(SALES_VALUE=5.00, RETAIL_DISC=None, COUPON_DISC=0, COUPON_MATCH_DISC=0),
            _row(SALES_VALUE=1.00, RETAIL_DISC=2, COUPON_DISC=0, COUPON_MATCH_DISC=0),
        ]
    )

    cleaned, audit = clean_transaction_chunk(raw, start_row=0, outlier_limits=LIMITS)

    assert cleaned["sales_value"].tolist() == [5.0, 5.0, 5.0, 1.0]
    assert cleaned["is_discounted"].tolist() == [False, True, pd.NA, True]
    assert cleaned["discount_sign_unusual"].tolist() == [False, False, pd.NA, True]
    assert cleaned["discount_magnitude_exceeds_sales"].tolist() == [False, False, pd.NA, True]
    assert audit["discount_status_unknown_rows"] == 1
    assert audit["unusual_discount_sign_rows"] == 1
    assert audit["discount_magnitude_exceeds_sales_rows"] == 1


def test_subcent_positive_discount_residue_is_not_business_discount_evidence() -> None:
    raw = _raw(
        [
            _row(
                SALES_VALUE=-0.004,
                RETAIL_DISC=0.0000000001,
                COUPON_DISC=0.0,
                COUPON_MATCH_DISC=0.0,
            ),
            _row(
                SALES_VALUE=1.00,
                RETAIL_DISC=0.006,
                COUPON_DISC=0.0,
                COUPON_MATCH_DISC=0.0,
            ),
        ]
    )

    cleaned, audit = clean_transaction_chunk(raw, start_row=0, outlier_limits=LIMITS)

    # Stored Float64 evidence remains exact for reconciliation.
    assert cleaned["sales_value"].tolist() == [-0.004, 1.0]
    assert cleaned["retail_disc"].tolist() == [0.0000000001, 0.006]
    # Business flags use cent-rounded evidence: residue is zero; 0.006 is one cent.
    assert cleaned["is_discounted"].tolist() == [False, True]
    assert cleaned["discount_sign_unusual"].tolist() == [False, True]
    assert cleaned["sales_value_negative"].tolist() == [False, False]
    assert cleaned["sales_value_zero"].tolist() == [True, False]
    assert cleaned["quantity_sales_sign_mismatch"].tolist() == [True, False]
    assert audit["positive_discount_rounded_to_zero_rows"] == 1
    assert audit["unusual_discount_sign_rows"] == 1


def test_relative_indexes_are_preserved_and_source_week_rule_is_checked() -> None:
    raw = _raw(
        [
            _row(DAY=1, WEEK_NO=1),
            _row(DAY=6, WEEK_NO=2),
            _row(DAY=6, WEEK_NO=1),
            _row(DAY=0, WEEK_NO=1),
            _row(DAY=None, WEEK_NO=None),
            _row(DAY=712, WEEK_NO=103),
        ]
    )

    cleaned, audit = clean_transaction_chunk(raw, start_row=0, outlier_limits=LIMITS)

    assert cleaned["day"].tolist() == [1, 6, 6, 0, pd.NA, 712]
    assert cleaned["week_no"].tolist() == [1, 2, 1, 1, pd.NA, 103]
    assert cleaned["day_week_inconsistent"].tolist() == [False, False, True, pd.NA, pd.NA, pd.NA]
    assert cleaned["relative_day_invalid"].tolist() == [False, False, False, True, False, True]
    assert cleaned["relative_week_invalid"].tolist() == [False, False, False, False, False, True]
    assert audit["day_week_inconsistent_rows"] == 1
    assert audit["relative_day_missing_rows"] == 1
    assert audit["relative_day_invalid_rows"] == 2
    assert audit["relative_week_missing_rows"] == 1
    assert audit["relative_week_invalid_rows"] == 1


def test_parse_failures_become_nullable_values_and_review_evidence() -> None:
    raw = _raw(
        [
            _row(
                household_key="not-an-id",
                QUANTITY="1.5",
                SALES_VALUE="bad",
                RETAIL_DISC="bad",
            )
        ]
    )

    cleaned, audit = clean_transaction_chunk(raw, start_row=0, outlier_limits=LIMITS)

    assert pd.isna(cleaned.loc[0, "household_key"])
    assert pd.isna(cleaned.loc[0, "quantity"])
    assert pd.isna(cleaned.loc[0, "sales_value"])
    assert cleaned.loc[0, "identifier_invalid"]
    assert cleaned.loc[0, "quantity_invalid"]
    assert cleaned.loc[0, "sales_value_invalid"]
    assert cleaned.loc[0, "discount_value_invalid"]
    assert cleaned.loc[0, "review_required"]
    assert audit["identifier_invalid_rows"] == 1
    assert audit["quantity_invalid_rows"] == 1
    assert audit["discount_invalid_rows"] == 1


def test_output_has_stable_arrow_friendly_schema() -> None:
    raw = _raw([_row(), _row(SALES_VALUE=None, TRANS_TIME=None)])

    cleaned, _ = clean_transaction_chunk(raw, start_row=0, outlier_limits=LIMITS)
    arrow = pa.Table.from_pandas(cleaned, preserve_index=False)

    assert str(cleaned["transaction_line_id"].dtype) == "int64"
    assert str(cleaned["basket_id"].dtype) == "Int64"
    assert str(cleaned["quantity"].dtype) == "Int64"
    assert str(cleaned["sales_value"].dtype) == "Float64"
    assert str(cleaned["trans_time"].dtype).startswith("string")
    assert str(cleaned["minute_of_day"].dtype) == "Int16"
    assert str(cleaned["is_discounted"].dtype) == "boolean"
    assert arrow.schema.field("transaction_line_id").type == pa.int64()
    assert arrow.schema.field("basket_id").type == pa.int64()
    assert arrow.schema.field("sales_value").type == pa.float64()
    assert arrow.schema.field("minute_of_day").type == pa.int16()


def test_estimated_thresholds_use_absolute_higher_quantiles() -> None:
    raw = pd.DataFrame(
        {
            "QUANTITY": [-100, 1, 2, None],
            "SALES_VALUE": [-50.0, 1.0, 2.0, float("inf")],
        }
    )

    limits = estimate_outlier_limits(raw, quantile=0.5)

    assert limits == {"quantity_abs": 2.0, "sales_value_abs": 2.0}


@pytest.mark.parametrize(
    ("start_row", "limits", "error"),
    [
        (-1, LIMITS, ValueError),
        (True, LIMITS, TypeError),
        (0, {"quantity_abs": -1, "sales_value_abs": 5}, ValueError),
        (0, {"quantity_abs": 1}, KeyError),
        (
            0,
            {"quantity_abs": 1, "quantity": 2, "sales_value_abs": 5},
            ValueError,
        ),
    ],
)
def test_invalid_controls_fail_loudly(
    start_row: int, limits: Mapping[str, float], error: type[Exception]
) -> None:
    with pytest.raises(error):
        clean_transaction_chunk(_raw([_row()]), start_row=start_row, outlier_limits=limits)


def test_missing_required_column_fails_loudly() -> None:
    raw = _raw([_row()]).drop(columns="WEEK_NO")
    with pytest.raises(ValueError, match="WEEK_NO"):
        clean_transaction_chunk(raw, start_row=0, outlier_limits=LIMITS)


def test_empty_chunk_keeps_the_same_schema_and_zero_audit_counts() -> None:
    empty = _raw([])

    cleaned, audit = clean_transaction_chunk(empty, start_row=50, outlier_limits=LIMITS)

    assert cleaned.empty
    assert len(cleaned.columns) == 40
    assert str(cleaned["transaction_line_id"].dtype) == "int64"
    assert str(cleaned["minute_of_day"].dtype) == "Int16"
    assert audit["source_rows"] == 0
    assert audit["output_rows"] == 0
    assert audit["rows_removed"] == 0
    assert all(value == 0 for value in audit.values())
