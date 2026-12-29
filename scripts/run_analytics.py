#!/usr/bin/env python3
"""Generate measured retail analytics and publication-safe aggregate charts."""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from src.analytics import (
    SNAPSHOT, basket_affinity, household_features, promotion_windows, purchase_events,
    sales_summary, segment_customers, stockpiling, switching, transactions,
)
from src.utils import atomic_write_json


def export(frame, stem):
    frame.to_csv(ROOT / "reports" / f"{stem}.csv", index=False, float_format="%.8g")


def render(name, title, draw):
    figure, axis = plt.subplots(figsize=(8.5, 4.2), layout="constrained")
    draw(axis)
    axis.set_title(title, loc="left", fontweight="bold")
    figure.savefig(ROOT / "reports" / "figures" / f"{name}.png", dpi=125)
    plt.close(figure)


def main(snapshot):
    sales = transactions(snapshot)
    overview = sales_summary(sales)
    render_dir = ROOT / "reports" / "figures"
    render_dir.mkdir(exist_ok=True)
    features_dir = ROOT / "data" / "features"
    features_dir.mkdir(exist_ok=True)
    sns.set_theme(style="whitegrid", palette=["#077a75", "#4663a2", "#ec9750"])
    print("Reporting sales, baskets, and category mix", flush=True)
    daily = sales.groupby("day", observed=True).agg(recorded_sales=("sales_value", "sum"), baskets=("basket_id", "nunique")).reset_index()
    weekly = sales.groupby("week_no", observed=True).agg(
        recorded_sales=("sales_value", "sum"), discounted_sales=("recorded_discount_sales", "sum"),
        households=("household_key", "nunique"), baskets=("basket_id", "nunique"),
    ).reset_index()
    weekly["growth"] = weekly["recorded_sales"].pct_change()
    weekly["average_basket_value"] = weekly["recorded_sales"] / weekly["baskets"]
    categories = sales.groupby("category", observed=True).agg(recorded_sales=("sales_value", "sum"),
                 lines=("basket_id", "size"), baskets=("basket_id", "nunique")).reset_index()
    categories = categories.sort_values("recorded_sales", ascending=False)
    categories["revenue_share"] = categories["recorded_sales"] / overview["recorded_sales"]
    stores = sales.groupby("store_id", observed=True).agg(recorded_sales=("sales_value", "sum"), baskets=("basket_id", "nunique")).sort_values("recorded_sales", ascending=False).reset_index()
    products = sales.groupby("product_id", observed=True).agg(recorded_sales=("sales_value", "sum"), baskets=("basket_id", "nunique")).sort_values("recorded_sales", ascending=False).reset_index()
    manufacturers = sales.groupby("manufacturer", observed=True).agg(recorded_sales=("sales_value", "sum"), products=("product_id", "nunique")).sort_values("recorded_sales", ascending=False).reset_index()
    basket = sales.groupby("basket_id", observed=True).agg(
        sales=("sales_value", "sum"), lines=("product_id", "size"), any_discount=("is_discounted", "max"),
        estimated_paid=("estimated_customer_paid", "sum"), regular_shelf=("regular_shelf_value", "sum"),
    )
    for table, name in (
        (daily, "daily_sales"), (weekly, "weekly_sales"), (categories, "category_sales"),
        (stores.head(50), "store_sales"), (products.head(50), "product_sales"),
        (manufacturers.head(50), "manufacturer_sales"),
    ):
        export(table, name)
    unique = sales[["household_key", "week_no"]].drop_duplicates()
    unique["cohort"] = unique.groupby("household_key")["week_no"].transform("min")
    unique["weeks_since_first"] = unique["week_no"] - unique["cohort"]
    cohort = unique.groupby(["cohort", "weeks_since_first"]).size().unstack(fill_value=0)
    retention = cohort.div(cohort[0], axis=0)
    export(retention.reset_index(), "weekly_cohort_retention")
    render("weekly_sales", "Recorded sales by dataset week", lambda ax: weekly.plot(x="week_no", y=["recorded_sales", "discounted_sales"], ax=ax, ylabel="Dollars"))
    render("daily_sales", "Recorded sales by dataset day", lambda ax: daily.plot(x="day", y="recorded_sales", ax=ax, ylabel="Dollars", legend=False))
    render("category_sales", "Largest categories by recorded sales", lambda ax: categories.head(12).iloc[::-1].plot.barh(x="category", y="recorded_sales", ax=ax, xlabel="Dollars", ylabel="", legend=False))
    render("basket_size", "Basket-size distribution, up to the 99th percentile", lambda ax: sns.histplot(basket["lines"].clip(upper=basket["lines"].quantile(.99)), bins=40, ax=ax))
    render("basket_value_by_discount", "Basket value by presence of a recorded discount", lambda ax: sns.boxplot(data=basket, x="any_discount", y="sales", showfliers=False, ax=ax))
    render("cohort_retention", "Weekly retention by first observed shopping week", lambda ax: sns.heatmap(retention.iloc[:12, :20], vmin=0, vmax=1, cmap="crest", ax=ax))
    pareto = np.sort(products["recorded_sales"].to_numpy())[::-1].cumsum() / overview["recorded_sales"]
    render("product_pareto", "Cumulative sales share across products", lambda ax: (ax.plot(np.arange(1, len(pareto)+1), pareto), ax.set(xlabel="Products sorted by sales", ylabel="Cumulative share")))

    print("Building customer, campaign, and purchase behavior reports", flush=True)
    segments, comparison, profiles = segment_customers(household_features(sales))
    segments.to_parquet(features_dir / "customer_segments.parquet")
    export(comparison, "segmentation_comparison")
    export(profiles, "segmentation_profiles")
    render("customer_correlation", "Spearman correlation of customer features", lambda ax: sns.heatmap(segments.drop(columns="segment").corr(method="spearman"), cmap="vlag", center=0, ax=ax))
    promotion = promotion_windows(sales, snapshot)
    export(promotion, "promotion_windows")
    events = purchase_events(sales)
    review, sensitivity = stockpiling(events)
    export(sensitivity, "stockpiling_sensitivity")
    review.to_parquet(features_dir / "stockpiling_review.parquet", index=False)
    review_sample = review.sample(n=min(8000, len(review)), random_state=42)
    render("stockpiling_scatter", "Quantity and repeat-gap ratios", lambda ax: sns.scatterplot(data=review_sample, x="quantity_ratio", y="gap_ratio", hue="is_discounted", alpha=.25, ax=ax))
    transitions, switching_summary, pairs = switching(sales)
    export(switching_summary.head(50), "switching_by_category")
    export(pairs.head(100), "within_manufacturer_switch_candidates")
    top_category = switching_summary.iloc[0]["category"]
    moved = transitions.loc[transitions["category"].eq(top_category)]
    top_makers = moved["manufacturer"].value_counts().head(8).index
    matrix = pd.crosstab(moved["prior_manufacturer"], moved["manufacturer"]).reindex(index=top_makers, columns=top_makers, fill_value=0)
    render("switching_matrix", f"Observed manufacturer transitions · {top_category}", lambda ax: sns.heatmap(matrix, cmap="crest", ax=ax))
    for name, rules in basket_affinity(sales).items():
        export(rules, f"basket_rules_{name}")
    overview.update(
        repeat_household_share=float((segments["frequency"] > 1).mean()),
        mean_purchase_interval_days=float(segments["purchase_interval"].mean()),
        negative_estimated_paid_baskets=int(basket["estimated_paid"].round(2).lt(0).sum()),
        fully_observed_campaign_windows=len(promotion),
        eligible_stockpiling_events=len(review),
        observed_category_transitions=len(transitions),
        manufacturer_switch_rate=float(transitions["manufacturer_switched"].mean()),
    )
    atomic_write_json(ROOT / "reports" / "analytics_overview.json", overview)
    print(overview)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, default=SNAPSHOT)
    main(parser.parse_args().snapshot)
