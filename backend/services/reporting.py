"""Read the generated aggregate artifacts for the API and assistant."""

import csv
import json
from functools import lru_cache
from pathlib import Path

from fastapi import HTTPException


ROOT = Path(__file__).resolve().parents[2]
REPORTS = ROOT / "reports"


@lru_cache(maxsize=40)
def report(name):
    path = REPORTS / name
    if not path.is_file():
        raise HTTPException(503, "Generate the verified PromoSense reports first.")
    if path.suffix == ".json":
        return json.loads(path.read_text())
    with path.open(newline="", encoding="utf-8") as handle:
        return [{key: _parse(value) for key,value in row.items()} for row in csv.DictReader(handle)]


def _parse(value):
    if value in (None,""):
        return None
    if value in ("True","False"):
        return value=="True"
    try:
        return int(value)
    except ValueError:
        try:
            return float(value)
        except ValueError:
            return value
