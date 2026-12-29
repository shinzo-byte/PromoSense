"""Metrics for time-separated model comparisons."""

import numpy as np
from sklearn.metrics import (
    accuracy_score, average_precision_score, brier_score_loss, confusion_matrix,
    f1_score, mean_absolute_error, mean_squared_error, precision_score, r2_score,
    recall_score, roc_auc_score,
)


def classifier_metrics(y, probability, threshold=0.5):
    label = probability >= threshold
    both_classes = len(np.unique(y)) == 2
    return {
        "accuracy": float(accuracy_score(y, label)),
        "precision": float(precision_score(y, label, zero_division=0)),
        "recall": float(recall_score(y, label, zero_division=0)),
        "f1": float(f1_score(y, label, zero_division=0)),
        "pr_auc": float(average_precision_score(y, probability)) if both_classes else None,
        "roc_auc": float(roc_auc_score(y, probability)) if both_classes else None,
        "brier": float(brier_score_loss(y, probability)),
        "confusion_matrix": confusion_matrix(y, label, labels=[0, 1]).tolist(),
        "threshold": float(threshold),
    }


def regression_metrics(y, prediction):
    mse = mean_squared_error(y, prediction)
    denominator = np.abs(y).sum()
    return {
        "mae": float(mean_absolute_error(y, prediction)),
        "mse": float(mse),
        "rmse": float(np.sqrt(mse)),
        "r_squared": float(r2_score(y, prediction)),
        "wape": float(np.abs(y-prediction).sum()/denominator) if denominator else None,
    }
