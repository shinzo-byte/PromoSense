# Power BI dashboard construction

Use Power BI Desktop on Windows. Import `theme.json` from **View → Themes → Browse for themes**. Use the MySQL connection for the detail model and `AggregateCsv.pq` for validated higher-grain reports from `reports/`. Configure numeric field types before creating measures.

| Page | Main visuals | Slice and interaction |
|---|---|---|
| Executive Overview | Sales, households, baskets, AOV and discounted sales cards. Weekly sales and growth lines. | Relative week and department. Category drill-through. |
| Product Performance | Top and bottom products, category contribution, manufacturer totals and product sales trends. | Commodity hierarchy and manufacturer slicer. Product detail tooltip. |
| Customer Intelligence | Segment sizes, recency–frequency scatter, median spend and discount dependency. | Segment slicer. Keep private household keys out of shared report pages. |
| Promotion Effectiveness | Clustered before/during/after weekly-equivalent sales, window lift, recorded redemptions. | Campaign and 14/28/56-day window slicers. Tooltips show observation coverage. |
| Stockpiling Analysis | Quantity/gap threshold sensitivity, completed repeat gaps, flagged share. | Threshold and recorded-discount slicers. Add observed event counts as tooltips. |
| Product Cannibalization | Category switching rates, within-manufacturer candidates, portfolio sales. | Category and manufacturer slicers. Link a candidate table to product detail. |
| Predictive Analytics | Forecast versus actual and held-out model comparison. | Task and model slicers. Separate PR-AUC and WAPE formats. |
| Business Simulator | What-if discount, demand, cost, budget and elasticity. Incremental profit and ROI cards. | Reset-assumptions bookmark and scenario table with budget status. |

Create a shared navigation button bar and a reset-filter bookmark on each page. Use the report theme consistently. Set negative conditional formats on observed post-promotion change and simulation loss. Add a drill-through target containing product key and trend. Use page tooltips for grain, denominators, and whether a figure is observed or simulated.

Reconcile recorded sales and basket count against [the analytics report](../reports/analytics_overview.json) before publishing. Verify filters and slicers in Power BI Desktop. The project provides model, measure, theme, query, and layout resources on macOS.
