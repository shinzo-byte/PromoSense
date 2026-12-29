#!/usr/bin/env python3
"""Evaluate expanding-time validation folds within the training-era data."""

import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

import numpy as np
from sklearn.base import clone
from sklearn.model_selection import TimeSeriesSplit

from scripts.train_models import SETUPS, models_for
from src.analytics import SNAPSHOT, transactions
from src.evaluation import classifier_metrics, regression_metrics
from src.feature_engineering import time_split
from src.utils import atomic_write_json
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


if __name__=="__main__":
    data=transactions()
    results=json.loads((ROOT/"reports"/"model_evaluation.json").read_text())
    report={}
    for task in ("redemption","sales"):
        prepare,classification,periods=SETUPS[task]
        features,names=prepare(data,SNAPSHOT) if task=="redemption" else prepare(data)
        train,_,_=time_split(features,periods)
        dates=np.array(sorted(train["cutoff"].unique()))
        estimator=results[task]["selected"]
        library,_=models_for(task,classification)
        report[task]=[]
        if estimator not in library:
            continue
        for training,validation in TimeSeriesSplit(n_splits=3).split(dates):
            boundary=dates[validation[0]]
            first=train.loc[train["cutoff"].isin(dates[training]) & train["outcome_observed"].lt(boundary)]
            second=train.loc[train["cutoff"].isin(dates[validation])]
            if not len(first) or not len(second) or classification and (first["target"].nunique()<2 or second["target"].nunique()<2):
                continue
            model=make_pipeline(SimpleImputer(strategy="median",keep_empty_features=True),StandardScaler(),clone(library[estimator]))
            model.fit(first[names].astype(float),first["target"])
            x=second[names].astype(float)
            score=(classifier_metrics(second["target"],model.predict_proba(x)[:,1]) if classification
                   else regression_metrics(second["target"].to_numpy(dtype=float),model.predict(x).clip(0)))
            report[task].append({"boundary":int(boundary),"train_rows":len(first),"validation_rows":len(second),"metrics":score})
    atomic_write_json(ROOT/"reports"/"rolling_model_cross_validation.json",report)
