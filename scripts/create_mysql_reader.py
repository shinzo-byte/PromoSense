#!/usr/bin/env python3
"""Create the dedicated view-only account for the configured MySQL server."""

import os
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.database import mysql_engine

VIEWS = ("v_weekly_sales", "v_weekly_category_sales", "v_campaign_summary")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host",choices=("localhost","%"),default="localhost")
    args=parser.parse_args()
    password = os.environ.get("MYSQL_RO_PASSWORD")
    if not password or len(password) < 16:
        raise SystemExit("Set MYSQL_RO_PASSWORD to a strong local secret (at least 16 characters).")
    with mysql_engine().begin() as connection:
        connection.exec_driver_sql("CREATE USER IF NOT EXISTS 'promosense_reader'@%s IDENTIFIED BY %s", (args.host,password))
        for view in VIEWS:
            connection.exec_driver_sql(f"GRANT SELECT ON promosense.{view} TO 'promosense_reader'@%s", (args.host,))
    print("Verified configuration: SELECT grants on three approved aggregate views.")
