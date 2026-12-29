"""Tests for conservative reference-table cleaning."""

from __future__ import annotations

import pandas as pd
import pytest

from src.clean_reference import EXPECTED_RAW_COLUMNS, TABLE_SCHEMAS, clean_reference_chunk


def _one_row_frame(table: str) -> pd.DataFrame:
    values = {
        "DESCRIPTION": " TypeA ",
        "CAMPAIGN": 1,
        "START_DAY": 10,
        "END_DAY": 20,
        "household_key": 100,
        "PRODUCT_ID": 200,
        "STORE_ID": 300,
        "WEEK_NO": 4,
        "display": "0",
        "mailer": "A",
        "COUPON_UPC": 400,
        "DAY": 12,
        "AGE_DESC": "25-34",
        "MARITAL_STATUS_CODE": "U",
        "INCOME_DESC": "50-74K",
        "HOMEOWNER_DESC": "Unknown",
        "HH_COMP_DESC": "Unknown",
        "HOUSEHOLD_SIZE_DESC": "2",
        "KID_CATEGORY_DESC": "None/Unknown",
        "MANUFACTURER": 500,
        "DEPARTMENT": "GROCERY",
        "BRAND": "National",
        "COMMODITY_DESC": "SOFT DRINKS",
        "SUB_COMMODITY_DESC": "CARBONATED",
        "CURR_SIZE_OF_PRODUCT": "12 OZ",
    }
    return pd.DataFrame([{name: values[name] for name in EXPECTED_RAW_COLUMNS[table]}])


@pytest.mark.parametrize("table", sorted(EXPECTED_RAW_COLUMNS))
def test_actual_source_header_shapes_produce_stable_snake_case_schema(table: str) -> None:
    raw = _one_row_frame(table)

    cleaned, stats = clean_reference_chunk(table, raw, start_row=0)

    expected_columns = [spec.clean_name for spec in TABLE_SCHEMAS[table]]
    if table in {"causal_data", "coupon"}:
        expected_columns.insert(0, "source_row_id")
    assert cleaned.columns.tolist() == expected_columns
    expected_dtypes = {
        spec.clean_name: spec.dtype for spec in TABLE_SCHEMAS[table]
    }
    if table in {"causal_data", "coupon"}:
        expected_dtypes = {"source_row_id": "Int64", **expected_dtypes}
    assert {column: str(dtype) for column, dtype in cleaned.dtypes.items()} == expected_dtypes
    for spec in TABLE_SCHEMAS[table]:
        if spec.dtype == "string":
            dtype = cleaned.dtypes[spec.clean_name]
            assert isinstance(dtype, pd.StringDtype)
            assert dtype.storage == "pyarrow"
    assert stats["input_rows"] == 1
    assert stats["output_rows"] == 1


def test_product_cleaning_trims_conservative_placeholders_and_preserves_raw() -> None:
    raw = pd.DataFrame(
        {
            "PRODUCT_ID": [" 1 ", "bad", "3"],
            "MANUFACTURER": [10, 11.5, 12],
            "DEPARTMENT": [" GROCERY ", "   ", "Unknown"],
            "BRAND": ["National", "N/A", " Private "],
            "COMMODITY_DESC": ["SOFT DRINKS", "NULL", "None/Unknown"],
            "SUB_COMMODITY_DESC": [" CARBONATED ", "SODA", "NA"],
            "CURR_SIZE_OF_PRODUCT": ["12 OZ", None, " 2 LTR "],
        }
    )
    before = raw.copy(deep=True)

    cleaned, stats = clean_reference_chunk("product", raw, start_row=0)

    pd.testing.assert_frame_equal(raw, before)
    assert cleaned["product_id"].tolist() == [1, pd.NA, 3]
    assert cleaned["manufacturer"].tolist() == [10, pd.NA, 12]
    assert cleaned["department"].tolist() == ["GROCERY", pd.NA, "Unknown"]
    assert cleaned["brand"].tolist() == ["National", pd.NA, "Private"]
    assert cleaned["commodity_desc"].tolist() == [
        "SOFT DRINKS",
        pd.NA,
        "None/Unknown",
    ]
    assert cleaned["sub_commodity_desc"].tolist() == ["CARBONATED", "SODA", pd.NA]
    assert cleaned["curr_size_of_product"].tolist() == ["12 OZ", pd.NA, "2 LTR"]
    assert stats["whitespace_values_trimmed"] == 6
    assert stats["placeholder_values_to_missing"] == 4
    assert stats["invalid_integer_values_to_missing"] == 2
    assert stats["input_missing_values"] == 1
    assert stats["output_missing_values"] == 7


def test_coupon_removes_only_complete_mappings_and_keeps_source_lineage() -> None:
    raw = pd.DataFrame(
        {
            "COUPON_UPC": [1, 1, 1, 1],
            "PRODUCT_ID": [10, 10, 11, 12],
            "CAMPAIGN": [2, 2, 2, 3],
        }
    )

    cleaned, stats = clean_reference_chunk("coupon", raw, start_row=5)

    assert cleaned.to_dict(orient="records") == [
        {"source_row_id": 6, "coupon_upc": 1, "product_id": 10, "campaign": 2},
        {"source_row_id": 8, "coupon_upc": 1, "product_id": 11, "campaign": 2},
        {"source_row_id": 9, "coupon_upc": 1, "product_id": 12, "campaign": 3},
    ]
    assert stats["exact_duplicates_removed"] == 1
    assert stats["source_row_ids_added"] == 4
    assert stats["input_rows"] == 4
    assert stats["output_rows"] == 3


def test_causal_conflicts_and_duplicates_are_all_retained_across_chunks() -> None:
    first_raw = pd.DataFrame(
        {
            "PRODUCT_ID": [1, 1, 1],
            "STORE_ID": [2, 2, 2],
            "WEEK_NO": [3, 3, 3],
            "display": ["0", "1", "1"],
            "mailer": ["A", "C", "C"],
        }
    )
    second_raw = pd.DataFrame(
        {
            "PRODUCT_ID": pd.Series([1, 4], dtype="Int64"),
            "STORE_ID": pd.Series([2, 5], dtype="Int64"),
            "WEEK_NO": pd.Series([3, 6], dtype="Int64"),
            "display": pd.Series([pd.NA, " 9 "], dtype="string"),
            "mailer": pd.Series(["X", pd.NA], dtype="string"),
        }
    )

    first, first_stats = clean_reference_chunk("causal_data", first_raw, start_row=0)
    second, second_stats = clean_reference_chunk("causal_data", second_raw, start_row=3)

    assert len(first) == 3
    assert first["source_row_id"].tolist() == [1, 2, 3]
    assert first[["display", "mailer"]].to_dict(orient="records") == [
        {"display": "0", "mailer": "A"},
        {"display": "1", "mailer": "C"},
        {"display": "1", "mailer": "C"},
    ]
    assert second["source_row_id"].tolist() == [4, 5]
    assert first.dtypes.astype(str).to_dict() == second.dtypes.astype(str).to_dict()
    assert first_stats["causal_rows_retained"] == 3
    assert second_stats["causal_rows_retained"] == 2
    assert first_stats["exact_duplicates_removed"] == 0


def test_invalid_inputs_fail_before_cleaning() -> None:
    with pytest.raises(ValueError, match="transaction pipeline"):
        clean_reference_chunk("transaction_data", pd.DataFrame(), 0)
    with pytest.raises(ValueError, match="Unsupported reference table"):
        clean_reference_chunk("not_a_table", pd.DataFrame(), 0)
    with pytest.raises(ValueError, match="Unexpected columns"):
        clean_reference_chunk("product", pd.DataFrame({"PRODUCT_ID": [1]}), 0)
    with pytest.raises(ValueError, match="non-negative"):
        clean_reference_chunk("product", _one_row_frame("product"), -1)
    with pytest.raises(TypeError, match="non-negative integer"):
        clean_reference_chunk("product", _one_row_frame("product"), True)


def test_coupon_deduplication_does_not_merge_different_invalid_source_values() -> None:
    raw = pd.DataFrame(
        {
            "COUPON_UPC": ["bad-a", "bad-b", "bad-a"],
            "PRODUCT_ID": [10, 10, 10],
            "CAMPAIGN": [2, 2, 2],
        }
    )

    cleaned, stats = clean_reference_chunk("coupon", raw, start_row=0)

    assert cleaned["source_row_id"].tolist() == [1, 2]
    assert cleaned["coupon_upc"].isna().all()
    assert stats["invalid_integer_values_to_missing"] == 3
    assert stats["exact_duplicates_removed"] == 1


def test_integer_overflow_and_fractional_values_become_missing() -> None:
    raw = _one_row_frame("campaign_desc")
    raw["CAMPAIGN"] = pd.Series([str(2**63)], dtype="object")
    raw["START_DAY"] = pd.Series(["10.5"], dtype="object")

    cleaned, stats = clean_reference_chunk("campaign_desc", raw, start_row=0)

    assert pd.isna(cleaned.loc[0, "campaign"])
    assert pd.isna(cleaned.loc[0, "start_day"])
    assert stats["invalid_integer_values_to_missing"] == 2
