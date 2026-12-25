# Data notice

## Source
The analysis uses the dataset supplied with the assessment ("Zippto Night Owl dataset v1.1").
Its README describes it as "India AI Open, Round 2, Data Analyst (Build)".

## Terms
The dataset's README and questions file state **no licence, redistribution or
confidentiality terms**. Silence is not permission, so the terms are treated as unclear.

## Organisers' reply
I asked whether derived analytical tables, rather than the raw dataset, could be committed.
The reply was:

> "Could you please check the instructions provided for the assignment and see if there is
> any specific mention regarding the use or sharing of derived analytical tables? We
> encourage you to refer to the given guidelines and use your understanding to assess this.
> The instructions should help you make an informed decision regarding your approach."

I read this as neither approval nor prohibition. I found no passage in the assignment
instructions that prohibits sharing derived tables, and none that permits it. **This is not
formal approval.**

## What this repository contains
- **Not included:** the original ZIP, the raw CSV and JSON files, rider identifiers, promo
  codes and full timestamps.
- **Included in `dashboard_data/`:** four derived Parquet tables needed to run the public
  dashboard: an aggregate cube (no customer or order identifiers), store-night totals, a
  customer-by-week table keyed by hashed customer keys, and night orders only, with hashed
  order and customer keys and no timestamps beyond date and hour.
- **Hashed keys** are one-way SHA-256 values with a project salt. The salt is public, so this is
  data minimisation, not a security control. The original identifiers are system-style codes.
- The README does not say whether the data is real or generated. It does describe deliberately
  planted errors, but that is not a statement about its origin.

## Reproducing the tables
`python -m src.pipeline`, then `python -m src.dashboard.data_prep`, rebuild everything from the
original ZIP, which is not distributed here.

## Removal
If the organisers or data owners ask for removal, delete `dashboard_data/` and the dashboard
will stop loading its data.
