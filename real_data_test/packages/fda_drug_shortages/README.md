---
pretty_name: "US drug shortages on 16 December 2026 (openFDA)"
license: cc0-1.0
tags: [tabular, gmp]
lusmid_spec: https://w3id.org/lusmid/spec/0.1
lusmid_level_claimed: "2"
lusmid_author_role: "Founder & Editor, Priya Life Science"
lusmid_reviewer_role: "Data editor, Priya Life Science"
lusmid_review_date: "2026-12-17"
---
# US drug shortages on 16 December 2026 (openFDA)

<!-- Drafted with AI assistance on 17 December 2026; reviewed by a person (Data editor, Priya Life Science) on 2026-12-17. -->

The US drug shortage list, read through openFDA. Source: https://open.fda.gov/apis/drug/drugshortages/, CC0 1.0. FDA is not connected with LUSMID and has not endorsed this package.

## Motivation

It shows which medicines are short in the US and the reasons given. It also tests LUSMID on real data.

## Composition

One row is one record: 1,605 rows. 13 records name good manufacturing practice as the reason. Most records give no reason. 18 company e-mail addresses in the source were left out together with the contact column. There is no personal data.

## Collection

Read from the openFDA interface on 17 December 2026. openFDA gave its last update as 2026-12-16.

## Preprocessing/cleaning/labelling

Company names, contact details and company comments were left out. Dates were written as YYYY-MM-DD, and a row number was added because the source has no unique key.

## Uses

Counting shortages and reasons, teaching, and testing data tools.

### Known biases

It lists only shortages known to FDA. One medicine can have many records, one for each package.

Not for:
- deciding on the treatment of a patient
- judging or comparing companies
- checking whether a medicine can be bought today

## Distribution

Public. CC0 1.0, as published by openFDA. Suggested credit: "Source: openFDA, US Food and Drug Administration".

## Maintenance

Maintained by Priya Life Science as a test package, with no planned updates. Report errors to info@priyalifescience.com.
