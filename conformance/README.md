# LUSMID conformance fixtures (R15-13)

Every package here is FICTIONAL. These are test packages for the LUSMID self-check tool. They show that each
machine check of the clause 4.5 tables passes on a good package and fails on a copy that breaks one of its rules. A
fixture is never evidence about a real dataset, and a passing run is a self-check result, not a certification.

| Folder | Level | Built by | Tested by |
|---|---|---|---|
| `fixtures/`, `expected.json`, `qms_index.csv` | 1 (25 checks) | `scripts/make_fixtures.py` | `tests/test_p12_conformance.py` |
| `level2/` | 2 (34 checks) | `scripts/make_fixtures_l2.py` | `tests/test_p26_conformance_l2.py` |
| `level3/` | 3 (21 checks, provisional) | `scripts/make_fixtures_l3.py` | `tests/test_p38_conformance_l3.py` |
| `level3c/` | 3+C (11 module C checks, provisional) | `scripts/make_fixtures_l3c.py` | `tests/test_p48_conformance_l3c.py` |
| `use_gate/cases.json` | use gate (spec 6.17): one good case and 18 that must close it | written by hand, as changes to the tablet plant example | `tests/test_use_gate_conformance.py` |

Each script rewrites only its own files: `scripts/make_fixtures.py` leaves `level2/`, `level3/` and this README
alone. `--check` on any of them rebuilds in a temp folder, verifies every fixture and compares byte for byte.

## Level 1

`fixtures/good` passes all 25 Level 1 checks; `fixtures/<CHECK-ID>` fails only that check. P1-RPT-01 checks the
validator's own report, so its fixture is `good` with a report hook (`expected.json`, `report_mutation`).

## Level 2

```
level2/
  fixtures/good_gmp/          gmp_record (gmp-record + qc-results + batch-process), restricted, frozen, released
  fixtures/good_public/       public_reference, public, frozen, version-DOI anchor (fictional 10.0000/ DOI)
  fixtures/<CHECK-ID>/        one broken copy per Level 2 check (34)
  qms_index.csv               fictional QMS index export, shared by every gmp_record fixture
  qms_index.meta.json         its companion export record (R13-10a)
  qms/<ID>_qms_index.csv      a fixture's own index (+ .meta.json) where the broken rule lives there
                              (P1-REF-02: meta file; P1-REF-03: SOP effective date)
  previous/lusmid-l2-test-fictional-exports-1.0.0/
                              the previous frozen version for the P1-VER-01 fixture (--previous)
  expected.json               per fixture: the check, what is broken, run options, expected fail and warn lists,
                              expected confirmed level, and any allowed co-failures with the reason
```

The good packages come from `tests/helpers_l2.py` (`make_gmp`, `make_public`). Both confirm Level 2:
`good_gmp` in a pre-release run (P2-REL-01 `not-run` "pre-release", which does not block; the report says the
package is not released for GMP use) and in a release-verification run (`--verify-release`: P2-REL-01 passes, the
package hash is anchored (resolved)); `good_public` without a QMS index.

**Run options.** Each `expected.json` entry has `options`; paths are relative to `level2/`.

| Option | CLI | Used by |
|---|---|---|
| `qms_index` | `--qms-index` | every gmp_record fixture; public fixtures run without one |
| `verify_release` | `--verify-release` | `good_gmp` (second run), P2-REL-01, P2-ANC-01 |
| `previous` | `--previous` | P1-VER-01 |
| `strict` | `--strict` | P2-MAN-01, P2-GOV-02 (severity W: they warn, and `--strict` makes the warning block Level 2) |

Example: `lusmid validate conformance/level2/fixtures/P2-REL-01 --qms-index conformance/level2/qms_index.csv
--verify-release`.

**Broken copies.** Each `fixtures/<CHECK-ID>` breaks one rule of that check and fails that check only; every other
check passes, is out of scope, or is one of the two stated non-failing results below. Level 1 still passes, so the
confirmed level is 1. Broken gmp_record copies are pre-release packages (a package with a failing check is not
released): they carry no `release_ref.json`, so P2-REL-01 is `not-run` "pre-release" and P2-ANC-01 is `advisory`
("unanchored", pre-release). The P2-REL-01 fixture is the released `good_gmp` with a wrong `report_content_sha256`
in `release_ref.json`. The P2-ANC-01 fixture is an unreleased gmp_record package with scope decision `outside_gmp`
(P2-REL-01 out of scope) in a release-verification run: for an `in_gmp` package every unanchored state also fails
P2-REL-01 (build/spec_issues_P26.md P26-5).

No fixture needs an allowed co-failure. Several rules cannot fail alone; their fixtures use another rule of the same
check (build/spec_issues_P26.md):

| Check | Rule used | Why not the obvious one |
|---|---|---|
| P1-DIC-01 | dictionary.csv missing | any content defect of a listed dictionary.csv also fails P1-VIEW-01 (regenerated view, R5-14) |
| P1-SNAP-01 | sampling without a method | a missing snapshot/version, a bad format or a credential in the catalog also fail P1-DP-01 (schema) |
| P2-GOV-02 | card Not-for list names no GMP decision | a missing scope_rationale also fails P1-DP-01 (schema) |
| P4-BAT-01 | no lusmid:retrievalMode | a missing time zone, interval or compression also fails P1-DP-01 (schema) |
| P4-QC-01 | investigation pointer not in refs.json | an empty investigation_ref also fails P4-QC-02 (R6-20 and R6-21 overlap) |
| P2-ANC-01 | outside_gmp package, unanchored | see above |

**Pre-release report.** `good_gmp` (and the P2-REL-01 copy) hold the pre-release `conformance_report.json` that
`release_ref.json` binds by its content hash, `report_content_sha256` (R6-14 b; owner decision 3 of 9 December 2026).
The content hash leaves out `run_at_utc`, `validator.sha256` and `validator.dependencies`, so the binding holds
whatever the run time or validator build. To keep the committed files byte-identical as well, those three fields
are fixed: `run_at_utc` (2026-12-09T09:45:00Z), `validator.sha256` (64 zeros) and `validator.dependencies` (each
"fixture"); `report_sha256` is recomputed. Nothing else in the report is changed.

**Regenerate and check.**

```
python scripts/make_fixtures_l2.py            # write conformance/level2 and verify every fixture
python scripts/make_fixtures_l2.py --check    # rebuild in a temp folder, verify, compare byte for byte (exit 1 on a miss)
```

The fixtures follow the validator: when a check, the build or `tests/helpers_l2.py` changes, regenerate and review
the diff. The pre-release report lists every check title and finding, so a changed check title changes `good_gmp`.

## Level 3

Level 3 is provisional in LUSMID 0.1 (R4-17): every run confirms at most Level 2, and the report's `level3` block
gives the Level 3 result as advice (`would_confirm`).

```
level3/
  fixtures/good_development/  research, dataset_role development: train and tune; test rows listed unused;
                              P3-LEAK-01 is not-run and does not block (R4-18)
  fixtures/good_test/         research, dataset_role test: the test split; train and tune rows listed unused
  fixtures/good_monitoring/   research, dataset_role monitoring: baseline data
  fixtures/good_full/         research, dataset_role full
  fixtures/good_gmp/          the fictional tablet plant example (gmp_record, in_gmp, dataset_role full)
  fixtures/good_g5_*/         two Annex G.5 worked declarations (batch record review, supplier data): critical uses
                              that pass P3-INT-03, -04 and -05
  fixtures/<CHECK-ID>/        one broken copy per Level 3 check (23)
  qms/<fixture>_qms_index.csv each fixture's own fictional QMS index (+ .meta.json)
  expected.json               per fixture: the check, what is broken, the QMS index, expected fail and warn lists,
                              level_confirmed 2, level3_would_confirm, and any allowed co-failure with the reason
```

Every good package except the two critical good_g5 ones (no module C, R4-03) would confirm Level 3 with no failure and no warning (P3-SYN-01 is `advisory`: it reports the
synthetic train and tune records). Each broken copy fails only its check (P3-LEAK-01 and P3-USE-01 warn and still
would confirm). The R4-16 rows (P3-SPL-04, P3-SPL-05, P3-LAB-01) and P3-INT-03 are broken
in a critical package, which never would-confirm Level 3 without module C (R4-03). One allowed co-failure: with no
column marked as the subgroup, P3-SUB-01 also makes P3-COV-01 fail and P3-SPL-04 warn (build/spec_issues_P39.md
P39-3).

```
python scripts/make_fixtures_l3.py            # write conformance/level3 and verify every fixture
python scripts/make_fixtures_l3.py --check    # rebuild in a temp folder, verify, compare byte for byte
```

## Level 3+C (module C)

Module C (4.7, 6.14) is checked on a package set: a development package (dataset_role development, the claim
carrier, claim 3+C) and its sealed test package (dataset_role test), made with `lusmid seal` and checked together in
one custody run (R4-19). Level 3 and 3+C are provisional in LUSMID 0.1: `level_confirmed` stays 2, the `level3`
block gives the 3+C result as advice, and the exit code is 0 when it would confirm.

```
level3c/
  fixtures/good/dev/          development package: train and tune rows, set.json, custody.json,
                              test_plan_ref.json, change_triggers.json, retention.json
                              (ai_test_evidence) and a copy of test_usage_log.csv; in-house model
                              (model_supplier.regulated_user true), so P3C-SUP-01 is not in scope
  fixtures/good/test/         its sealed test package: the test rows plus the test-run outputs test_usage_log.csv
                              (authoritative) and predictions.parquet
  fixtures/good_supplier/     the same set with a fictional outside supplier and supplier_evidence.json
  fixtures/<CHECK-ID>/dev|test  one broken copy per P3C check (11); P3C-SUP-01 uses the outside-supplier set
  qms/<fixture>_qms_index.csv each set's fictional QMS index (+ .meta.json)
  expected.json               per run: the fixture, what is broken, the run options (custody_env, qms_index),
                              expected fail, warn and not-run lists, level_confirmed 2, level3_would_confirm,
                              members_pass and the CLI exit code
```

Run a fixture (paths relative to `level3c/`):

```
lusmid validate fixtures/P3C-TPL-01/dev --custody-env fixtures/P3C-TPL-01/test --qms-index qms/P3C-TPL-01_qms_index.csv
```

The good sets would confirm 3+C (exit 0): every check passes and P3C-SUP-01 is `not-run` "not in scope" for the
in-house model; P3-LEAK-01 is `not-run` in every run of a development package and does not block (R4-18). The good
set is also run without `--custody-env`: P3C-SEP-01, LOG-01, TPL-01, PRD-01 and DEV-01
need the sealed test package and are `not-run` (R4-19, R15-05), as is P3-SPL-04, which runs over the whole set in
the development package of a set (P53-B4); P3C-RET-01 passes because the development package uses no physical test
objects (CODE01-B CC-27), and 3+C does not would-confirm (exit 1). Each broken copy fails only its
check (exit 1); the sealed member and the set binding stay good (`members_pass` true). No co-failure is needed.

| Check | What is broken |
|---|---|
| P3C-SEP-01 | the development package's descriptor names a test batch ID of the sealed test package |
| P3C-CUS-01 | the no-copies attestation is signed by a declared system account |
| P3C-IND-01 | an ID typed into the development ID list, so it is no longer the bound access-log export |
| P3C-LOG-01 | the custody log has a use (`performance_review`) the loader never recorded in test_events.csv |
| P3C-TPL-01 | the test plan binds another sealed hash (the spec message "dataset changed since approval: ...") |
| P3C-TPL-02 | the line subgroup has no acceptance-criterion pointer |
| P3C-PRD-01 | one test record has no prediction row and no justified unused entry |
| P3C-DEV-01 | the acceptance-test run failed with no deviation pointer |
| P3C-CHG-01 | the recorded pre-processing configuration hash differs from the file |
| P3C-RET-01 | the last restore test is overdue against the declared interval |
| P3C-SUP-01 | outside supplier: supplier_evidence.json lacks the data exit strategy pointer |

`scripts/make_fixtures_l3c.py` does not import from `tests/`: it re-derives the good set of
`tests/helpers_l3c.make_set` (with the P45 and P46 extensions), and `tests/test_p48_conformance_l3c.py` checks that the
two are byte-identical. If the test helpers change, port the change into the script and regenerate.
`scripts/interop_l3c.py` has pandas, DuckDB, pyarrow, jsonschema and Frictionless read the module C files
(build/INTEROP_RESULTS_L3C.md).

```
python scripts/make_fixtures_l3c.py            # write conformance/level3c and verify every run
python scripts/make_fixtures_l3c.py --check    # rebuild in a temp folder, verify, compare byte for byte
```
