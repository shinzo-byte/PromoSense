"""Offline integration checks for the Phase 2 file pipeline."""

from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq
import pytest

from src.preprocessing import clean_dataset, source_checksums


def write_source(root: Path) -> None:
    tables = {
        "campaign_desc": "DESCRIPTION,CAMPAIGN,START_DAY,END_DAY\nTypeA,1,1,7\n",
        "campaign_table": "DESCRIPTION,household_key,CAMPAIGN\nTypeA,1,1\n",
        "causal_data": "PRODUCT_ID,STORE_ID,WEEK_NO,display,mailer\n5,1,1,0,0\n5,1,1,1,A\n",
        "coupon": "COUPON_UPC,PRODUCT_ID,CAMPAIGN\n1000,5,1\n1000,5,1\n",
        "coupon_redempt": "household_key,DAY,COUPON_UPC,CAMPAIGN\n1,4,1000,1\n",
        "hh_demographic": (
            "AGE_DESC,MARITAL_STATUS_CODE,INCOME_DESC,HOMEOWNER_DESC,HH_COMP_DESC,"
            "HOUSEHOLD_SIZE_DESC,KID_CATEGORY_DESC,household_key\n"
            "35-44,A,35-49K,Homeowner,2 Adults No Kids,2,None/Unknown,1\n"
        ),
        "product": (
            "PRODUCT_ID,MANUFACTURER,DEPARTMENT,BRAND,COMMODITY_DESC,"
            "SUB_COMMODITY_DESC,CURR_SIZE_OF_PRODUCT\n5,1,GROCERY,National,TEA,BLACK,  \n"
        ),
        "transaction_data": (
            "household_key,BASKET_ID,DAY,PRODUCT_ID,QUANTITY,SALES_VALUE,STORE_ID,"
            "RETAIL_DISC,TRANS_TIME,WEEK_NO,COUPON_DISC,COUPON_MATCH_DISC\n"
            "1,30000000001,1,5,1,2.99,1,-0.5,845,1,0,0\n"
            "1,30000000002,2,5,-1,-2.99,1,0,905,1,0,0\n"
            "2,30000000003,3,5,1,1.99,1,-1,1130,1,0,0\n"
        ),
    }
    root.mkdir()
    for name, text in tables.items():
        (root / f"{name}.csv").write_text(text, encoding="utf-8")


def test_snapshot_preserves_inputs_and_writes_both_formats(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    processed = tmp_path / "clean"
    write_source(raw)
    checksums = source_checksums(raw)

    audit = clean_dataset(raw, processed, chunk_size=1, expected_checksums=checksums)

    assert source_checksums(raw) == checksums
    assert len(list(processed.glob("*.parquet"))) == 8
    assert len(list(processed.glob("*.csv"))) == 8
    assert pq.ParquetFile(processed / "causal_data.parquet").metadata.num_rows == 2
    assert pq.ParquetFile(processed / "coupon.parquet").metadata.num_rows == 1
    transactions = pd.read_parquet(processed / "transaction_data.parquet")
    assert list(transactions["transaction_line_id"]) == [1, 2, 3]
    assert transactions["sales_value"].sum() == pytest.approx(1.99)
    assert transactions["quantity"].sum() == 1
    csv = pd.read_csv(processed / "transaction_data.csv")
    assert csv["basket_id"].tolist() == transactions["basket_id"].tolist()
    tran_audit = next(item for item in audit["tables"] if item["table"] == "transaction_data")
    assert tran_audit["relationships"]["lines_without_household_demographics"] == 1
    assert tran_audit["relationships"]["product_not_in_master"] == 0
    assert tran_audit["reconciled_totals"]["sales_value"] == pytest.approx(1.99)

    with pytest.raises(FileExistsError, match="Choose a new output directory"):
        clean_dataset(raw, processed)


def test_refuse_to_write_into_source_or_accept_changed_bytes(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    write_source(raw)
    with pytest.raises(ValueError, match="must be separate"):
        clean_dataset(raw, raw / "clean")
    expected = source_checksums(raw)
    with (raw / "coupon.csv").open("a") as handle:
        handle.write("1001,5,1\n")
    output = tmp_path / "clean"
    with pytest.raises(ValueError, match="differ from the verified"):
        clean_dataset(raw, output, expected_checksums=expected)
    assert not output.exists()
