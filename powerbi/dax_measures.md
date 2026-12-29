# DAX measures

Use the detailed `Transaction` import for distinct counts over multiple weeks or categories.

```dax
Recorded Sales = SUM('Transaction'[sales_value])
Raw Quantity = SUM('Transaction'[quantity])
Baskets = DISTINCTCOUNT('Transaction'[basket_id])
Households = DISTINCTCOUNT('Transaction'[household_key])
Transaction Lines = COUNTROWS('Transaction')
Average Order Value = DIVIDE([Recorded Sales], [Baskets])
Lines per Basket = DIVIDE([Transaction Lines], [Baskets])
Discounted Line Sales = CALCULATE([Recorded Sales], 'Transaction'[is_discounted] = 1)
Discounted Sales Share = DIVIDE([Discounted Line Sales], [Recorded Sales])
Estimated Customer Paid = [Recorded Sales] + SUM('Transaction'[coupon_disc])
Regular Shelf Value = [Recorded Sales] - SUM('Transaction'[retail_disc]) - SUM('Transaction'[coupon_match_disc])
Category Sales Share = DIVIDE([Recorded Sales], CALCULATE([Recorded Sales], REMOVEFILTERS('Product'[commodity_desc])))
Previous Week Sales =
VAR ObservedWeek = SELECTEDVALUE('RelativeDay'[week_no])
RETURN IF(NOT ISBLANK(ObservedWeek),
    CALCULATE([Recorded Sales], FILTER(ALL('RelativeDay'), 'RelativeDay'[week_no] = ObservedWeek - 1)))
Week over Week Growth = DIVIDE([Recorded Sales] - [Previous Week Sales], [Previous Week Sales])
Stockpiling Review Share = DIVIDE(SUM('StockpilingSensitivity'[flagged]), SUM('StockpilingSensitivity'[events]))
Weighted Manufacturer Switch Rate =
DIVIDE(SUMX('CategorySwitching', [transitions] * [manufacturer_switch_rate]), SUM('CategorySwitching'[transitions]))
Forecast MAE = AVERAGEX('Forecast', ABS([actual] - [prediction]))
Forecast WAPE = DIVIDE(SUMX('Forecast', ABS([actual] - [prediction])), SUMX('Forecast', ABS([actual])))
```

Recorded Sales represents retailer receipts. The quantity is a source measure spanning heterogeneous units. Baskets and Households count distinct keys under the current filters. Average Order Value divides receipts by baskets. Lines per Basket divides recorded lines by baskets. Discounted Line Sales uses the cent-based source adjustment flag. Category Sales Share removes only the commodity filter. Previous Week Sales evaluates a single selected week. Switch Rate weights each category by observed transitions. Forecast MAE and WAPE apply to the weekly series displayed in the evaluation export.

For the simulator, bind Power BI what-if parameter values to the following measures and display the selected assumptions. Define Expected Demand, Price, Unit Cost, Elasticity, Budget, Discount and Campaign Cost as numeric parameters. Profitability is simulated.

```dax
Scenario Units = [Expected Demand Value] * POWER(1 - [Discount Value], [Elasticity Value])
Scenario Revenue = [Scenario Units] * [Price Value] * (1 - [Discount Value])
Scenario Profit = [Scenario Revenue] - [Scenario Units] * [Unit Cost Value] - IF([Discount Value] > 0, [Campaign Cost Value], 0)
Baseline Profit = [Expected Demand Value] * ([Price Value] - [Unit Cost Value])
Scenario Investment = IF([Discount Value] > 0, [Campaign Cost Value] + [Scenario Units] * [Price Value] * [Discount Value], 0)
Incremental Profit = [Scenario Profit] - [Baseline Profit]
Scenario ROI = DIVIDE([Incremental Profit], [Scenario Investment])
Budget Status = IF([Scenario Investment] <= [Budget Value], "Within budget", "Over budget")
```
