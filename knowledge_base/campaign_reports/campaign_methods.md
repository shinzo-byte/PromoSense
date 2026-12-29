# Campaign questions

## Assignment and redemption

Campaign assignment is observed at household and campaign grain. Individual offer receipt and coupon-by-household exposure are not verified. Use the recorded assigned household cohort when calculating campaign reach and a campaign-level any-redemption share. Count a household only once per campaign for this share.

## Promotion windows and causal validity

The descriptive method compares daily sales on mapped products for assigned households across pre, campaign and post windows. The bootstrap unit is the assigned household. The paired t-test and Wilcoxon signed-rank test evaluate household-level differences. False discovery rate adjustment is applied within test families. Those tests do not remove confounding from nonrandom exposure, seasonality, or overlapping campaigns. A causal uplift model would need treatment and comparison evidence.
