# Assumptions and evidence rules

This document prevents assumptions from being mistaken for observations. It will be updated when later phases add validated evidence.

## Evidence labels

PromoSense uses the following labels in documentation and reports:

- **Observed:** calculated directly from the downloaded source files.
- **Inferred:** a reasonable interpretation supported by column names and measured relationships, but not explicitly defined by the source owner.
- **Assumed for simulation:** a configurable value introduced because the dataset does not contain it.
- **Unsupported:** a question the available data cannot answer reliably.

Numbers are not called results until the relevant code has been executed successfully.

## Phase 1 assumptions and limitations

### Identifiers are anonymous

`household_key`, `PRODUCT_ID`, `MANUFACTURER`, `STORE_ID`, campaign identifiers, and coupon identifiers are treated as anonymous analytical keys. They must not be mapped to a named person, brand, retailer, or real manufacturer without an authoritative source.

### Dataset time is relative

`DAY` and `WEEK_NO` are treated as indexed time values. Calendar month, public holiday, and real-world event claims are unsupported unless a reliable date mapping is later documented.

### A record is not automatically a unique business event

Column names do not prove uniqueness. Candidate keys are accepted only after duplicate counts are measured. For example:

- a basket can contain multiple transaction lines;
- one coupon can map to multiple products;
- one household can be assigned to multiple campaigns;
- one product can appear in many stores and weeks.

### Campaign assignment is not guaranteed exposure

A household-campaign record shows a recorded assignment or association. It does not prove that the household saw, read, or remembered the campaign. Coupon redemption proves a recorded redemption event, not every earlier exposure.

### Promotion flags need definition checks

Display, mailer, retail discount, coupon discount, and coupon match discount fields will be profiled before they are used. A non-zero discount is not automatically equivalent to one specific promotion type.

### Recorded sales require reconciliation

Later phases must investigate whether `SALES_VALUE` is net of recorded discounts and how negative quantities or sales values represent returns, corrections, or other activity. Discounts must not be subtracted twice.

### Correlation is not causation

A sales increase during a campaign can coincide with seasonality, customer selection, product availability, or other changes. PromoSense will use causal language only when the treatment, comparison group, timing, and assumptions justify it.

### First observed sale is not a launch date

The data may begin after a product was launched or may not capture every store. The first transaction seen for a product is therefore called its first observed sale, not its launch.

### Stockpiling and switching labels are analytical indicators

Future stockpiling and switching labels will be based on transparent behaviour rules or predictive targets. They do not reveal a shopper's private intention and will not be presented as verified ground truth.

### Financial inputs are separate simulation assumptions

Product cost, gross margin, campaign expense, media cost, and similar financial inputs are not invented as historical facts. When needed, they will live in `configs/financial_assumptions.yaml`, remain adjustable, and be shown beside every simulated result.

## Data and licensing rules

- The source dataset is downloaded from the Kaggle page named in the project README.
- Raw source files remain unchanged under `data/raw/`.
- Raw data, Kaggle credentials, API keys, environment files, and large generated artifacts are excluded from Git.
- The project's code license does not replace or change the dataset's own license terms.
- Aggregate metadata can be committed; raw-record samples are committed only when redistribution terms clearly allow it and privacy risk is acceptable.

## Rules for changing an assumption

An assumption may be promoted to an observation only when all of the following are recorded:

1. the source file and columns used;
2. the calculation or validation rule;
3. the executed result;
4. any exceptions or orphan records;
5. the date or code version that produced the result.
