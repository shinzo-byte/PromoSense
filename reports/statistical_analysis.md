# Statistical interpretation

The [promotion window results](promotion_windows.csv) report during and post observations relative to a fixed before window. Zero-sale household periods remain in the denominator. Bootstrap intervals resample assigned households. The paired tests examine within-household pre/during differences. False discovery rate adjustment addresses multiple comparisons within those test families.

The [retail checks](retail_statistical_checks.json) include a paired household median gap comparison, a Mann–Whitney comparison between disjoint household groups, and a descriptive event-level chi-square check. Repeated purchase events can violate independence, and exclusively discounted versus other observed cohorts can differ systematically.

The [portfolio screen](portfolio_pair_screen.csv) contains a two-window sales comparison and cross-price regression coefficients for pairs with enough observations and price variation. Associations can reflect seasonality, changes in product mix, stockout patterns, or store composition. The rates are suitable for choosing investigations and experiment hypotheses.
