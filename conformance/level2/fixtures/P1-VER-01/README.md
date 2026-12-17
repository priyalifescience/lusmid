---
pretty_name: "Fictional monthly exports (LUSMID L2 test)"
license: cc-by-4.0
tags: [tabular, synthetic]
lusmid_spec: https://w3id.org/lusmid/spec/0.1
lusmid_level_claimed: "2"
lusmid_author_role: data_owner
lusmid_reviewer_role: qa_reviewer
lusmid_review_date: 2026-12-09
---
# Fictional monthly exports (LUSMID Level 2 test package, public_reference)

**Everything in this package is fictional.** The statistics office, the destinations (XA, XB) and every number
were written for the LUSMID self-check tests. No real organisation or person is described.

## Motivation

Test input for the Level 2 checks of the LUSMID self-check tool on a public reference package.

## Composition

One row is one month and one fictional destination: six rows, January to March 2026, two destinations. The value
is in thousands of euro; a derived column gives millions of euro. Every record is synthetic. No personal data.

## Collection

Retrieved by a fictional collector service from a fictional open-data table (provenance.json). One duplicated
row in the retrieved file was removed and is listed in exclusions.csv.

## Preprocessing/cleaning/labelling

One duplicate row removed; one derived column (value in millions of euro). Both are provenance activities.

## Uses

Software tests of the self-check tool.

### Known biases

Six hand-written rows; no real trade pattern is shown.

Not for:
- any real trade or economic statement
- training or testing a model

## Distribution

Public, CC BY 4.0. Nothing in it came from a real source.

## Maintenance

Maintained with the test suite (tests/helpers_l2.py); changes follow the code history.
