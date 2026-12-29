#!/usr/bin/env python3
"""Export approved aggregate report data for a static frontend deployment."""

import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REPORTS = {
    "overview":"analytics_overview.json", "weekly":"weekly_sales.csv", "products":"product_sales.csv",
    "categories":"category_sales.csv", "promotions":"promotion_windows.csv", "customers":"segmentation_profiles.csv",
    "stockpiling":"stockpiling_sensitivity.csv", "cannibalization":"switching_by_category.csv",
    "models":"model_evaluation.json", "deep-learning":"deep_learning_evaluation.json",
    "forecast":"forecast_vs_actual.csv", "explanations":"shap_summary.json",
}


def typed(value):
    if value in ("", None):
        return None
    if value in ("True","False"):
        return value=="True"
    for cast in (int,float):
        try:
            return cast(value)
        except ValueError:
            pass
    return value


if __name__ == "__main__":
    destination = ROOT/"frontend"/"public"/"snapshot"
    destination.mkdir(parents=True,exist_ok=True)
    for name,filename in REPORTS.items():
        source = ROOT/"reports"/filename
        if source.suffix == ".json":
            data = json.loads(source.read_text())
        else:
            with source.open(newline="",encoding="utf-8") as handle:
                data = [{key:typed(value) for key,value in row.items()} for row in csv.DictReader(handle)]
        (destination/f"{name}.json").write_text(json.dumps(data,allow_nan=False)+"\n",encoding="utf-8")
