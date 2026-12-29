#!/usr/bin/env python3
"""Run observational pricing and switching sensitivity checks."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats

from src.analytics import SNAPSHOT, transactions
from src.utils import atomic_write_json


if __name__ == "__main__":
    sales = transactions()
    eligible = sales.loc[sales["comparable_item"] & sales["quantity"].gt(0)].copy()
    # At most one weekly point per product and week. Store-mix changes are a limitation.
    candidates = pd.read_csv(ROOT/"reports"/"within_manufacturer_switch_candidates.csv").head(25)
    products = set(candidates["product_id"]) | set(candidates["prior_product"])
    subset = eligible.loc[eligible["product_id"].isin(products)]
    grouped = subset.groupby(["product_id","week_no"], observed=True).agg(
        units=("quantity","sum"), recorded_sales=("sales_value","sum"),
        regular_shelf_value=("regular_shelf_value","sum"),
    ).reset_index()
    grouped["price"] = grouped["recorded_sales"] / grouped["units"]
    by_product = {int(id):part.set_index("week_no") for id,part in grouped.groupby("product_id")}
    portfolios = eligible.loc[eligible["manufacturer"].isin(candidates["manufacturer"])]
    makers = portfolios.groupby(["manufacturer","week_no"],observed=True)["sales_value"].sum().reset_index()
    output = []
    for item in candidates.itertuples(index=False):
        a = by_product[int(item.prior_product)]
        b = by_product[int(item.product_id)]
        pair = a.join(b,lsuffix="_prior",rsuffix="_candidate",how="inner").reset_index()
        pair = pair.loc[pair["price_prior"].gt(0) & pair["price_candidate"].gt(0)].copy()
        pair["week_no"]=pair["week_no"].astype(float)
        pair["log_qty"]=np.log(pair["units_prior"].astype(float))
        pair["log_price_own"]=np.log(pair["price_prior"])
        pair["log_price_peer"]=np.log(pair["price_candidate"])
        pair["season_sin"]=np.sin(pair["week_no"]*2*np.pi/52)
        pair["season_cos"]=np.cos(pair["week_no"]*2*np.pi/52)
        regression = None
        if len(pair)>=35 and pair["log_price_peer"].nunique()>=8 and pair["log_price_own"].nunique()>=8:
            regression = smf.ols("log_qty ~ log_price_own + log_price_peer + week_no + season_sin + season_cos",pair).fit(cov_type="HC3")
        change = lambda frame,column: float(frame.loc[frame["week_no"].between(51,76),column].sum() - frame.loc[frame["week_no"].between(25,50),column].sum())
        prior = change(a.reset_index(),"recorded_sales")
        candidate = change(b.reset_index(),"recorded_sales")
        maker = change(makers.loc[makers["manufacturer"].eq(item.manufacturer)],"sales_value")
        output.append({
            "category":item.category,"manufacturer":int(item.manufacturer),"prior_product":int(item.prior_product),
            "candidate_product":int(item.product_id),"switches":int(item.observed_switches),
            "prior_sales_change":prior,"candidate_sales_change":candidate,"portfolio_sales_change":maker,
            "offset_share_proxy":min(-prior/candidate,1) if prior<0 and candidate>0 else None,
            "weekly_overlap":len(pair),"cross_price_association":float(regression.params["log_price_peer"]) if regression else None,
            "cross_price_p":float(regression.pvalues["log_price_peer"]) if regression else None,
        })
    pd.DataFrame(output).to_csv(ROOT/"reports"/"portfolio_pair_screen.csv",index=False)

    flags=pd.read_parquet(ROOT/"data"/"features"/"stockpiling_review.parquet")
    flags["met_criterion"]=flags["quantity_ratio"].ge(1.5)&flags["gap_ratio"].ge(1.5)
    household = flags.groupby(["household_key","is_discounted"])["next_gap"].median().unstack()
    paired=household.dropna()
    nontreated_only=household.loc[household[True].isna(),False].dropna()
    treated_only=household.loc[household[False].isna(),True].dropna()
    mw=stats.mannwhitneyu(treated_only,nontreated_only,alternative="two-sided")
    table=pd.crosstab(flags["is_discounted"],flags["met_criterion"])
    chi=stats.chi2_contingency(table)
    atomic_write_json(ROOT/"reports"/"retail_statistical_checks.json",{
        "households_with_both_event_types":len(paired),
        "within_household_median_gap_delta_days":float((paired[True]-paired[False]).median()),
        "mann_whitney_disjoint_household_groups":{
            "discounted_only":len(treated_only),"other_only":len(nontreated_only),
            "u":float(mw.statistic),"p":float(mw.pvalue),
        },
        "chi_square_descriptive_event_check":{
            "statistic":float(chi.statistic),"p":float(chi.pvalue),"event_independence_not_guaranteed":True,
        },
        "portfolio_pair_periods":{"first":"weeks 25–50","second":"weeks 51–76"},
        "interpretation":"Observational screening measures. Repeated purchase events, store mix, pricing selection, and overlapping campaigns limit inference.",
    })
