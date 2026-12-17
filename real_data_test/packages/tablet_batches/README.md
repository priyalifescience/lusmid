---
pretty_name: "1,005 real production batches of a film-coated tablet (laboratory and process data)"
license: cc-by-4.0
tags: [tabular, pharmaceutical-manufacturing, tablets]
lusmid_spec: https://w3id.org/lusmid/spec/0.1
lusmid_level_claimed: "2"
lusmid_author_role: "Founder & Editor, Priya Life Science"
lusmid_reviewer_role: "Data editor, Priya Life Science"
lusmid_review_date: "2026-12-17"
---
# Laboratory and process data of 1,005 real tablet batches

<!-- Drafted with AI assistance on 17 December 2026; reviewed by a person (Data editor, Priya Life Science) on 2026-12-17. -->

Real production data of one cholesterol-lowering film-coated tablet, published by Janja Žagar and Jurij Mihelič and
anonymised by them. Source: figshare, https://doi.org/10.6084/m9.figshare.c.5645578.v3, CC BY 4.0. Paper: Scientific
Data 9, 99 (2022), https://doi.org/10.1038/s41597-022-01203-x. Changes made here are listed below. The authors are not
connected with LUSMID and have not endorsed this package.

## Motivation

The authors published the data so that others can study how materials and process settings relate to tablet quality.
This package tests LUSMID on real manufacturing data. It is not a GMP record of any company.

## Composition

Two tables, each with one row per batch and 1,005 rows. `laboratory` holds raw material, in-process and final product
results. `process` holds values that the authors calculated from the tablet press time series. The detailed time series
(every 10 seconds) is not included. Some active ingredient results are empty: the paper says they belong to one source
of the active ingredient. Ten batches have no tablet core weight. There is no personal data.

## Collection

The authors took the data from the manufacturer's databases for batches made between November 2018 and April 2021. The files
were downloaded from figshare on 17 December 2026 and matched the publisher's checksums.

## Preprocessing/cleaning/labelling

No result was changed. One script made these changes of form:

- month names in Slovenian, such as `avg.20`, were written as `2020-08`
- strengths written as `5MG`, `10M`, `20M` and `40M` became numbers in mg
- 527 cells that held only spaces became empty
- two column names were corrected, and the semicolon separator became a comma
- six result columns in the process file were left out because they repeat the laboratory file. 5922 repeated values
  were equal, 0 were different, and 108 cells held the text `#N/A`

## Uses

Teaching, testing data tools and research on tablet compression.

### Known biases

One product, one manufacturer and one tablet family. The authors removed some batches and state that all included
batches were within specification, so the data holds no failed batches. The paper describes neither of the two diameter
columns, and its unit for press speed does not fit the values.

Not for:
- release of, or decisions about, any batch
- judging any named company or medicine
- claims that a model trained on it would work at another site

## Distribution

Public. CC BY 4.0. Credit: "Žagar J, Mihelič J. Big data collection in pharmaceutical manufacturing. figshare (2021),
CC BY 4.0. Repackaged by Priya Life Science."

## Maintenance

Maintained by Priya Life Science as a test package. The source is complete and no updates are expected. Report errors to
info@priyalifescience.com.
