# Source data model and initial ER diagram

## Scope and status

This is the Phase 1 logical view of the downloaded source files. It is not yet the MySQL physical schema; database constraints, staging tables, cleaned tables, and indexes belong to Phase 3.

The table names, grains, candidate keys, and referential coverage below come from the executed Phase 1 inventory. The source files contain 39,609,514 rows across eight tables. A relationship is called **measured** only when `reports/relationship_checks.csv` contains the corresponding coverage check. Relationships not in that report remain hypotheses for a later validation step.

## Source tables and measured grain

| Source file | Rows | Measured row grain and key status | Business purpose |
|---|---|---|---|
| `transaction_data.csv` | 2,595,732 | Product line within a household basket; no explicit line-level key is supplied | Recorded household purchases and sales |
| `product.csv` | 92,353 | One product; `PRODUCT_ID` is unique | Product hierarchy and attributes |
| `hh_demographic.csv` | 801 | One household with available demographics; `household_key` is unique | Optional household characteristics |
| `campaign_desc.csv` | 30 | One campaign; `CAMPAIGN` is unique | Campaign timing and description |
| `campaign_table.csv` | 7,208 | One household-campaign assignment; `(household_key, CAMPAIGN)` is unique | Campaign assignment bridge |
| `coupon.csv` | 124,548 | Recorded coupon-product-campaign mapping; the proposed composite key repeats 5,164 times | Products eligible for a campaign coupon |
| `coupon_redempt.csv` | 2,318 | One observed household coupon-redemption event; `(household_key, DAY, COUPON_UPC, CAMPAIGN)` is unique | Household coupon use |
| `causal_data.csv` | 36,786,524 | Recorded promotion-state row; `(PRODUCT_ID, STORE_ID, WEEK_NO)` repeats 15,245 times | Display and mailer conditions |

Column name case is preserved as supplied. Python code may standardize names only in the processed layer, never by rewriting the raw files.

## Logical ER diagram

`HOUSEHOLD` in this diagram is a logical entity derived from the 2,500 distinct transacting household keys; it is not a separate source file. Solid relationships have measured 100% referential coverage. Dotted relationships need a grain-resolution rule before they can be used as a single-row lookup.

```mermaid
erDiagram
    HOUSEHOLD ||--o{ TRANSACTION_DATA : "household_key"
    HOUSEHOLD ||--o| HH_DEMOGRAPHIC : "optional demographics: 801 of 2,500"
    HOUSEHOLD ||--o{ CAMPAIGN_TABLE : "1,584 assigned households"
    HOUSEHOLD ||..o{ COUPON_REDEMPT : "household coverage not separately measured"
    PRODUCT ||--o{ TRANSACTION_DATA : "PRODUCT_ID: 100% coverage"
    PRODUCT ||--o{ COUPON : "PRODUCT_ID: 100% coverage"
    PRODUCT ||--o{ CAUSAL_DATA : "PRODUCT_ID: 100% coverage"
    CAMPAIGN_DESC ||--o{ CAMPAIGN_TABLE : "CAMPAIGN: 100% coverage"
    CAMPAIGN_DESC ||--o{ COUPON : "CAMPAIGN: 100% coverage"
    CAMPAIGN_DESC ||..o{ COUPON_REDEMPT : "campaign coverage not separately measured"
    COUPON }o--o{ COUPON_REDEMPT : "COUPON_UPC + CAMPAIGN: covered, mapping is non-unique"
    TRANSACTION_DATA }o..o{ CAUSAL_DATA : "product + store + week; promotion side is non-unique"
```

The diagram does not create separate source tables for store, basket, manufacturer, or category because none exists in the package. Those dimensions may be derived in the later star schema. `HOUSEHOLD` is shown only to avoid the incorrect claim that the optional demographic subset is the parent of all transactions.

## Measured key results

| Table | Candidate key tested | Result and design meaning |
|---|---|---|
| Product | `PRODUCT_ID` | 0 duplicate keys; suitable candidate primary key after Phase 2 validation |
| Campaign description | `CAMPAIGN` | 0 duplicate keys; suitable candidate primary key after Phase 2 validation |
| Household demographics | `household_key` | 0 duplicate keys, but the table covers only 801 of 2,500 transacting households |
| Campaign assignment | `household_key + CAMPAIGN` | 0 duplicate keys; suitable bridge candidate key |
| Coupon mapping | `COUPON_UPC + PRODUCT_ID + CAMPAIGN` | 5,164 duplicate records/key repetitions; not safe as a raw-table primary key |
| Redemption | `household_key + DAY + COUPON_UPC + CAMPAIGN` | 0 duplicate keys in this extract |
| Causal/promotion state | `PRODUCT_ID + STORE_ID + WEEK_NO` | 15,245 repeated combinations despite 0 exact-row duplicates; flags or other row differences must be reconciled |
| Transaction line | no explicit key supplied | retain a staging surrogate row identifier; investigate repeat product occurrences before defining a natural key |

## Relationship explanations

### One-to-one or optional one-to-one

`hh_demographic.csv` is unique by `household_key`, so a transacting household has zero or one demographic row. All 801 demographic household keys occur among the 2,500 transacting households, giving 100% child-to-parent coverage but only 32.04% demographic availability. Analyses that require demographics must disclose this subset restriction.

### One-to-many

The product table is unique by `PRODUCT_ID`. All 92,339 distinct products observed in transactions are present among the 92,353 product-master keys, so the measured transaction-to-product relationship has 100% referential coverage. The causal and coupon product relationships also have 100% measured coverage.

### Many-to-many

Households and campaigns are many-to-many through `campaign_table.csv`: its 7,208 unique assignment rows cover 1,584 transacting households and all 30 campaigns. Coupon and product relationships are also many-to-many through `coupon.csv`, but that raw bridge contains 5,164 exact duplicate records. A bridge must be kept at its own grain and cleaned deliberately before database constraints are applied.

## Measured referential coverage

| Child relationship | Distinct child keys | Orphan keys | Coverage |
|---|---:|---:|---:|
| transaction product to product master | 92,339 | 0 | 100% |
| causal product to product master | 68,377 | 0 | 100% |
| coupon product to product master | 44,133 | 0 | 100% |
| campaign assignment to campaign master | 30 | 0 | 100% |
| coupon mapping to campaign master | 30 | 0 | 100% |
| redemption coupon to coupon mapping | 556 | 0 | 100% |
| redemption coupon-campaign to coupon mapping | 643 | 0 | 100% |
| demographic household to transacting household | 801 | 0 | 100% |
| campaign household to transacting household | 1,584 | 0 | 100% |

Coverage answers whether child keys exist in the proposed parent. It does not prove that the parent side is unique or that a row-level join is one-to-one. For example, every redemption coupon-campaign key is covered, but it can still match multiple eligible products.

## Safe join patterns

### Transaction to product

Join on `PRODUCT_ID`. Product uniqueness and 100% transaction-product coverage are measured. Still reconcile the joined row count and `SALES_VALUE` total so the invariant remains automated.

### Transaction to promotion state

Do not join the raw tables directly even on `PRODUCT_ID + STORE_ID + WEEK_NO`: that combination repeats 15,245 times in `causal_data.csv`. First inspect the repeated groups and create a documented canonical or aggregated promotion-state table. Joining on product alone is even less valid because it ignores store and week.

### Household to campaigns

Do not attach all household transactions to all household campaign assignments. A later analytical rule must consider campaign start/end days, product eligibility, and the difference between assignment and confirmed exposure.

### Redemption to coupon mapping

Join on coupon and campaign where both exist; all 643 observed redemption coupon-campaign combinations are covered by the mapping. Deduplicate the 5,164 repeated raw coupon rows first, then expect one redemption to match multiple eligible products when a coupon covers multiple products. Decide whether the output grain should be redemption-product or redemption event before aggregating.

## Duplicate-producing joins to avoid

| Incomplete join | Why rows multiply | Consequence |
|---|---|---|
| transaction to campaign assignment on household only | one household can have several campaigns | transaction sales repeated per campaign |
| transaction to raw causal data, even on product-store-week | 15,245 promotion-state key repetitions remain unresolved | matched transactions can still multiply |
| transaction to causal data on product only | one product can appear in many stores and weeks | severe line and revenue inflation |
| redemption to raw coupon mapping | 5,164 exact duplicate bridge records plus multi-product eligibility | redemption count and product attribution inflated |
| basket aggregate back to transaction lines | one basket contains many lines | basket totals repeated once per line |

Every analytical join should report input rows, output rows, match rate, orphan rate, and reconciliation of any additive measure such as `SALES_VALUE`.

## Phase 3 design implications

When the MySQL schema is implemented, raw columns should first enter staging tables with minimal coercion and surrogate row identifiers. In particular:

- do not declare the raw coupon composite as a primary key until Phase 2 resolves its 5,164 duplicates;
- do not declare product-store-week as the raw causal primary key until the 15,245 repeated combinations are understood and canonicalized;
- create a household dimension from distinct observed household keys, then attach demographics as optional attributes rather than using the 801-row demographic table as the household universe;
- use validated unique keys for product, campaign, campaign assignment, and redemption, while retaining audit counts;
- keep relative `DAY` and `WEEK_NO` values unless an authoritative calendar mapping is obtained.

The Power BI star schema will likely separate transaction facts, product, household, campaign, coupon, store, and relative-time dimensions. It must not manufacture calendar dates or unsupported relationships.
