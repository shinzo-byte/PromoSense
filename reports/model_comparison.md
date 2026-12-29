# Held-out model comparison

## Model targets and results

| Task | Selected estimator | Held-out metric | Result |
|---|---|---|---:|
| next_purchase | median | mae | 14.9828 |
| redemption | lightgbm | pr_auc | 0.4713 |
| sales | random_forest | mae | 5.9987 |
| switching | random_forest | pr_auc | 0.8262 |

## Target definitions

- **redemption** — Any recorded redemption during an assigned campaign. This is a campaign-level target rather than verified individual coupon exposure.
- **sales** — Weekly units on observed non-discounted product-weeks. This evaluates an observational baseline proxy, with no causal attribution.
- **switching** — Whether the next primary product changes within the household's category.
- **next_purchase** — Observed return gap for the same household and product. Right-censored outcomes are excluded.

## Neural experiments

- **ann** — Held-out PR-AUC 0.4458. Compare the recurrent models to the visit baseline on the same target.
- **lstm** — Held-out PR-AUC 0.9409. Compare the recurrent models to the visit baseline on the same target.
- **gru** — Held-out PR-AUC 0.9410. Compare the recurrent models to the visit baseline on the same target.
- **visit_last_event_logistic** — Held-out PR-AUC 0.9292. Compare the recurrent models to the visit baseline on the same target.
- **Product embedding** — Held-out basket hit@10 0.0421. The neighbors summarize co-basket context with limited held-out retrieval quality.
- **Category recommender GRU** — Held-out hit@5 0.6107 versus 0.5038 for the popularity baseline. Evaluation covers the training-era top-category vocabulary.
