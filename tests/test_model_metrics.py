import pytest

pytest.importorskip("sklearn")
pytest.importorskip("statsmodels")

import numpy as np
import pandas as pd

from src.evaluation import classifier_metrics, regression_metrics
from src.feature_engineering import time_split


def test_future_labels_are_purged_at_partition_boundaries():
    table=pd.DataFrame({"cutoff":list(range(1,20)),"outcome_observed":list(range(2,21))})
    train,valid,test=time_split(table,(9,15))
    assert train["outcome_observed"].max()<valid["cutoff"].min()
    assert valid["outcome_observed"].max()<test["cutoff"].min()


def test_identical_predictions_have_zero_error():
    y=np.array([1.0,2.0])
    assert regression_metrics(y,y)["mae"]==0
    assert classifier_metrics([0,1],np.array([0.0,1.0]))["confusion_matrix"]==[[1,0],[0,1]]
