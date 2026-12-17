---
pretty_name: "Irish pharma exports by country (CSO TSM10, Airmid Éireann)"
license: cc-by-4.0
tags: [tabular, ireland, pharmaceutical-exports]
lusmid_spec: https://w3id.org/lusmid/spec/0.1
lusmid_level_claimed: "2"
lusmid_author_role: "Founder & Editor, Priya Life Science"
lusmid_reviewer_role: "Data editor, Priya Life Science"
lusmid_review_date: "2026-12-09"
---
# Irish exports of medicinal and pharmaceutical products by country (CSO TSM10, Airmid Éireann)

<!-- Drafted with AI assistance on 9 December 2026; reviewed and edited by a person (Data editor, Priya Life Science) on 2026-12-09 (R11-02, R11-03). -->

Monthly value of Irish exports of medicinal and pharmaceutical products (SITC 54) by destination, as published by
the Central Statistics Office, Ireland (table TSM10) and collected by Airmid Éireann. Source: Central Statistics
Office, Ireland (table TSM10), CC BY 4.0. This copy is the LUSMID public example; the data file is the Airmid v1
release file of 13 October 2026, unchanged (sha256 2a0a0bf2…f320).

## Motivation

Airmid Éireann collects Irish pharma open data so that analysts, students and journalists can use it without
scraping. This dataset answers one question: where do Irish pharmaceutical exports go, month by month? Here it also
serves as the public example of a LUSMID Level 2 package of public reference data. It is not a GMP record.

## Composition

One row is one month and one destination: 6,811 rows, January 2015 to July 2026, 49 destination codes. The value is
in thousands of euro (`exports_eur_thousand`). Two codes are not single countries: ZZEU99 ("EU country not
specified") and ZZWORX27 ("Other countries"). All 73 empty values belong to ZZEU99 (every month of 2015 to 2020 and
one month of 2025): CSO published no value there. No content is synthetic and there is no personal data.

## Collection

Retrieved by the Airmid collector (airmed 0.2.0) from the CSO public API (ws.cso.ie, PxStat JSON-RPC, table TSM10)
on 13 October 2026 at 05:47 UTC, as recorded in the Airmid v1 catalogue. All months and destinations that CSO
published in table TSM10 were kept. `provenance.json` records the retrieval and the copy into this package; facts
the Airmid v1 release does not record (such as a run ID or a hash of the raw API response) are stated as not
recorded there.

## Preprocessing/cleaning/labelling

The Airmid collector reshaped the CSO table to one row per month and destination and wrote the values as CSO gave
them; no values were changed and no rows were removed, so there is no exclusions file. For this example the CSV was
copied byte for byte; LUSMID added only the descriptor, this card, the provenance and quality records and the
generated views.

## Uses

Trend and destination analysis of Irish pharma exports, teaching, and testing tools that read LUSMID packages.

### Known biases

Values are nominal euro, not adjusted for prices. CSO revises recent months, so the latest months may change in
later releases. Destinations below CSO's publication threshold are grouped under ZZWORX27, so small markets are
hidden.

Not for:
- statements about a single company's exports (the data are national totals)
- price or volume conclusions (values are nominal euro)
- citing the latest months as final figures

## Distribution

Public. CC BY 4.0, as published by CSO. Credit: "Source: Central Statistics Office, Ireland (table TSM10), CC BY
4.0", and Airmid Éireann, Priya Life Science, for the collection.

## Maintenance

Maintained by Priya Life Science as part of Airmid Éireann. A new Airmid release replaces this file; the LUSMID
example is rebuilt by `scripts/make_examples.py`. Report errors to Priya Life Science at info@priyalifescience.com
or through priyalifescience.com.
