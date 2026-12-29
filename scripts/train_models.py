#!/usr/bin/env python3
"""Train, select and evaluate PromoSense models on disjoint time periods."""

import argparse
import importlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import joblib
import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier, DummyRegressor
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

from src.analytics import SNAPSHOT, transactions
from src.evaluation import classifier_metrics, regression_metrics
from src.feature_engineering import (
    forecasting_features, next_purchase_features, redemption_features, switching_features, time_split,
)
from src.utils import atomic_write_json


PARAMS = {"random_state": 42}
SETUPS = {
    "redemption": (redemption_features, True, (477, 587)),
    "sales": (forecasting_features, False, None),
    "switching": (switching_features, True, None),
    "next_purchase": (next_purchase_features, False, None),
}


def models_for(name, classification):
    errors = {}
    if classification:
        models = {
            "prevalence": DummyClassifier(strategy="prior"),
            **{f"logistic_C{c}": LogisticRegression(C=c, class_weight="balanced", max_iter=300, **PARAMS) for c in (.3, 1.0)},
            "decision_tree": DecisionTreeClassifier(max_depth=5, min_samples_leaf=20, class_weight="balanced", **PARAMS),
            "random_forest": RandomForestClassifier(n_estimators=80, max_depth=8, min_samples_leaf=12, class_weight="balanced", n_jobs=2, **PARAMS),
        }
    else:
        models = {
            "median": DummyRegressor(strategy="median"),
            "linear": LinearRegression(),
            "random_forest": RandomForestRegressor(n_estimators=70, max_depth=9, min_samples_leaf=12, n_jobs=2, **PARAMS),
        }
    algorithms = {
        "xgboost": ("XGBClassifier", "XGBRegressor", {"n_estimators":100, "max_depth":4, "n_jobs":2, **PARAMS}),
        "lightgbm": ("LGBMClassifier", "LGBMRegressor", {"n_estimators":100, "num_leaves":16, "verbosity":-1, "n_jobs":2, **PARAMS}),
        "catboost": ("CatBoostClassifier", "CatBoostRegressor", {"iterations":100, "depth":5, "verbose":False, "thread_count":2, "allow_writing_files":False, "random_seed":42}),
    }
    for package, (clf, reg, options) in algorithms.items():
        if package == "catboost" and name != "switching":
            continue
        if package == "lightgbm" and name == "switching":
            continue
        try:
            model_type = getattr(importlib.import_module(package), clf if classification else reg)
            models[package] = model_type(**options)
        except Exception as error:
            errors[package] = f"{type(error).__name__}: native dependency or library unavailable"
    return models, errors


def fit_task(name, table, columns, classification, periods, max_train):
    train, valid, test = time_split(table, periods)
    if len(train) > max_train:
        train = train.sample(max_train, random_state=42).sort_values("cutoff")
    parts = [train, valid, test]
    x_train, x_valid, x_test = [part[columns].astype(float) for part in parts]
    y_train, y_valid, y_test = [part["target"].to_numpy(dtype=int if classification else float) for part in parts]
    if classification and any(len(np.unique(y)) < 2 for y in (y_train, y_valid, y_test)):
        raise ValueError(f"{name}: a time partition contains only one outcome class")
    models, errors = models_for(name, classification)
    metrics = []
    fitted = {}
    for label, model in models.items():
        transform = make_pipeline(SimpleImputer(strategy="median", keep_empty_features=True), StandardScaler(), model)
        transform.fit(x_train, y_train)
        if classification:
            p_val, p_test = [transform.predict_proba(x)[:, 1] for x in (x_valid, x_test)]
            threshold = max(np.linspace(.05, .9, 18), key=lambda t: classifier_metrics(y_valid, p_val, t)["f1"])
            scores = classifier_metrics(y_valid, p_val, threshold), classifier_metrics(y_test, p_test, threshold)
        else:
            p_val, p_test = [transform.predict(x).clip(0) for x in (x_valid, x_test)]
            scores = regression_metrics(y_valid, p_val), regression_metrics(y_test, p_test)
        metrics.append({"model": label, "validation": scores[0], "test": scores[1]})
        fitted[label] = (transform, p_test)
        print(name, label, "fitted", flush=True)
    if name == "sales":
        metrics.append({
            "model": "4_week_naive",
            "validation": regression_metrics(y_valid, x_valid["lag4"].fillna(0).to_numpy()),
            "test": regression_metrics(y_test, x_test["lag4"].fillna(0).to_numpy()),
        })
    best = (
        max(metrics, key=lambda item: item["validation"]["pr_auc"])
        if classification else min(metrics, key=lambda item: item["validation"]["mae"])
    )
    selected = best["model"]
    transform, prediction = fitted.get(selected, (None, x_test.get("lag4", pd.Series(dtype=float)).fillna(0).to_numpy()))
    joblib.dump({"model": transform, "features": columns, "classification": classification, "selection": selected}, ROOT / "models" / f"{name}.joblib")
    if classification:
        threshold_sensitivity = [classifier_metrics(y_test, prediction, t) for t in (.1, .25, .5, .75)]
        centers = np.minimum((prediction * 10).astype(int), 9)
        calibration = [
            {"decile": int(i), "count": int((centers == i).sum()), "mean_probability": float(prediction[centers == i].mean()),
             "observed_rate": float(y_test[centers == i].mean())}
            for i in np.unique(centers)
        ]
    else:
        threshold_sensitivity, calibration = [], []
    if name == "redemption" and "random_forest" in fitted:
        forest = fitted["random_forest"][0]
        sample = x_test.sample(min(256, len(x_test)), random_state=42)
        joblib.dump({"model": forest, "features": columns}, ROOT / "models" / "redemption_shap.joblib")
        sample.reset_index(drop=True).to_parquet(ROOT / "data" / "features" / "redemption_explain.parquet")
    if name == "redemption":
        for split, part in zip(("train", "validation", "test"), parts):
            part[["target", *columns]].to_parquet(ROOT / "data" / "features" / f"redemption_{split}.parquet", index=False)
    if name == "sales":
        forecast = pd.DataFrame({"week_no": test["cutoff"].to_numpy(), "actual": y_test, "prediction": prediction})
        forecast.groupby("week_no")[["actual", "prediction"]].sum().reset_index().to_csv(ROOT / "reports" / "forecast_vs_actual.csv", index=False)
    return {
        "features": columns, "classification": classification, "examples": len(table),
        "split": [{"partition": split, "rows": len(part), "min_cutoff": int(part["cutoff"].min()),
                   "max_cutoff": int(part["cutoff"].max()), "max_observed_label_time": int(part["outcome_observed"].max())}
                  for split, part in zip(("train", "validation", "test"), parts)],
        "selected": selected, "comparison": metrics, "unavailable": errors,
        "threshold_sensitivity": threshold_sensitivity, "calibration": calibration,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, default=SNAPSHOT)
    parser.add_argument("--tasks", nargs="+", choices=list(SETUPS), default=list(SETUPS))
    parser.add_argument("--max-train", type=int, default=85000)
    args = parser.parse_args()
    data = transactions(args.snapshot)
    report_path = ROOT / "reports" / "model_evaluation.json"
    import json
    report = json.loads(report_path.read_text()) if report_path.is_file() else {}
    for task in args.tasks:
        make, is_classifier, dates = SETUPS[task]
        features, names = make(data, args.snapshot) if task == "redemption" else make(data)
        report[task] = fit_task(task, features, names, is_classifier, dates, args.max_train)
        atomic_write_json(report_path, report)
