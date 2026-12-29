# PromoSense metric definitions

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
