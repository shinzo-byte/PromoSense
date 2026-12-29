#!/usr/bin/env python3
"""Execute the SQL question bank and publish small aggregate previews."""

import re
import sys
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.database import mysql_engine
from src.utils import atomic_write_json


if __name__ == "__main__":
    report = []
    engine = mysql_engine()
    sources = sorted(path for path in (ROOT / "sql").glob("*.sql") if 5 <= int(path.name[:2]) <= 10)
    with engine.connect() as session:
        for path in sources:
            sections = re.split(r"^-- (Q\d+) (.*?)\n", path.read_text(), flags=re.M)[1:]
            for index in range(0, len(sections), 3):
                case_id, question, sql = sections[index:index+3]
                sql = sql.strip().removesuffix(";")
                started = perf_counter()
                result = session.exec_driver_sql(sql)
                columns = list(result.keys())
                rows = result.fetchall()
                preview = [
                    [item if item is None or isinstance(item, (str, float, int)) else str(item) for item in row]
                    for row in rows[:3]
                ]
                report.append({
                    "id": case_id, "question": question, "file": path.name,
                    "output_columns": columns, "rows_returned": len(rows), "preview": preview,
                    "seconds": round(perf_counter() - started, 3),
                })
                print(f"{case_id}: {len(rows)} rows", flush=True)
    atomic_write_json(ROOT / "reports" / "sql_cases.json", {"executed_cases": len(report), "cases": report})
