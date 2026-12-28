# PromoSense business problem

## Why this project exists

FMCG and retail companies use discounts, coupons, displays, mailers, and campaigns to encourage purchases. A sales spike during an offer looks positive, but the spike alone does not prove that the offer created new demand or profit.

PromoSense is designed to separate three questions that are often mixed together:

1. **Promotion effectiveness:** Did the promotion create sales that probably would not have happened at that time without the promotion?
2. **Customer stockpiling:** Did shoppers buy extra during the promotion and then wait longer before buying again?
3. **Product cannibalization:** Did one product gain sales partly because shoppers moved away from another product in the same portfolio?

The project uses anonymized retail records from the Dunnhumby Complete Journey dataset. It does not claim that an anonymized product or manufacturer represents a named real company.

## Problem 1: promotion effectiveness

### Simple explanation

A promotion can increase observed sales for several different reasons:

- new customers buy the product;
- existing customers buy more than usual;
- customers buy earlier than usual;
- customers switch from another product;
- a seasonal event raises demand even without the promotion.

The business needs to know which explanation is supported before repeating the offer.

### Decisions this analysis can support

- Which campaign and product combinations deserve deeper evaluation?
- How did sales change before, during, and after a promotion?
- Were coupon redemptions concentrated among particular households or categories?
- Did the post-promotion period show a decline that offsets part of the promotion-week increase?

Observed differences are not automatically causal effects. A defensible causal claim requires a valid comparison group, comparable time periods, and assumptions that can be tested or clearly stated.

## Problem 2: customer stockpiling

### Simple explanation

Stockpiling means buying more than normal during an offer and using that inventory over a longer period. For example, a household that usually buys one unit every four weeks may buy three units during a discount and not return to the category for ten weeks.

PromoSense will later compare each household with its own history by measuring:

- typical purchase quantity;
- quantity purchased under promotional conditions;
- typical time between category purchases;
- time until the next purchase after a large promotional basket;
- sales in the weeks following a promotion.

A stockpiling score will be a transparent analytical indicator, not verified ground truth about a household's intent.

### Decisions this analysis can support

- Which promotion designs may shift demand forward instead of creating demand?
- Which customer groups buy unusually large promotional quantities?
- How long should the business observe sales after an offer before judging it?

## Problem 3: product cannibalization

### Simple explanation

Cannibalization happens when growth for one product is associated with decline for another product in the same portfolio. Product A selling more does not guarantee that total manufacturer sales increased by the same amount.

PromoSense will later study household switching, product and manufacturer sales over time, promotional overlap, and portfolio-level change. Association rules can show products bought in related contexts, but they cannot prove that one product caused another product's decline.

### Decisions this analysis can support

- Which product pairs require a substitution investigation?
- Did a manufacturer gain portfolio sales or mainly redistribute sales between its products?
- Which households appear to switch products or manufacturers between category purchases?

The first observed sale in the dataset is not treated as a verified launch date.

## What Phase 1 establishes

Phase 1 does not estimate promotional lift or train a model. It establishes the evidence foundation:

- reproducible dataset acquisition;
- an inventory of the actual source files;
- table grain, candidate keys, and relationships;
- missing-value, duplicate, and referential-integrity observations;
- a data dictionary;
- an entity relationship diagram;
- a documented list of questions the dataset can and cannot answer.

This foundation matters because a wrong join can inflate revenue and make every later chart or model misleading.

## Question answerability

| Question | Data support in principle | Important limitation |
|---|---|---|
| What did households buy, where, and on which dataset day? | Direct transaction records | `DAY` is an indexed dataset day unless an authoritative calendar mapping is found |
| Which products and categories generated recorded sales? | Transactions joined to the product master | Product and manufacturer identifiers are anonymized |
| Which households were assigned to recorded campaigns? | Campaign assignment records | Assignment does not necessarily prove that a person noticed an offer |
| Which coupons were redeemed? | Coupon redemption records | Redemption is not the same as all exposure or eligibility |
| Were display or mailer conditions recorded for a product-store-week? | Causal/promotion-state records | The meaning and coverage of each code must be validated |
| Did a promotion cause incremental sales? | Partly supported | Requires a defensible counterfactual and causal assumptions |
| Was a promotion profitable? | Not directly supported | Product cost, margin, and campaign cost require a separate labeled assumptions file |
| Why did an individual customer choose a product? | Not supported as a fact | Transactions record behaviour, not motivation |
| Did a product launch cannibalize another product? | Not directly supported | A verified launch date is not supplied by the transaction history alone |

## Why these Phase 1 technologies are used

- **Python and pandas:** repeatable inspection of millions of records, with chunked processing for large files.
- **Jupyter Notebook:** combines executable analysis, visible outputs, and simple explanations for learning and review.
- **CSV reports and Markdown:** easy to audit in GitHub and usable by people without specialist software.
- **Git and GitHub:** preserve a reviewable history of code and documentation while excluding raw data and secrets.
- **Mermaid ER diagram:** keeps the initial relationship diagram as text that can be version controlled.
- **KaggleHub/public Kaggle API:** makes data acquisition reproducible without storing credentials in the repository.

MySQL, Power BI, machine learning, deep learning, RAG, and the application layers belong to later phases. They are not presented as completed in Phase 1.
