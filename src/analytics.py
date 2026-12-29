"""Shared, grain-aware analytics for the notebook, reports and application."""

from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.cluster import AgglomerativeClustering, DBSCAN, KMeans
from sklearn.metrics import davies_bouldin_score, silhouette_score
from sklearn.preprocessing import StandardScaler
from statsmodels.stats.multitest import multipletests


ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "data" / "processed" / "phase2"
SEED = 42


def transactions(snapshot=SNAPSHOT):
    fields = [
        "transaction_line_id", "household_key", "basket_id", "day", "product_id", "quantity",
        "sales_value", "store_id", "retail_disc", "week_no", "coupon_disc", "coupon_match_disc",
        "is_discounted", "minute_of_day",
    ]
    lines = pd.read_parquet(snapshot / "transaction_data.parquet", columns=fields)
    products = pd.read_parquet(
        snapshot / "product.parquet",
        columns=["product_id", "department", "commodity_desc", "manufacturer"],
    )
    frame = lines.merge(products, on="product_id", how="left", validate="many_to_one")
    for measure in ["sales_value", "retail_disc", "coupon_disc", "coupon_match_disc"]:
        frame[measure] = frame[measure].round(2).astype("float64")
    frame["category"] = frame.pop("commodity_desc").fillna("Unknown").astype("category")
    frame["department"] = frame["department"].fillna("Unknown").astype("category")
    frame["recorded_discount_sales"] = frame["sales_value"].where(frame["is_discounted"], 0)
    frame["estimated_customer_paid"] = frame["sales_value"] + frame["coupon_disc"]
    frame["regular_shelf_value"] = frame["sales_value"] - frame["retail_disc"] - frame["coupon_match_disc"]
    frame["comparable_item"] = (
        frame["quantity"].gt(0)
        & frame["category"].ne("Unknown")
        & ~frame["category"].astype("string").str.contains("GASOLINE|COUPON|NO COMMODITY", case=False)
    ).fillna(False)
    return frame


def sales_summary(frame):
    baskets = frame["basket_id"].nunique()
    revenue = frame["sales_value"].sum()
    comparable = frame.loc[frame["comparable_item"]]
    units = comparable["quantity"].sum()
    discounted = frame["recorded_discount_sales"].sum()
    return {
        "recorded_sales": round(float(revenue), 2),
        "baskets": int(baskets),
        "households": int(frame["household_key"].nunique()),
        "transaction_lines": len(frame),
        "quantity_raw": int(frame["quantity"].sum()),
        "eligible_item_quantity": int(units),
        "lines_per_basket": round(len(frame) / baskets, 4),
        "average_basket_value": round(float(revenue / baskets), 4),
        "eligible_item_avg_selling_price": round(float(comparable["sales_value"].sum() / units), 4),
        "discounted_line_sales": round(float(discounted), 2),
        "discounted_line_sales_share": round(float(discounted / revenue), 6),
        "estimated_customer_paid": round(float(frame["estimated_customer_paid"].sum()), 2),
        "regular_shelf_value": round(float(frame["regular_shelf_value"].sum()), 2),
    }


def household_features(frame, cutoff=None):
    last_day = int(frame["day"].max()) if cutoff is None else cutoff
    history = frame.loc[frame["day"] <= last_day]
    features = history.groupby("household_key").agg(
        last_day=("day", "max"), frequency=("basket_id", "nunique"),
        monetary=("sales_value", "sum"), discount_dependency=("is_discounted", "mean"),
        avg_quantity=("quantity", "mean"), lines=("product_id", "size"),
        category_diversity=("category", "nunique"),
    )
    features["recency"] = (last_day - features.pop("last_day")).astype(float)
    features["average_basket_size"] = features.pop("lines") / features["frequency"]
    visits = history[["household_key", "day"]].drop_duplicates().sort_values(["household_key", "day"])
    visits["interval"] = visits.groupby("household_key")["day"].diff()
    features["purchase_interval"] = visits.groupby("household_key")["interval"].mean()
    features["coupon_line_share"] = history["coupon_disc"].ne(0).groupby(history["household_key"]).mean()
    counts = history.groupby(["household_key", "product_id"]).size()
    features["product_loyalty"] = counts.groupby(level=0).max() / counts.groupby(level=0).sum()
    return features.astype("float64")


def segment_customers(features):
    filled = features.fillna(features.median()).fillna(0)
    scaled = StandardScaler().fit_transform(filled)
    candidates = {f"kmeans_{k}": KMeans(k, n_init=10, random_state=SEED) for k in range(2, 7)}
    candidates.update(hierarchical=AgglomerativeClustering(n_clusters=4), dbscan=DBSCAN(eps=1.25, min_samples=15))
    comparisons, assignments = [], {}
    for name, model in candidates.items():
        labels = model.fit_predict(scaled)
        assignments[name] = labels
        valid = labels != -1
        clusters = len(set(labels[valid]))
        usable = 1 < clusters < int(valid.sum())
        comparisons.append({
            "model": name, "clusters": clusters, "noise": int((~valid).sum()),
            "silhouette": float(silhouette_score(scaled[valid], labels[valid])) if usable else None,
            "davies_bouldin": float(davies_bouldin_score(scaled[valid], labels[valid])) if usable else None,
        })
    comparison = pd.DataFrame(comparisons)
    best = comparison[comparison["model"].str.startswith("kmeans")].sort_values("silhouette").iloc[-1]["model"]
    assigned = features.assign(segment=assignments[best])
    profiles = assigned.groupby("segment").median()
    profiles["households"] = assigned.groupby("segment").size()
    profiles["selected_model"] = best
    return assigned, comparison, profiles.reset_index()


def promotion_windows(frame, snapshot=SNAPSHOT):
    campaigns = pd.read_parquet(snapshot / "campaign_desc.parquet")
    assigned = pd.read_parquet(snapshot / "campaign_table.parquet")
    mapped = pd.read_parquet(snapshot / "coupon.parquet")
    redemptions = pd.read_parquet(snapshot / "coupon_redempt.parquet")
    first, last = int(frame["day"].min()), int(frame["day"].max())
    rng = np.random.default_rng(SEED)
    results = []
    for campaign in campaigns.itertuples(index=False):
        households = pd.Index(assigned.loc[assigned["campaign"].eq(campaign.campaign), "household_key"].unique())
        products = mapped.loc[mapped["campaign"].eq(campaign.campaign), "product_id"].unique()
        if len(products) == 0 or len(households) < 2 or campaign.end_day > last:
            continue
        selected = frame.loc[frame["household_key"].isin(households) & frame["product_id"].isin(products),
                             ["household_key", "day", "sales_value"]]
        during_days = campaign.end_day - campaign.start_day + 1

        def per_household(lo, hi):
            return selected.loc[selected["day"].between(lo, hi)].groupby("household_key")[
                "sales_value"
            ].sum().reindex(households, fill_value=0).to_numpy(dtype=float) / (hi - lo + 1)

        during = per_household(campaign.start_day, campaign.end_day)
        for window in (14, 28, 56):
            if campaign.start_day - window < first or campaign.end_day + window > last:
                continue
            before = per_household(campaign.start_day - window, campaign.start_day - 1)
            after = per_household(campaign.end_day + 1, campaign.end_day + window)
            difference = during - before
            indices = rng.integers(0, len(before), size=(300, len(before)))
            low, high = np.quantile(difference[indices].mean(axis=1), [0.025, 0.975])
            deviation = difference.std(ddof=1)
            redeemed = redemptions.loc[redemptions["campaign"].eq(campaign.campaign), "household_key"]
            results.append({
                "campaign": int(campaign.campaign), "window_days": window, "campaign_days": int(during_days),
                "assigned_households": len(households), "mapped_products": len(products),
                "assigned_households_with_redemption": int(redeemed[redeemed.isin(households)].nunique()),
                "before_daily_sales": before.sum(), "during_daily_sales": during.sum(), "after_daily_sales": after.sum(),
                "during_observed_lift": during.sum() / before.sum() - 1 if before.sum() else None,
                "after_observed_change": after.sum() / before.sum() - 1 if before.sum() else None,
                "descriptive_net_sales_delta": difference.sum() * during_days + (after-before).sum() * window,
                "mean_daily_difference_per_household": difference.mean(),
                "bootstrap_low": low, "bootstrap_high": high,
                "paired_effect_size": float(difference.mean() / deviation) if deviation else None,
                "paired_t_p": float(stats.ttest_rel(during, before).pvalue) if deviation else None,
                "paired_wilcoxon_p": float(stats.wilcoxon(difference).pvalue) if np.any(difference) else None,
            })
    report = pd.DataFrame(results)
    for column in ("paired_t_p", "paired_wilcoxon_p"):
        usable = report[column].notna()
        report.loc[usable, column + "_fdr"] = multipletests(report.loc[usable, column], method="fdr_bh")[1]
    return report


def purchase_events(frame):
    fields = ["household_key", "product_id"]
    eligible = frame.loc[frame["comparable_item"]]
    events = eligible.groupby(fields + ["day"], observed=True, sort=True).agg(
        quantity=("quantity", "sum"), sales_value=("sales_value", "sum"),
        is_discounted=("is_discounted", "max"), category=("category", "first"),
    ).reset_index()
    events = events.sort_values(fields + ["day"]).reset_index(drop=True)
    per_item = events.groupby(fields, observed=True, sort=False)
    events["prev_gap"] = per_item["day"].diff()
    events["next_gap"] = per_item["day"].shift(-1) - events["day"]
    historical_count = per_item.cumcount()
    running = per_item["quantity"].cumsum()
    events["prior_quantity"] = (running - events["quantity"]) / historical_count.replace(0, np.nan)
    mean_gap = (events["day"] - per_item["day"].transform("first")) / historical_count.replace(0, np.nan)
    events["prior_gap"] = ((mean_gap * historical_count - events["prev_gap"]) / (historical_count-1).replace(0, np.nan))
    return events


def stockpiling(events):
    # At least two completed pre-index gaps and an observed repeat purchase.
    review = events.loc[events["prior_gap"].gt(0) & events["prior_quantity"].gt(0) & events["next_gap"].notna()].copy()
    review["quantity_ratio"] = review["quantity"] / review["prior_quantity"]
    review["gap_ratio"] = review["next_gap"] / review["prior_gap"]
    review["stockpiling_score"] = np.log2(review["quantity_ratio"].astype(float)) + np.log2(review["gap_ratio"].astype(float))
    rows = []
    for threshold in (1.25, 1.5, 2.0):
        flagged = review["quantity_ratio"].ge(threshold) & review["gap_ratio"].ge(threshold)
        for discounted, group in review.assign(flagged=flagged).groupby("is_discounted"):
            rows.append({
                "threshold": threshold, "discounted": bool(discounted), "events": len(group),
                "flagged": int(group["flagged"].sum()), "share": float(group["flagged"].mean()),
                "median_next_gap": float(group["next_gap"].median()),
            })
    return review, pd.DataFrame(rows)


def switching(frame):
    eligible = frame.loc[frame["comparable_item"] & frame["manufacturer"].gt(0)]
    # Keep one leading product per household-category-day for an unambiguous transition.
    products = eligible.groupby(["household_key", "category", "day", "product_id", "manufacturer"], observed=True).agg(
        sales=("sales_value", "sum"), quantity=("quantity", "sum"),
    ).reset_index()
    keys = ["household_key", "category", "day"]
    choice = products.sort_values(keys + ["sales", "product_id"], ascending=[True, True, True, False, True]).drop_duplicates(keys)
    grouped = choice.groupby(keys[:2], observed=True)
    choice["prior_product"] = grouped["product_id"].shift()
    choice["prior_manufacturer"] = grouped["manufacturer"].shift()
    choice = choice.loc[choice["prior_product"].notna()].copy()
    choice["product_switched"] = choice["product_id"].ne(choice["prior_product"])
    choice["manufacturer_switched"] = choice["manufacturer"].ne(choice["prior_manufacturer"])
    summary = choice.groupby("category", observed=True).agg(
        transitions=("day", "size"), product_switch_rate=("product_switched", "mean"),
        manufacturer_switch_rate=("manufacturer_switched", "mean"),
    ).reset_index()
    switches = choice.loc[choice["product_switched"]]
    same_maker = switches.loc[~switches["manufacturer_switched"]]
    pairs = same_maker.groupby(["category", "manufacturer", "prior_product", "product_id"], observed=True).size().rename("observed_switches").reset_index()
    return choice, summary.sort_values("transitions", ascending=False), pairs.sort_values("observed_switches", ascending=False)


def basket_affinity(frame, top_products=35):
    from mlxtend.frequent_patterns import apriori, association_rules, fpgrowth

    valid = frame.loc[frame["comparable_item"], ["basket_id", "product_id"]]
    ids = valid["product_id"].value_counts().head(top_products).index
    n_baskets = frame["basket_id"].nunique()
    flags = pd.crosstab(valid.loc[valid["product_id"].isin(ids), "basket_id"],
                        valid.loc[valid["product_id"].isin(ids), "product_id"]).gt(0)
    # The denominator includes baskets containing none of the selected products.
    missing = n_baskets - len(flags)
    flags.index = range(len(flags))
    flags = flags.reindex(range(len(flags) + missing), fill_value=False)
    outputs = {}
    for name, algorithm in (("apriori", apriori), ("fpgrowth", fpgrowth)):
        itemsets = algorithm(flags, min_support=0.003, use_colnames=True, max_len=2)
        rules = association_rules(itemsets, num_itemsets=n_baskets, metric="lift", min_threshold=1)
        columns = ["antecedents", "consequents", "support", "confidence", "lift"]
        rules = rules.sort_values("lift", ascending=False)[columns].head(30).copy()
        for column in columns[:2]:
            rules[column] = rules[column].map(lambda ids: ", ".join(map(str, sorted(ids))))
        outputs[name] = rules
    return outputs
