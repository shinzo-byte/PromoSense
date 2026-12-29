#!/usr/bin/env python3
"""Load the Phase 2 exports into a dedicated MySQL database."""

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.database import mysql_engine
from src.utils import atomic_write_json

TABLES = {
    "product": "dim_product",
    "hh_demographic": "household_demographics",
    "campaign_desc": "dim_campaign",
    "campaign_table": "bridge_household_campaign",
    "coupon": "bridge_coupon_product",
    "coupon_redempt": "fact_coupon_redemption",
    "transaction_data": "stg_transaction",
    "causal_data": "stg_promotion_state",
}
TRANSACTION_FIELDS = (
    "transaction_line_id household_key basket_id day product_id quantity sales_value "
    "store_id retail_disc trans_time week_no coupon_disc coupon_match_disc "
    "minute_of_day is_discounted review_required"
).split()


def sql_file(connection, name):
    # The project SQL scripts here contain simple statements and line comments.
    lines = (ROOT / "sql" / name).read_text().splitlines()
    text = "\n".join(line for line in lines if not line.lstrip().startswith("--"))
    for statement in text.split(";"):
        if statement.strip():
            connection.exec_driver_sql(statement)


def stage_csv(connection, table, source, expected):
    existing = connection.exec_driver_sql(f"SELECT COUNT(*) FROM {table}").scalar_one()
    if existing == expected:
        return existing
    if existing:
        raise ValueError(f"{table} has {existing} rows already. Expected {expected} or an empty table.")
    with source.open(newline="", encoding="utf-8") as handle:
        columns = next(csv.reader(handle))
    if len(set(columns)) != len(columns) or any(
        not column.replace("_", "").isalnum() or not column.isascii() for column in columns
    ):
        raise ValueError(f"Invalid CSV header for {table}")
    targets = TRANSACTION_FIELDS if table == "stg_transaction" else columns
    database_columns = {row[0] for row in connection.exec_driver_sql(f"SHOW COLUMNS FROM {table}")}
    if set(targets) != database_columns or not set(targets).issubset(columns):
        raise ValueError(f"Source header and schema differ for {table}")
    variables = ", ".join(f"@raw_{column}" for column in columns)
    assignments = []
    for column in targets:
        value = f"NULLIF(@raw_{column}, '')"
        if column in {"is_discounted", "review_required"}:
            value = f"CASE LOWER(@raw_{column}) WHEN 'true' THEN 1 WHEN 'false' THEN 0 END"
        # Round the textual source value at the ledger's cent resolution.
        if column in {"sales_value", "retail_disc", "coupon_disc", "coupon_match_disc"}:
            value = f"ROUND(CAST({value} AS DECIMAL(30,15)), 2)"
        assignments.append(f"`{column}` = {value}")
    result = connection.exec_driver_sql(
        f"""LOAD DATA LOCAL INFILE %s INTO TABLE {table}
        CHARACTER SET utf8mb4 FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
        ESCAPED BY '"' LINES TERMINATED BY '\\n' IGNORE 1 LINES
        ({variables}) SET {", ".join(assignments)}""",
        (str(source.resolve()),),
    )
    affected = result.rowcount
    warnings = connection.exec_driver_sql("SHOW COUNT(*) WARNINGS").scalar_one()
    if affected != expected or warnings:
        raise RuntimeError(f"{table}: inserted {affected}/{expected} rows with {warnings} warnings")
    return affected


def load(snapshot, *, include_causal=True, stage_only=False):
    items = json.loads((snapshot / "quality_audit.json").read_text())["tables"]
    expected = {row["table"]: row["cleaned_rows"] for row in items}
    engine = mysql_engine(None, local_infile=True)
    # Every load uses a connection to the configured MySQL server.
    with engine.begin() as connection:
        sql_file(connection, "01_create_database.sql")
        sql_file(connection, "02_create_tables.sql")
    counts = {}
    for name, table in TABLES.items():
        if name == "causal_data" and not include_causal:
            continue
        with engine.begin() as connection:
            connection.exec_driver_sql("USE promosense")
            counts[table] = stage_csv(connection, table, snapshot / f"{name}.csv", expected[name])
        print(f"{table}: {counts[table]:,} verified rows", flush=True)
    if stage_only:
        return counts
    with engine.begin() as connection:
        sql_file(connection, "03_import_data.sql")
        sql_file(connection, "13_materialize_weekly.sql")
        sql_file(connection, "11_powerbi_views.sql")
        rows = connection.exec_driver_sql("""
            SELECT COUNT(*) AS line_count, SUM(sales_value) AS recorded_sales
            FROM fact_transaction
        """).mappings().one()
        if rows["line_count"] != expected["transaction_data"]:
            raise RuntimeError("Loaded fact count does not match the cleaned snapshot")
        expected_revenue = next(row for row in items if row["table"] == "transaction_data")
        if abs(float(rows["recorded_sales"]) - expected_revenue["reconciled_totals"]["sales_value"]) > 0.01:
            raise RuntimeError("MySQL recorded sales do not reconcile with the Phase 2 snapshot")
        return {"rows": counts, "transaction_lines": rows["line_count"], "recorded_sales": str(rows["recorded_sales"])}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, default=ROOT / "data" / "processed" / "phase2")
    parser.add_argument("--skip-causal", action="store_true")
    parser.add_argument("--stage-only", action="store_true")
    args = parser.parse_args()
    report = load(args.snapshot, include_causal=not args.skip_causal, stage_only=args.stage_only)
    if not args.stage_only:
        atomic_write_json(ROOT / "reports" / "mysql_load_summary.json", report)
    print(report)
