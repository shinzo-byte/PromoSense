#!/usr/bin/env python3
"""Evaluate a GRU next-category recommender against popularity."""

import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

import numpy as np
import pandas as pd
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

from src.analytics import SNAPSHOT
from src.utils import atomic_write_json


class Recommender(nn.Module):
    def __init__(self,n_categories):
        super().__init__()
        self.embedding=nn.Embedding(n_categories,20)
        self.gru=nn.GRU(20,32,batch_first=True)
        self.predict=nn.Linear(32,n_categories)

    def forward(self,x):
        values,_=self.gru(self.embedding(x))
        return self.predict(values[:,-1])


def sequence_data():
    lines=pd.read_parquet(SNAPSHOT/"transaction_data.parquet",columns=["household_key","day","product_id","sales_value","quantity"])
    product=pd.read_parquet(SNAPSHOT/"product.parquet",columns=["product_id","commodity_desc"])
    lines=lines.loc[lines["quantity"].gt(0)].merge(product,on="product_id",validate="many_to_one")
    visit=lines.groupby(["household_key","day","commodity_desc"],observed=True)["sales_value"].sum().reset_index()
    visit=visit.sort_values(["household_key","day","sales_value","commodity_desc"],ascending=[True,True,False,True]).drop_duplicates(["household_key","day"])
    names=visit.loc[visit["day"].le(480),"commodity_desc"].value_counts().head(25).index
    ids={category:i+1 for i,category in enumerate(names)}
    visit["label"]=visit["commodity_desc"].map(ids).fillna(0).astype(int)
    x,y,days=[],[],[]
    for _,rows in visit.groupby("household_key",sort=False):
        labels=rows["label"].to_numpy()
        date=rows["day"].to_numpy()
        for i in range(8,len(rows)):
            if labels[i]:
                x.append(labels[i-8:i])
                y.append(labels[i])
                days.append(date[i])
    return np.asarray(x), np.asarray(y), np.asarray(days), list(names)


def evaluate(y, ranking):
    matches=(ranking==y[:,None])
    return {"top_1_accuracy":float(matches[:,0].mean()),"hit_at_5":float(matches[:,:5].any(1).mean())}


if __name__=="__main__":
    torch.manual_seed(42)
    torch.set_num_threads(2)
    x,y,days,names=sequence_data()
    train,valid,test=days<=480,(days>480)&(days<=590),days>590
    model=Recommender(len(names)+1)
    loader=DataLoader(TensorDataset(torch.as_tensor(x[train]),torch.as_tensor(y[train])),batch_size=512,shuffle=True)
    objective=nn.CrossEntropyLoss()
    optimizer=torch.optim.Adam(model.parameters(),lr=.002)
    history,best,best_loss=[],None,float("inf")
    xvalid=torch.tensor(x[valid]); yvalid=torch.tensor(y[valid])
    for epoch in range(5):
        model.train()
        total=0
        for rows,labels in loader:
            loss=objective(model(rows),labels)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            total+=float(loss.detach())*len(rows)
        model.eval()
        with torch.no_grad():
            valid_loss=float(objective(model(xvalid),yvalid))
        history.append({"epoch":epoch+1,"train_loss":total/int(train.sum()),"validation_loss":valid_loss})
        if valid_loss<best_loss:
            best_loss=valid_loss
            best={key:value.detach().clone() for key,value in model.state_dict().items()}
    model.load_state_dict(best)
    torch.save({"state_dict":best,"category_order":names},ROOT/"models"/"category_gru.pt")
    with torch.no_grad():
        rankings=model(torch.tensor(x[test])).topk(5,dim=1).indices.numpy()
    popularity=np.argsort(np.bincount(y[train]))[::-1][:5]
    result={
        "input_visits":8,"vocabulary_size":len(names),"train":int(train.sum()),"validation":int(valid.sum()),"test_rows":int(test.sum()),
        "test":evaluate(y[test],rankings),"popularity_baseline":evaluate(y[test],np.tile(popularity,(int(test.sum()),1))),
        "epochs":history,
    }
    path=ROOT/"reports"/"deep_learning_evaluation.json"
    report=json.loads(path.read_text())
    report["category_recommendation_gru"]=result
    atomic_write_json(path,report)
    print(result["test"],result["popularity_baseline"])
