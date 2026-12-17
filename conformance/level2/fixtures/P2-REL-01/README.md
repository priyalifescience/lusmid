---
pretty_name: "Fictional tablet plant (LUSMID L2 test)"
license: other
tags: [tabular, synthetic]
lusmid_spec: https://w3id.org/lusmid/spec/0.1
lusmid_level_claimed: "2"
lusmid_author_role: data_owner
lusmid_reviewer_role: qa_reviewer
lusmid_review_date: 2026-12-09
---
# Fictional tablet plant, Level 2 test package (gmp_record, qc-results, batch-process)

**Everything in this package is fictional.** The plant, products, systems (LIMS-01, MES-01, QMS-01, HIST-01),
the pseudonymous people (IDs such as U-7Q2K9P) and every number were written for the LUSMID self-check tests. It
shows the format of a Level 2 `gmp_record` package. It can never be GMP evidence.

## Motivation

Test input for the Level 2 checks of the LUSMID self-check tool. The fictional QA scope decision places the package
in GMP scope so that every gmp-record item can be tested.

## Composition

Four tables and one code list. `qc_results`: one row per release test result (7 rows, two batches), including one
invalidated assay kept with its investigation pointer and its reportable retest. `batch_records`: one row per
phase parameter (4 rows). `process_timeseries`: historian values in long form (12 rows, two temperature tags).
`deviations`: one row per deviation (2 rows); the free-text description is pseudonymised and each row carries a
redaction status. Actor IDs are pseudonyms; the identity map stays in the fictional QMS.

## Collection

Extracted from the fictional systems of record through validated interfaces (provenance.json). One duplicated
historian point was removed and is listed in exclusions.csv. A second person compared a sample with the source.

## Preprocessing/cleaning/labelling

Derivation of `within_limits`, pseudonymisation of actor IDs and of names in free text
(evidence/preprocessing.json), and removal of one duplicate historian point.

## Uses

Software tests of the self-check tool.

### Known biases

A handful of hand-written rows; no real process variation is shown.

Not for:
- any real GMP decision, such as batch release
- training, tuning or testing a real model

## Distribution

Restricted. Residency IE; no external LLM use. Nothing in it came from a real site.

## Maintenance

Maintained with the test suite (tests/helpers_l2.py); changes follow the code history.
