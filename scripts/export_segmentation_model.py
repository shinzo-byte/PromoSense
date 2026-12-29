#!/usr/bin/env python3
"""Serialize the exact selected customer segmentation pipeline."""

from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]

if __name__ == "__main__":
    source=pd.read_parquet(ROOT/"data"/"features"/"customer_segments.parquet")
    features=source.drop(columns="segment")
    median=features.median().fillna(0)
    prepared=features.fillna(median)
    scaler=StandardScaler().fit(prepared)
    profile=pd.read_csv(ROOT/"reports"/"segmentation_profiles.csv")
    clusters=int(profile["selected_model"].iloc[0].split("_")[-1])
    model=KMeans(clusters,n_init=10,random_state=42).fit(scaler.transform(prepared))
    np.testing.assert_array_equal(model.labels_,source["segment"].to_numpy())
    joblib.dump({"model":model,"scaler":scaler,"median":median,"features":list(features.columns)},
                ROOT/"models"/"segmentation.joblib")
    print(f"Verified all {len(features):,} published segment assignments")
