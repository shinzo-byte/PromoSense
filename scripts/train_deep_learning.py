#!/usr/bin/env python3
"""Train small real-data PyTorch experiments on CPU."""

import sys
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd
import torch
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

from src.analytics import SNAPSHOT
from src.evaluation import classifier_metrics
from src.utils import atomic_write_json


SEED = 42
DATA = ROOT / "data" / "features"
MODELS = ROOT / "models"


def tensor(data):
    return torch.as_tensor(data, dtype=torch.float32)


class VisitNetwork(nn.Module):
    def __init__(self, cell, inputs, hidden=24):
        super().__init__()
        self.sequence = cell(inputs, hidden, batch_first=True)
        self.output = nn.Linear(hidden, 1)

    def forward(self, x):
        values, _ = self.sequence(x)
        return self.output(values[:, -1]).squeeze(-1)


def train(network, inputs, targets, filename, max_epochs=10):
    x_train, x_valid, x_test = map(tensor, inputs)
    y_train, y_valid, y_test = map(tensor, targets)
    positives = float(y_train.sum())
    objective = nn.BCEWithLogitsLoss(pos_weight=tensor([(len(y_train)-positives)/max(positives, 1)]))
    optim = torch.optim.Adam(network.parameters(), lr=.002)
    loader = DataLoader(TensorDataset(x_train, y_train), batch_size=384, shuffle=True,
                        generator=torch.Generator().manual_seed(SEED))
    best, best_loss, stale, losses = None, float("inf"), 0, []
    for epoch in range(max_epochs):
        network.train()
        total = 0
        for rows, labels in loader:
            optim.zero_grad()
            raw = network(rows).flatten()
            loss = objective(raw, labels)
            loss.backward()
            nn.utils.clip_grad_norm_(network.parameters(), 5)
            optim.step()
            total += float(loss.detach()) * len(rows)
        network.eval()
        with torch.no_grad():
            val = float(objective(network(x_valid).flatten(), y_valid))
        losses.append({"epoch": epoch+1, "train_loss": total/len(x_train), "validation_loss": val})
        if val < best_loss - .0001:
            best, best_loss, stale = deepcopy(network.state_dict()), val, 0
        else:
            stale += 1
        if stale >= 2:
            break
    network.load_state_dict(best)
    torch.save(best, MODELS / filename)
    with torch.no_grad():
        prediction = torch.sigmoid(network(x_test).flatten()).numpy()
    return {"data_shapes": [list(a.shape) for a in inputs], "epochs": losses,
            "test": classifier_metrics(y_test.numpy(), prediction)}


def redemption_ann():
    train_set, valid, test = [
        pd.read_parquet(DATA / f"redemption_{split}.parquet") for split in ("train","validation","test")
    ]
    imputer = SimpleImputer(strategy="median", keep_empty_features=True)
    inputs = [imputer.fit_transform(train_set.drop(columns="target")),
              imputer.transform(valid.drop(columns="target")), imputer.transform(test.drop(columns="target"))]
    scale = StandardScaler().fit(inputs[0])
    inputs = [scale.transform(x) for x in inputs]
    labels = [part["target"].to_numpy(dtype=float) for part in (train_set, valid, test)]
    network = nn.Sequential(nn.Linear(inputs[0].shape[1], 32), nn.ReLU(), nn.Dropout(.2),
                            nn.Linear(32, 16), nn.ReLU(), nn.Dropout(.1), nn.Linear(16, 1))
    result = train(network, inputs, labels, "redemption_ann.pt", 20)
    import joblib
    joblib.dump({"imputer": imputer, "scaler": scale, "features": train_set.columns.drop("target").tolist()},
                MODELS / "ann_preprocessing.joblib")
    return result


def visit_sequences():
    lines = pd.read_parquet(SNAPSHOT / "transaction_data.parquet", columns=[
        "household_key","day","quantity","sales_value","is_discounted","basket_id"
    ])
    visits = lines.groupby(["household_key","day"]).agg(
        quantity=("quantity","sum"), spending=("sales_value","sum"),
        discount_share=("is_discounted","mean"), baskets=("basket_id","nunique"),
    ).reset_index().sort_values(["household_key","day"])
    features, labels, cuts = [], [], []
    for _, group in visits.groupby("household_key", sort=False):
        days = group["day"].to_numpy(dtype=int)
        measures = np.column_stack([
            np.log1p(group["quantity"].astype(float).clip(lower=0)),
            np.log1p(group["spending"].astype(float).clip(lower=0)),
            group["discount_share"].astype(float), group["baskets"].astype(float),
            np.diff(days, prepend=days[0]), np.arange(len(days))+1,
        ])
        for index in range(7, len(days)):
            cutoff = days[index]
            if cutoff + 7 > 711:
                continue
            features.append(measures[index-7:index+1])
            labels.append(int(index+1 < len(days) and days[index+1]-cutoff <= 7))
            cuts.append(cutoff)
    x, y, cutoff = map(np.asarray, (features, labels, cuts))
    masks = (cutoff < 490, (cutoff >= 497) & (cutoff < 590), cutoff >= 597)
    parts = [(x[mask], y[mask]) for mask in masks]
    rng = np.random.default_rng(SEED)
    indices = rng.choice(len(parts[0][1]), min(len(parts[0][1]), 90000), replace=False)
    parts[0] = parts[0][0][indices], parts[0][1][indices]
    mean = parts[0][0].mean(axis=(0,1))
    std = parts[0][0].std(axis=(0,1)).clip(min=1e-4)
    return [(a-mean)/std for a,b in parts], [b for a,b in parts], mean, std


def product_embeddings():
    lines = pd.read_parquet(SNAPSHOT / "transaction_data.parquet", columns=["basket_id","product_id","day","quantity"])
    early = lines.loc[lines["day"].le(550) & lines["quantity"].gt(0)]
    top = early["product_id"].value_counts().head(350).index
    lookup = {int(product): index for index, product in enumerate(top)}
    train = early.loc[early["product_id"].isin(top), ["basket_id","product_id"]].drop_duplicates()
    pairs = train.merge(train, on="basket_id", suffixes=("_anchor", "_context"))
    pairs = pairs.loc[pairs["product_id_anchor"].ne(pairs["product_id_context"])]
    pairs = pairs.sample(min(len(pairs), 250000), random_state=SEED)
    anchor = torch.as_tensor(pairs["product_id_anchor"].map(lookup).to_numpy(), dtype=torch.long)
    context = torch.as_tensor(pairs["product_id_context"].map(lookup).to_numpy(), dtype=torch.long)
    left, right = nn.Embedding(len(top), 32), nn.Embedding(len(top), 32)
    optimizer = torch.optim.Adam([*left.parameters(), *right.parameters()], lr=.01)
    loader = DataLoader(TensorDataset(anchor,context), batch_size=1024, shuffle=True)
    mean_losses = []
    for _ in range(3):
        losses = []
        for a, b in loader:
            noise = torch.randint(len(top), (len(a), 5))
            av = left(a)
            pos = (av * right(b)).sum(-1)
            neg = (av[:,None,:] * right(noise)).sum(-1)
            loss = -(nn.functional.logsigmoid(pos).mean() + nn.functional.logsigmoid(-neg).mean())
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            losses.append(float(loss.detach()))
        mean_losses.append(float(np.mean(losses)))
    vectors = nn.functional.normalize(left.weight.detach()).numpy()
    sims = vectors @ vectors.T
    np.fill_diagonal(sims, -np.inf)
    nearest = np.argsort(sims, axis=1)[:, -10:]
    later = lines.loc[lines["day"].gt(550) & lines["quantity"].gt(0) & lines["product_id"].isin(top)]
    holdout = later.groupby("basket_id")["product_id"].unique()
    hit, count = 0, 0
    for products in holdout:
        if len(products) < 2:
            continue
        a, b = [lookup[int(product)] for product in products[:2]]
        hit += int(b in nearest[a])
        count += 1
    torch.save({"embedding": left.state_dict(), "products": list(map(int,top))}, MODELS / "product_embeddings.pt")
    return {"products": len(top), "embedding_dim": 32, "sampled_positive_pairs": len(anchor),
            "train_loss": mean_losses, "held_out_baskets": count, "held_out_hit_at_10": hit/count}


if __name__ == "__main__":
    torch.manual_seed(SEED)
    torch.set_num_threads(2)
    results = {"ann": redemption_ann()}
    atomic_write_json(ROOT/"reports"/"deep_learning_evaluation.json", results)
    x, y, mean, std = visit_sequences()
    naive = LogisticRegression(max_iter=300).fit(x[0][:,-1,:], y[0])
    results["visit_last_event_logistic"] = classifier_metrics(y[2], naive.predict_proba(x[2][:,-1,:])[:,1])
    for name, cell in (("lstm", nn.LSTM), ("gru", nn.GRU)):
        results[name] = train(VisitNetwork(cell, x[0].shape[-1]), x, y, f"visit_{name}.pt", 5)
        print(name, results[name]["test"], flush=True)
        atomic_write_json(ROOT/"reports"/"deep_learning_evaluation.json", results)
    torch.save({"means": tensor(mean), "std": tensor(std)}, MODELS / "visit_scaling.pt")
    results["product_embeddings"] = product_embeddings()
    atomic_write_json(ROOT/"reports"/"deep_learning_evaluation.json", results)
