# Phase 2 · Cleaning decisions

The pipeline creates eight Parquet and eight CSV exports from the checksummed version 1 source. It writes into a new directory and checks all eight raw fingerprints again before publishing the local snapshot.

| Check | Executed result |
|---|---:|
| Transaction lines retained | 2,595,732 |
| Exact repeated coupon mappings removed | 5,164 |
| Clean coupon mappings | 119,384 |
| Promotion-state rows retained | 36,786,524 |
| Product text placeholders converted to null | 30,652 |
| Invalid checkout times | 0 |
| Day/week mismatches | 0 |
| Negative quantities or sales | 0 |
| Zero quantities | 14,466 |
| Zero sales values | 18,879 |
| Positive discount values at cent precision | 10 |
| Positive raw discount values that round to zero | 26 |
| Recorded sales reconciled before and after | $8,057,463.08 |

The [machine-readable audit](../reports/phase2_quality.json) records per-column nulls, memory estimates, Parquet sizes, output types, relationship counts, and input checksums.

## Transformation decisions

1. Normalize headers to snake case and validate the source layout. Keep data row numbers as traceable identifiers where a source natural key is absent or repeats.
2. Strip surrounding text whitespace and map blank and explicit null placeholders to missing. Retain source-coded categories such as `Unknown` and `None/Unknown`. The numeric value 999 appears in real ID domains and remains an ID.
3. Remove only repeated complete coupon mappings. The coupon and campaign can still cover multiple products. Keep every promotion-state record, including repeated product–store–week keys with different flags.
4. Retain relative days and weeks plus the source checkout time. Parse the checkout time into minutes since midnight. The observed relative-week convention is `floor((day+1)/7)+1`.
5. Keep zero quantities and unusual values for investigation. Coupon-only receipt lines can carry credits without a physical item. Large raw quantities concentrate in gasoline-coded merchandise and cannot all be interpreted as packaged units.
6. Flag values above the absolute 99.9th percentile. The quantity threshold was 16,945 and the recorded sales threshold was $45.47. These review thresholds describe the full historical extract and do not enter the prediction feature pipelines.
7. Keep all source monetary values. Use cent-rounded values for sign and zero tests. The 26 near-zero positive adjustments become zero for flags while retaining their source representation in the output.

## Recorded sales and discounts

The original user guide defines `SALES_VALUE` as what the retailer receives. Loyalty discounts and retailer coupon matching are reflected in that amount. Manufacturer coupon reimbursement explains why retailer receipts can differ from customer cash paid. With the source's negative discount signs use the formulas below. [dunnhumby Source Files](https://www.dunnhumby.com/source-files/) · [Complete Journey User Guide, p. 4](https://raw.githubusercontent.com/Lanbig/CSC465-visualization-project/master/Dataset/dunnhumby%20-%20The%20Complete%20Journey%20User%20Guide.pdf)

| Metric | Formula | Level for interpretation |
|---|---|---|
| Retailer recorded sales | `SALES_VALUE` | Line or aggregated |
| Regular shelf value proxy | `SALES_VALUE - RETAIL_DISC - COUPON_MATCH_DISC` | Aggregate or quantity-positive product line with valid units |
| Estimated customer paid | `SALES_VALUE + COUPON_DISC` | Prefer basket level because some receipts have separate coupon entries |
| Recorded customer savings | `-(RETAIL_DISC + COUPON_DISC + COUPON_MATCH_DISC)` | Prefer basket level |

Estimated customer paid was negative in 26 baskets. These are review cases. The extract does not supply payment or return labels that explain every such basket.

## Reproduce and interview

```bash
python scripts/download_dataset.py
python scripts/clean_dataset.py
python -m pytest -q
```

- **Why preserve the source file?** It lets a reviewer distinguish an input record from a cleaning decision and rerun a rule later.
- **Why skip arbitrary deduplication of promotion-state keys?** The differing mailer or display conditions can be real. Discarding one changes exposure evidence.
- **How did sales reconciliation work?** Every cleaned transaction amount and quantity was checked against the source row before export.
- **Why report memory and file size separately?** One describes column storage in the expected in-memory representation. The other describes a compressed file on disk.
