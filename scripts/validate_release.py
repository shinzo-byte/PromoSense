#!/usr/bin/env python3
"""Check the portable, publication-safe project artifacts."""

import json
import subprocess
from decimal import Decimal
from pathlib import Path

import nbformat


ROOT=Path(__file__).resolve().parents[1]


def report(name):
    def unexpected(value):
        raise ValueError(f"Invalid JSON number {value} in {name}")
    return json.loads((ROOT/"reports"/name).read_text(),parse_constant=unexpected)


if __name__=="__main__":
    quality=report("phase2_quality.json")
    sql=report("mysql_load_summary.json")
    metrics=report("analytics_overview.json")
    assert quality["raw_files_unchanged"] and len(quality["tables"])==8
    assert sql["transaction_lines"]==metrics["transaction_lines"]
    assert Decimal(sql["recorded_sales"])==Decimal(str(metrics["recorded_sales"]))
    assert report("sql_cases.json")["executed_cases"]>=40
    assert len(report("model_evaluation.json"))==4
    assert report("assistant_evaluation.json")["summary"]["questions"]>=50
    notebooks=list((ROOT/"notebooks").glob("*.ipynb"))
    assert len(notebooks)==15
    for path in notebooks:
        book=nbformat.read(path,as_version=4)
        nbformat.validate(book)
        assert any(cell.cell_type=="code" for cell in book.cells),path
        for cell in book.cells:
            if cell.cell_type=="code":
                assert cell.execution_count and not any(out.output_type=="error" for out in cell.outputs),path
        assert "/Users/aditi/" not in path.read_text(),path
    if (ROOT/".git").exists():
        tracked=subprocess.check_output(["git","ls-files"],cwd=ROOT,text=True).splitlines()
        forbidden_prefixes=("data/raw/","data/processed/","data/features/",".venv/","frontend/node_modules/","frontend/public/snapshot/")
        assert not [name for name in tracked if name.startswith(forbidden_prefixes) and not name.endswith("/.gitkeep")]
        assert not [name for name in tracked if Path(name).name in {".env","kaggle.json"} or name.endswith((".joblib",".pt",".faiss"))]
    print(f"Verified {len(notebooks)} executed notebooks, reconciled Python/MySQL totals, published result artifacts and Git exclusions")
