---
pretty_name: "US drug recalls of 2026 with a cGMP reason (openFDA)"
license: cc0-1.0
tags: [tabular, drug-recalls, gmp]
lusmid_spec: https://w3id.org/lusmid/spec/0.1
lusmid_level_claimed: "2"
lusmid_author_role: "Founder & Editor, Priya Life Science"
lusmid_reviewer_role: "Data editor, Priya Life Science"
lusmid_review_date: "2026-12-17"
---
# US drug recalls reported in 2026 whose reason names cGMP

<!-- Drafted with AI assistance on 17 December 2026; reviewed by a person (Data editor, Priya Life Science) on 2026-12-17. -->

Drug recalls from the enforcement reports of the US Food and Drug Administration (FDA), read through openFDA. Source:
https://open.fda.gov/apis/drug/enforcement/, CC0 1.0. FDA is not connected with LUSMID and has not endorsed this package.

## Motivation

It shows how often, and with which hazard class, US drug recalls in 2026 name current good manufacturing practice (cGMP)
as a reason. Here it also tests LUSMID on official public data.

## Composition

One row is one recalled product: 190 rows with a report date from 1 January to 17 December 2026. One recall event can
cover several products. Firm names, addresses and product texts are left out. There is no personal data.

## Collection

Read from the openFDA interface on 17 December 2026 with the search `reason_for_recall:"cGMP"`. openFDA gave its last
update as 2026-12-09.

## Preprocessing/cleaning/labelling

Nine columns were kept. Dates were written as YYYY-MM-DD, repeated spaces in the reason were removed, and rows were
sorted by recall number. No other value was changed.

## Uses

Counting and reading recall reasons, teaching, and testing data tools.

### Known biases

The search finds only recalls whose reason uses the term cGMP. Recalls with a quality problem described in other words
are missing. Status and class can change after the day of retrieval.

Not for:
- deciding whether a medicine is safe to take
- comparing or judging companies
- counting all recalls in 2026

## Distribution

Public. CC0 1.0, as published by openFDA. Suggested credit: "Source: openFDA, US Food and Drug Administration".

## Maintenance

Maintained by Priya Life Science as a test package, with no planned updates. Report errors to info@priyalifescience.com.
