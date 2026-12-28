# Phase 1 learning notes

## Start with grain

**Grain** means what one row represents. Before joining or aggregating a table, state its grain in one sentence.

Measured examples from the actual files:

- a transaction row represents one product line within a basket, although no explicit line key is supplied;
- a product row describes one unique product identifier;
- a campaign-table row uniquely associates one household with one campaign;
- a coupon row records a coupon-product-campaign mapping, but 5,164 records repeat the proposed composite key exactly;
- a causal-data row records a promotion state, but product-store-week is not unique and repeats 15,245 times.

The last two findings are a useful reminder: an expected business grain is not a database key until uniqueness is measured.

If table grain is misunderstood, totals can be multiplied. For example, joining basket-level revenue back to every line in the same basket and summing it repeats the basket total once per line.

## Business entities in simple English

| Entity | Meaning in PromoSense | Observed identifier or field |
|---|---|---|
| Household | An anonymized shopper household whose behaviour can be followed over time | `household_key` |
| Transaction line | One recorded product entry in a shopping basket | a composite of basket, product, and possibly line occurrence |
| Basket | A shopping visit or purchase event containing one or more product lines | `BASKET_ID` |
| Product | A sellable item described in the product master | `PRODUCT_ID` |
| Manufacturer | An anonymized code grouping products by maker | `MANUFACTURER` |
| Store | The location code where a basket was recorded | `STORE_ID` |
| Campaign | A marketing activity with an identifier and recorded start/end dataset days | `CAMPAIGN` |
| Promotion | A sales condition such as a display, mailer, retail discount, or coupon; exact codes require validation | promotion and discount fields across source tables |
| Coupon | An offer code that can be associated with products and campaigns | `COUPON_UPC` |
| Coupon redemption | A recorded event in which a household used a coupon | household, day, coupon, and campaign fields |
| Product category | A merchandise grouping used to compare related products | department, commodity, and sub-commodity fields |

## Keys

- A **candidate key** is a column or column set that might uniquely identify rows.
- A **primary key** is the candidate key chosen to identify rows in a designed database.
- A **foreign key** links a value to a key in another table.
- A **composite key** uses more than one column.

A column named `ID` is not automatically unique. Phase 1 measures nulls and duplicates before proposing database constraints.

## Relationship types

### One-to-one

One row in table A matches at most one row in table B. The demographic table is unique by household, and all 801 of its household keys occur among the 2,500 transacting households. A transacting household therefore has zero or one available demographic row; only 32.04% have that enrichment.

### One-to-many

One parent row can match many child rows. The product master is unique by product, and all 92,339 distinct transaction products exist among its 92,353 keys. One product can therefore match many transaction lines without an orphan product key in this extract.

### Many-to-many

Many rows on both sides are connected through a bridge table. The 7,208 unique campaign-assignment rows connect 1,584 transacting households with all 30 campaigns: one campaign can include many households, and one household can be included in multiple campaigns.

## Join hazards

### Joining at an incomplete key

Joining the promotion-state table to transactions on product alone repeats a transaction for every store and week recorded for that product. Even the full product-store-week combination is not unique in the raw file: 15,245 combinations repeat. Phase 2 must reconcile those rows before the promotion state can be used as a single-row lookup.

### Joining campaign assignment on household alone

A household may have multiple campaigns. Joining every transaction for that household to every assignment makes one transaction appear once per campaign. Time and eligibility logic are needed.

### Joining redemption to coupon mappings on coupon alone

One coupon code may map to multiple products or campaigns, and the raw mapping contains 5,164 exact duplicate records. Deduplicate only with a documented Phase 2 rule, use coupon plus campaign where available, and decide whether the analysis is at redemption, coupon-product, or transaction grain.

### Counting baskets after a line-level join

Use `nunique(BASKET_ID)` for basket count at transaction-line grain. A simple row count measures lines, not baskets.

## Referential integrity

A referential-integrity check asks whether child keys exist in the proposed parent table. For example:

1. collect distinct product identifiers from transactions;
2. compare them with distinct product identifiers in the product master;
3. report unmatched identifiers and the affected row count;
4. do not silently drop the unmatched rows.

An orphan does not always mean corrupt data. It may reflect incomplete coverage, a different business meaning, or a source extract boundary.

## Missing values and duplicates

- **Missing value:** no recorded value. It may mean unknown, not applicable, not captured, or data loss.
- **Exact duplicate:** every compared column has the same value in two or more rows.
- **Duplicate candidate key:** key columns repeat even when another field differs.

These cases answer different questions and should be reported separately.

## Why chunking matters

CSV is row-oriented text. pandas normally creates in-memory objects that can use substantially more memory than the file size. Chunking lets the code profile a large file a portion at a time. Later, Parquet will improve repeated analytical reads because it is typed, compressed, and column-oriented, but raw CSV remains unchanged for traceability.

## Notebook workflow

The Phase 1 notebook follows this pattern:

1. **Input:** locate the repository and raw files.
2. **Processing:** call reusable loaders and profiling functions.
3. **Output:** display verified shapes, columns, samples, quality summaries, and relationships.
4. **Meaning:** explain what each output tells the business and what it cannot prove.

Keeping complex logic in `src/` makes the notebook educational without duplicating production code.

## Common mistakes

- assuming a column is a key because its name ends in `ID`;
- summing sales after a many-to-many join;
- interpreting relative `DAY` values as calendar dates;
- treating assignment as confirmed campaign exposure;
- treating a coupon redemption as the complete eligible population;
- labeling the first observed product sale as a launch;
- calling a heuristic stockpiling flag ground truth;
- publishing raw data or credentials in Git;
- reporting expected row counts as executed results;
- starting cleaning before preserving an unchanged raw copy.
