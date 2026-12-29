#!/usr/bin/env python3
"""Generate aggregate SHAP summaries and a de-identified local example."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import shap

from src.utils import atomic_write_json


if __name__ == "__main__":
    bundle = joblib.load(ROOT/"models"/"redemption_shap.joblib")
    pipeline = bundle["model"]
    frame = pd.read_parquet(ROOT/"data"/"features"/"redemption_explain.parquet")
    scaled = pipeline[:-1].transform(frame)
    values = shap.TreeExplainer(pipeline[-1])(scaled)
    selected = values[:,:,1]
    selected.feature_names = bundle["features"]
    selected.data = frame.to_numpy(dtype=float)
    global_values = np.abs(selected.values).mean(axis=0)
    ranking = sorted(zip(bundle["features"], map(float,global_values)), key=lambda row: -row[1])
    shap.plots.beeswarm(selected, max_display=10, show=False)
    plt.tight_layout()
    plt.savefig(ROOT/"reports"/"figures"/"redemption_shap_global.png", dpi=130)
    plt.close("all")
    shap.plots.scatter(selected[:,ranking[0][0]], show=False)
    plt.savefig(ROOT/"reports"/"figures"/"redemption_shap_dependence.png", dpi=130, bbox_inches="tight")
    plt.close("all")
    # Contributions are reported without row-level feature values or identifiers.
    example = selected[0]
    public_example = shap.Explanation(
        values=example.values, base_values=example.base_values, feature_names=bundle["features"]
    )
    shap.plots.waterfall(public_example, max_display=9, show=False)
    plt.savefig(ROOT/"reports"/"figures"/"redemption_shap_example.png",dpi=130,bbox_inches="tight")
    plt.close("all")
    atomic_write_json(ROOT/"reports"/"shap_summary.json", {
        "model": "random_forest", "task": "redemption", "rows": len(frame),
        "ranking": [{"feature":f,"mean_absolute_contribution":v} for f,v in ranking],
        "example_base_probability": float(example.base_values),
        "example_probability": float(example.base_values+example.values.sum()),
        "example_contributions": dict(zip(bundle["features"], map(float,example.values))),
    })
