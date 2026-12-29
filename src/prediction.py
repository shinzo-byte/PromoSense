"""Reuse fitted preprocessing and models from trusted local training artifacts."""

from functools import lru_cache
from pathlib import Path

import joblib
import pandas as pd


TASKS = {"redemption", "sales", "switching", "next_purchase"}
MODEL_DIR = Path(__file__).resolve().parents[1] / "models"


@lru_cache(maxsize=4)
def artifact(task):
    if task not in TASKS:
        raise ValueError("Unknown model task")
    return joblib.load(MODEL_DIR / f"{task}.joblib")


def predict(task, features):
    data = artifact(task)
    required = data["features"]
    if set(features) != set(required):
        raise ValueError("Provide exactly the model features listed in the model metadata")
    row = pd.DataFrame([features], columns=required, dtype=float)
    model = data["model"]
    if model is None and data["selection"] == "4_week_naive":
        result = max(0.0, features["lag4"])
    elif data["classification"]:
        result = float(model.predict_proba(row)[0,1])
    else:
        result = max(0.0, float(model.predict(row)[0]))
    return {"task": task, "algorithm": data["selection"], "estimate": result,
            "is_probability": data["classification"]}


@lru_cache(maxsize=1)
def segment_artifact():
    return joblib.load(MODEL_DIR / "segmentation.joblib")


def predict_segment(features):
    bundle = segment_artifact()
    if set(features) != set(bundle["features"]):
        raise ValueError("Provide exactly the model features listed in the segmentation profiles")
    row = pd.DataFrame([features],columns=bundle["features"],dtype=float)
    label = bundle["model"].predict(bundle["scaler"].transform(row.fillna(bundle["median"])))[0]
    return {"segment":int(label),"method":"K-means"}
