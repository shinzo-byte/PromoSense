"""Point-in-time feature sets for four retail prediction tasks."""

import numpy as np
import pandas as pd

from src.analytics import SNAPSHOT, household_features, purchase_events


def redemption_features(frame, snapshot=SNAPSHOT):
    assignments = pd.read_parquet(snapshot / "campaign_table.parquet")
    campaigns = pd.read_parquet(snapshot / "campaign_desc.parquet")
    coupon_map = pd.read_parquet(snapshot / "coupon.parquet")
    events = pd.read_parquet(snapshot / "coupon_redempt.parquet")
    eligible = assignments.merge(campaigns.drop(columns="description"), on="campaign", validate="many_to_one")
    eligible = eligible.loc[eligible["end_day"].le(frame["day"].max())]
    merged = []
    for start_day, cohort in eligible.groupby("start_day"):
        features = household_features(frame, int(start_day) - 1)
        merged.append(cohort.merge(features, on="household_key", how="left", validate="many_to_one"))
    output = pd.concat(merged, ignore_index=True).merge(
        coupon_map.groupby("campaign")["coupon_upc"].nunique().rename("mapped_coupons"),
        on="campaign", how="left", validate="many_to_one",
    )
    match = events.merge(campaigns, on="campaign", validate="many_to_one")
    match = match.loc[match["day"].between(match["start_day"], match["end_day"])]
    status = pd.MultiIndex.from_frame(match[["household_key", "campaign"]])
    output["target"] = pd.MultiIndex.from_frame(output[["household_key", "campaign"]]).isin(status).astype(int)
    output["campaign_duration"] = output["end_day"] - output["start_day"] + 1
    fields = list(features.columns) + ["mapped_coupons", "campaign_duration"]
    output = output.rename(columns={"start_day": "cutoff", "end_day": "outcome_observed"})
    return output[["cutoff", "outcome_observed", "target", *fields]], fields


def forecasting_features(frame):
    eligible = frame.loc[frame["comparable_item"]]
    # The vocabulary is defined using the first 25 weeks only.
    top = eligible.loc[eligible["week_no"] <= 25, "product_id"].value_counts().head(250).index
    weekly = eligible.loc[eligible["product_id"].isin(top)].groupby(["product_id", "week_no"], observed=True).agg(
        target=("quantity", "sum"), discounted=("is_discounted", "max"), price=("sales_value", "sum"),
    ).reset_index()
    weekly = weekly.set_index(["product_id", "week_no"]).reindex(
        pd.MultiIndex.from_product([top, range(1, int(frame["week_no"].max()))], names=["product_id", "week_no"])
    ).reset_index().sort_values(["product_id", "week_no"])
    observed = weekly["target"].notna()
    weekly["target"] = weekly["target"].fillna(0).astype(float)
    weekly["unit_price"] = (weekly["price"] / weekly["target"].replace(0, np.nan)).astype(float)
    grouped = weekly.groupby("product_id")
    for lag in (1, 2, 4, 13):
        weekly[f"lag{lag}"] = grouped["target"].shift(lag)
    weekly["trailing_mean"] = grouped["target"].transform(lambda v: v.shift().rolling(4).mean())
    weekly["trailing_price"] = grouped["unit_price"].transform(lambda v: v.shift().rolling(4, min_periods=1).mean())
    weekly["season"] = np.sin(weekly["week_no"].astype(float) * 2 * np.pi / 52)
    weekly["cutoff"] = weekly["week_no"]
    weekly["outcome_observed"] = weekly["week_no"]
    fields = ["lag1", "lag2", "lag4", "lag13", "trailing_mean", "trailing_price", "season"]
    # Week 102 is a partial extract. No sales is different from verified absence of a promotion.
    fit = weekly.loc[observed & weekly["discounted"].eq(False) & weekly["week_no"].gt(25)]
    return fit[["cutoff", "outcome_observed", "target", *fields]], fields


def switching_features(frame):
    line = frame.loc[frame["comparable_item"] & frame["manufacturer"].gt(0)]
    group = ["household_key", "category", "day"]
    candidate = line.groupby(group + ["product_id"], observed=True).agg(
        value=("sales_value", "sum"), quantity=("quantity", "sum"),
        discounted=("is_discounted", "max"),
    ).reset_index()
    choices = candidate.sort_values(group + ["value", "product_id"],
                                    ascending=[True, True, True, False, True]).drop_duplicates(group)
    history = choices.groupby(group[:2], observed=True, sort=False)
    choices["prior_gap"] = history["day"].diff()
    choices["prior_switch"] = choices["product_id"].ne(history["product_id"].shift()).fillna(False).astype(int)
    choices["choice_count"] = history.cumcount() + 1
    choices["outcome_observed"] = history["day"].shift(-1)
    choices["next_product"] = history["product_id"].shift(-1)
    choices["target"] = choices["product_id"].ne(choices["next_product"])
    choices = choices.loc[choices["outcome_observed"].notna() & choices["prior_gap"].notna()].rename(columns={"day": "cutoff"})
    fields = ["quantity", "value", "discounted", "prior_gap", "prior_switch", "choice_count"]
    return choices[["cutoff", "outcome_observed", "target", *fields]], fields


def next_purchase_features(frame):
    events = purchase_events(frame)
    events["outcome_observed"] = events["day"] + events["next_gap"]
    events["target"] = events["next_gap"]
    fields = ["quantity", "sales_value", "is_discounted", "prev_gap", "prior_quantity", "prior_gap"]
    eligible = events.loc[events["next_gap"].notna() & events["prior_gap"].notna()].rename(columns={"day": "cutoff"})
    return eligible[["cutoff", "outcome_observed", "target", *fields]], fields


def time_split(table, periods=None):
    """Keep tied dates together and purge labels still unknown at split boundaries."""
    unique = sorted(table["cutoff"].unique())
    if len(unique) < 5:
        raise ValueError("A chronological split needs at least five prediction dates")
    first, second = periods or (unique[len(unique) * 65 // 100], unique[len(unique) * 82 // 100])
    train = table.loc[table["cutoff"].lt(first) & table["outcome_observed"].lt(first)]
    valid = table.loc[table["cutoff"].ge(first) & table["cutoff"].lt(second) & table["outcome_observed"].lt(second)]
    test = table.loc[table["cutoff"].ge(second)]
    if min(map(len, (train, valid, test))) == 0:
        raise ValueError("Chronological split left an empty partition")
    return train, valid, test
