#!/usr/bin/env python3
"""Write readable, measured reports and source passages for the evidence index."""

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
KNOWLEDGE = ROOT / "knowledge_base"


def data(name):
    return json.loads((REPORTS / name).read_text())


def write(path, text):
    path.write_text(text.rstrip()+"\n", encoding="utf-8")


if __name__ == "__main__":
    metrics = data("analytics_overview.json")
    models = data("model_evaluation.json")
    deep = data("deep_learning_evaluation.json")
    with (REPORTS/"stockpiling_sensitivity.csv").open() as file:
        results = list(csv.DictReader(file))
    current = {row["discounted"]:row for row in results if float(row["threshold"])==1.5}
    with (REPORTS/"promotion_windows.csv").open() as file:
        promos = list(csv.DictReader(file))
    fourteen = [row for row in promos if int(row["window_days"])==14]
    candidates = [row for row in fourteen if row["during_observed_lift"] and float(row["during_observed_lift"])>0]
    high = max(candidates, key=lambda row:float(row["during_observed_lift"])) if candidates else None
    reversal = sum(float(row["after_observed_change"])<0 for row in candidates if row["after_observed_change"])
    summary = f"""# PromoSense retail evidence

## Retail sales and basket economics

The Complete Journey extract contains {metrics['transaction_lines']:,} transaction lines, {metrics['households']:,} transacting households and {metrics['baskets']:,} baskets. Retailer recorded sales total ${metrics['recorded_sales']:,.2f}. Average basket value is ${metrics['average_basket_value']:.2f}. Discounted lines account for {metrics['discounted_line_sales_share']:.2%} of recorded sales. `SALES_VALUE` is retailer receipts. Basket-level estimated customer paid is ${metrics['estimated_customer_paid']:,.2f} across the extract. The transaction extract covers relative days 1–711 and weeks 1–102.

## Promotion coverage

There are {len(promos)} fully observed campaign and window combinations at 14, 28 and 56 days. The comparison covers campaign-assigned households and coupon-mapped products. For the 14-day reference windows, {len(candidates)} campaigns showed a positive during-campaign sales difference. Among those, {reversal} had post-window daily sales below their pre-window reference. These descriptive patterns help prioritize review. Selection, seasonality and overlapping campaigns prevent interpreting the differences as incremental causal sales.

## Stockpiling sensitivity

At the 1.5 ratio threshold, {int(current['True']['flagged']):,} of {int(current['True']['events']):,} discounted household–product purchase-day events met the quantity and next-gap criteria ({float(current['True']['share']):.2%}). The corresponding rate for non-discounted events was {float(current['False']['share']):.2%}. The observation applies to repeat purchasers with enough history and an observed follow-up. The score cannot verify intent and misses right-censored repeat intervals.

## Product switching

Among {metrics['observed_category_transitions']:,} observed transitions between the primary products on successive household–category purchase-days, {metrics['manufacturer_switch_rate']:.2%} crossed manufacturer codes. The supplier and product IDs are anonymized. Within-manufacturer switching highlights candidates for portfolio review. Co-basket support or a switching count cannot estimate a causal cannibalization rate.

## Business decisions and limitations

Evaluate promotional outcomes over a follow-up period and compare regular shelf value, retailer receipts, and basket customer-paid estimates using consistent signs. A repeat test with a defensible control group would improve incrementality estimates. Product cost, media spend, true offer exposure, launch dates and out-of-retailer shopping would improve the decision. Simulation outputs depend on user-supplied financial and demand assumptions.
"""
    if high:
        summary += f"""
## One campaign for review

Campaign {int(high['campaign'])} had the largest positive observed sales difference relative to its 14-day pre-window among the fully observed 14-day comparisons ({float(high['during_observed_lift']):.2%}). The ranking compares observed daily sales of mapped products. It can favor low pre-period baselines and does not establish profitability or causal lift.
"""
    write(REPORTS/"business_report.md", summary)
    write(KNOWLEDGE/"campaign_reports"/"campaign_methods.md", """# Campaign questions

## Assignment and redemption

Campaign assignment is observed at household and campaign grain. Individual offer receipt and coupon-by-household exposure are not verified. Use the recorded assigned household cohort when calculating campaign reach and a campaign-level any-redemption share. Count a household only once per campaign for this share.

## Promotion windows and causal validity

The descriptive method compares daily sales on mapped products for assigned households across pre, campaign and post windows. The bootstrap unit is the assigned household. The paired t-test and Wilcoxon signed-rank test evaluate household-level differences. False discovery rate adjustment is applied within test families. Those tests do not remove confounding from nonrandom exposure, seasonality, or overlapping campaigns. A causal uplift model would need treatment and comparison evidence.
""")
    write(KNOWLEDGE/"metric_definitions"/"retail_metrics.md", """# PromoSense metric definitions

## Average order value and basket size

Average order value is recorded sales divided by distinct baskets. Lines per basket is recorded transaction lines divided by distinct baskets. Use distinct basket counts under the same filters. A transaction row is one product line. Several rows can share a checkout ID.

## Discount and retailer receipts

Retailer recorded sales are the sum of SALES_VALUE. Estimated customer paid equals SALES_VALUE plus COUPON_DISC. Regular shelf value equals SALES_VALUE minus RETAIL_DISC minus COUPON_MATCH_DISC. Coupon and loyalty adjustments follow the source sign convention. Some coupon-only lines affect basket totals without physical sales. Discounted line sales share is retailer receipts on lines with a nonzero cent-level discount divided by overall retailer receipts.

## Recency frequency and monetary value

Recency is the number of dataset days since the last observed purchase at the reference day. Frequency counts distinct baskets. Monetary value sums historical retailer receipts. Customer segmentation is unsupervised. The silhouette score compares within-cluster cohesion with separation across clusters. A high silhouette by itself does not imply a useful campaign strategy.

## Stockpiling and product switching

Stockpiling indicators compare the quantity of a current purchase and the subsequent repeat gap to the same household's product history. Threshold sensitivity changes the number flagged. Product switching measures the change in the primary observed product between two household and category purchase days. Manufacturer switching uses the maker code for this change.

## ROI and profit scenarios

Profit in a simulated discount scenario is discounted revenue less estimated unit cost and campaign cost. Incremental profit subtracts the no-promotion baseline. Estimated ROI divides incremental profit by campaign cost and price concession. This dataset lacks historical cost and margin inputs.
""")
    lines = ["# Held-out model comparison","","## Model targets and results","",
             "| Task | Selected estimator | Held-out metric | Result |","|---|---|---|---:|"]
    descriptions = {
        "redemption":"Any recorded redemption during an assigned campaign. This is a campaign-level target rather than verified individual coupon exposure.",
        "sales":"Weekly units on observed non-discounted product-weeks. This evaluates an observational baseline proxy, with no causal attribution.",
        "switching":"Whether the next primary product changes within the household's category.",
        "next_purchase":"Observed return gap for the same household and product. Right-censored outcomes are excluded.",
    }
    for task,row in models.items():
        result = next(item["test"] for item in row["comparison"] if item["model"]==row["selected"])
        metric = "pr_auc" if row["classification"] else "mae"
        lines.append(f"| {task} | {row['selected']} | {metric} | {result[metric]:.4f} |")
    lines.extend(["","## Target definitions",""])
    lines.extend(f"- **{task}** — {description}" for task,description in descriptions.items())
    lines.extend(["","## Neural experiments",""])
    for task in ("ann","lstm","gru","visit_last_event_logistic"):
        row = deep[task].get("test",deep[task])
        lines.append(f"- **{task}** — Held-out PR-AUC {row['pr_auc']:.4f}. Compare the recurrent models to the visit baseline on the same target.")
    lines.append(f"- **Product embedding** — Held-out basket hit@10 {deep['product_embeddings']['held_out_hit_at_10']:.4f}. The neighbors summarize co-basket context with limited held-out retrieval quality.")
    if "category_recommendation_gru" in deep:
        rec=deep["category_recommendation_gru"]
        lines.append(f"- **Category recommender GRU** — Held-out hit@5 {rec['test']['hit_at_5']:.4f} versus {rec['popularity_baseline']['hit_at_5']:.4f} for the popularity baseline. Evaluation covers the training-era top-category vocabulary.")
    write(REPORTS/"model_comparison.md", "\n".join(lines))
    write(KNOWLEDGE/"model_reports"/"validation.md", """# Prediction validation

## Chronological validation

Training cutoffs are earlier than validation cutoffs, which are earlier than test cutoffs. Outcomes that are not yet observed at a split boundary are purged from the preceding phase. Imputation and scaling fit only on training inputs. The model is selected on validation results. Test metrics describe held-out prediction performance.

## Interpreting results

PR-AUC is average precision and is useful when positive events are uncommon. Brier score measures squared probability errors. MAE is mean absolute prediction error, and WAPE divides total absolute error by total observed magnitude. A SHAP contribution describes how the fitted model uses a feature and cannot show that changing the feature causes a business outcome.
""")
