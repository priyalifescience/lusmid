---
pretty_name: "Tablet press data every 10 seconds for 22 real batches"
license: cc-by-4.0
tags: [tabular, gmp]
lusmid_spec: https://w3id.org/lusmid/spec/0.1
lusmid_level_claimed: "2"
lusmid_author_role: "Founder & Editor, Priya Life Science"
lusmid_reviewer_role: "Data editor, Priya Life Science"
lusmid_review_date: "2026-12-17"
---
# Tablet press data every 10 seconds for 22 real batches

<!-- Drafted with AI assistance on 17 December 2026; reviewed by a person (Data editor, Priya Life Science) on 2026-12-17. -->

Real machine data of one cholesterol-lowering film-coated tablet, published by Janja Žagar and Jurij Mihelič and anonymised by them. Source: figshare, https://doi.org/10.6084/m9.figshare.16676320.v1, CC BY 4.0. Paper: https://doi.org/10.1038/s41597-022-01203-x. The authors are not connected with LUSMID and have not endorsed this package.

## Motivation

It lets others study how a tablet press behaves during a batch. It also tests LUSMID on real data.

## Composition

One row is one reading of the tablet press: 29,762 rows for 22 batches of three product codes, January to August 2019. There is no personal data.

## Collection

Downloaded from figshare on 17 December 2026. The archive matched the publisher's checksum. Three of its 25 files were used.

## Preprocessing/cleaning/labelling

The semicolon separator became a comma and the time column was renamed. A second time column with an offset was calculated from it. No value was changed. Four other files of the archive (13, 15, 17 and 23) hold 3,003,033 of its 4,720,208 rows with times such as `07052019 20:14`, without seconds, so readings within one minute cannot be told apart by time. They are not part of this package.

## Uses

Teaching, research on tablet compression, and testing data tools.

### Known biases

One product and one manufacturer. The authors state that all batches were within specification, so the data holds no failed batches. The time zone is our assumption.

Not for:
- release of, or decisions about, any batch
- judging any named company or medicine
- exact comparison with events outside the machine, because the time zone is not known

## Distribution

Public. CC BY 4.0. Credit: "Žagar J, Mihelič J. Process time series. figshare (2021), CC BY 4.0. Repackaged by Priya Life Science."

## Maintenance

Maintained by Priya Life Science as a test package, with no planned updates. Report errors to info@priyalifescience.com.
