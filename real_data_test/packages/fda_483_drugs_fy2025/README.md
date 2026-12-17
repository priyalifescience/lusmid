---
pretty_name: "FDA inspection findings for drugs, fiscal year 2025"
license: other
tags: [tabular, gmp]
lusmid_spec: https://w3id.org/lusmid/spec/0.1
lusmid_level_claimed: "2"
lusmid_author_role: "Founder & Editor, Priya Life Science"
lusmid_reviewer_role: "Data editor, Priya Life Science"
lusmid_review_date: "2026-12-17"
---
# FDA inspection findings for drugs, fiscal year 2025

<!-- Drafted with AI assistance on 17 December 2026; reviewed by a person (Data editor, Priya Life Science) on 2026-12-17. -->

Counts of the observations that US FDA investigators wrote on Form 483 after drug inspections. Source: FDA inspection observations, https://www.fda.gov/inspections-compliance-enforcement-and-criminal-investigations/inspection-references/inspection-observations, public domain. FDA is not connected with LUSMID and has not endorsed this package.

## Motivation

It shows which GMP rules FDA cites most often. It also tests LUSMID on real data.

## Composition

One row is one citation text: 316 rows and 2,837 citations. FDA reports 713 Forms 483 for drugs in this system for the year. It holds no company names and no personal data.

## Collection

Excel file downloaded from fda.gov on 17 December 2026. The sheet Drugs was used.

## Preprocessing/cleaning/labelling

One column that has the same value in every row was left out, and repeated spaces were removed. No count was changed.

## Uses

Planning internal audits and training, teaching, and testing data tools.

### Known biases

FDA says that the table is not complete, because some Forms 483 are written by hand outside this system. An observation is the opinion of an investigator, not a final decision. FDA does not inspect every site every year.

Not for:
- judging any company or medicine
- saying that a rule is safe to ignore because it is cited rarely
- counting all FDA observations

## Distribution

Public domain in the United States, as stated in the FDA website policies. Credit: "Source: US Food and Drug Administration".

## Maintenance

Maintained by Priya Life Science as a test package, with no planned updates. Report errors to info@priyalifescience.com.
