# Power BI semantic model

The local detail model uses `fact_transaction` as one recorded transaction line. Relate `dim_relative_day[day]`, `dim_product[product_id]` and `dim_store[store_id]` from one to many using single-direction filters. Add `dim_household` only for a restricted local model. An executive model can use the aggregate views and omit household keys entirely.

| Query | Grain | Join or filter |
|---|---|---|
| Transaction | One recorded line | Foreign keys to RelativeDay, Product, Store and optional Household |
| RelativeDay | One observed dataset day | Sort Day by numerical index. Use source Week No. |
| Product | One product | Department, commodity and sub-commodity hierarchy |
| Store | One store | Anonymized store code |
| WeeklySales | One dataset week | Relate to a distinct Week axis if aggregate mode is used |
| WeeklyCategorySales | One week and category | Separate additive sales dataset. Its basket counts can overlap across categories. |
| CustomerSegments | One segment | Published medians and segment sizes |
| PromotionWindows | One campaign and window size | Filter to a single window size before comparing campaigns |
| StockpilingSensitivity | One threshold and discount flag | Compare observed repeat-purchase cohorts |
| CategorySwitching | One category | Keep transitions and switch rates at their output grain |
| Forecast | One evaluation week | Forecast and actual cover the evaluated non-discount proxy only |

Do not join the campaign bridge directly to Transaction on household. Use the campaign evidence tables. The promotion-state grain can repeat on product–store–week. The SQL promotion-state key view aggregates flags explicitly and records the underlying row count.

Relative day is a numeric index. Calendar month, holiday, and date intelligence require a confirmed date mapping. Display study weeks directly.
