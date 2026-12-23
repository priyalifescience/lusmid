<p align="center">
  <a href="https://priyalifescience.com/lusmid"><img src="docs/img/lusmid-banner.png" alt="LUSMID: an open data standard for AI-ready GMP records, by Priya Life Science" width="100%"></a>
</p>

<h1 align="center">LUSMID</h1>

<p align="center">
  <b>Check your pharma data before AI uses it.</b><br>
  A free, open draft standard and an offline self-check tool for AI-ready GMP records.<br>
  By <a href="https://priyalifescience.com"><b>Priya Life Science</b></a>.
</p>

<p align="center">
  <a href="https://priyalifescience.com/lusmid"><img alt="Website" src="https://img.shields.io/badge/website-priyalifescience.com/lusmid-86BC24?style=for-the-badge&labelColor=111111"></a>
  <a href="docs/LUSMID_Full_Guide_0.1.pdf"><img alt="Read the Full Guide" src="https://img.shields.io/badge/read-Full%20Guide-86BC24?style=for-the-badge&labelColor=111111"></a>
  <a href="docs/LUSMID_Standard_0.1.pdf"><img alt="Read the Standard" src="https://img.shields.io/badge/read-Standard-86BC24?style=for-the-badge&labelColor=111111"></a>
  <a href="../../releases"><img alt="Download the release" src="https://img.shields.io/badge/download-release%200.1-86BC24?style=for-the-badge&labelColor=111111"></a>
  <a href="https://doi.org/10.5281/zenodo.25329179"><img alt="DOI 10.5281/zenodo.25329179" src="https://img.shields.io/badge/DOI-10.5281/zenodo.25329179-1682D4?style=for-the-badge&labelColor=111111"></a>
  <a href="https://www.kaggle.com/datasets/sreepriyaprasannan/lusmid-ai-ready-gmp-data"><img alt="Kaggle: dataset" src="https://img.shields.io/badge/kaggle-dataset-20BEFF?style=for-the-badge&labelColor=111111&logo=kaggle&logoColor=white"></a>
</p>

<p align="center">
  <a href="https://priyalifescience.com/lusmid/standard"><img alt="Status: public draft 0.1" src="https://img.shields.io/badge/status-public%20draft%200.1-86BC24?style=flat-square&labelColor=111111"></a>
  <a href="LICENSE"><img alt="Code licence: Apache 2.0" src="https://img.shields.io/badge/code-Apache%202.0-86BC24?style=flat-square&labelColor=111111"></a>
  <a href="#licence"><img alt="Standard licence: CC BY 4.0" src="https://img.shields.io/badge/standard-CC%20BY%204.0-86BC24?style=flat-square&labelColor=111111"></a>
  <a href="#install"><img alt="Python 3.10 or later" src="https://img.shields.io/badge/python-3.10%2B-86BC24?style=flat-square&labelColor=111111&logo=python&logoColor=white"></a>
  <img alt="Works offline" src="https://img.shields.io/badge/works-offline-86BC24?style=flat-square&labelColor=111111">
</p>

<p align="center">
  <a href="#documents">Documents</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#the-four-levels">Levels</a> ·
  <a href="#the-use-gate">Use gate</a> ·
  <a href="#install">Install</a> ·
  <a href="#try-it-on-the-examples">Try it</a> ·
  <a href="#what-our-tests-found">Test results</a> ·
  <a href="#known-limits">Known limits</a> ·
  <a href="#who-makes-lusmid">Who makes it</a>
</p>

> **Public draft 0.1, December 2026.** A self-check, not a certification. No authority has reviewed or endorsed it. Please send comments: see [CONTRIBUTING.md](CONTRIBUTING.md).

<table align="center">
<tr>
<td align="center" width="25%"><h2>236</h2><sub>numbered requirements</sub></td>
<td align="center" width="25%"><h2>96</h2><sub>automatic checks</sub></td>
<td align="center" width="25%"><h2>3,330,058</h2><sub>rows of open data in <a href="real_data_test/README.md">our own test</a></sub></td>
<td align="center" width="25%"><h2>0</h2><sub>network calls by the checker</sub></td>
</tr>
</table>

## Watch the demo

<p align="center"><a href="https://priyalifescience.com/lusmid#demo"><img src="docs/img/demo-poster.jpg" width="100%" alt="LUSMID Start Guide demo, 4 minutes 53 seconds: install the tool, try the examples, make a first package, read the result and see the protection work. Click to watch."></a></p>

<p align="center">
  <a href="https://priyalifescience.com/lusmid#demo"><img alt="Watch the 5-minute demo" src="https://img.shields.io/badge/watch-5--minute%20demo-86BC24?style=for-the-badge&labelColor=111111"></a>
  <a href="https://github.com/priyalifescience/lusmid/releases/download/v0.1.0-draft/LUSMID_Start_Guide_demo_0.1.mp4"><img alt="Download the MP4, 45 MB" src="https://img.shields.io/badge/download-MP4%2C%2045%20MB-86BC24?style=for-the-badge&labelColor=111111"></a>
</p>

Install, use and read the result, with the real commands and real results from a fresh download on Windows 11. Subtitles are in the picture. The voice was made with Kokoro, an AI text-to-speech model.

## Watch the checker guide

<p align="center"><a href="https://priyalifescience.com/lusmid/guides#checker"><img src="docs/img/checker-guide-poster.jpg" width="100%" alt="LUSMID checker guide, 7 minutes 7 seconds: set up the browser checker, run a check, read every result, save the PDF report and use the six review tools. Click to watch."></a></p>

<p align="center">
  <a href="https://priyalifescience.com/lusmid/guides#checker"><img alt="Watch the 7-minute checker guide" src="https://img.shields.io/badge/watch-7--minute%20checker%20guide-86BC24?style=for-the-badge&labelColor=111111"></a>
  <a href="https://github.com/priyalifescience/lusmid/releases/download/v0.1.0-draft/LUSMID_Checker_Guide_0.1.mp4"><img alt="Download the MP4, 79 MB" src="https://img.shields.io/badge/download-MP4%2C%2079%20MB-86BC24?style=for-the-badge&labelColor=111111"></a>
</p>

The browser checker in [`checker/`](checker/README.md): set it up from a fresh download, run the checks, read every page, save the PDF report, make a QMS index and use the five review tools. Real screens from Windows 11; the data in them is made up. Subtitles are in the picture. The voice was made with Kokoro, an AI text-to-speech model.

## Documents

| Document | What it is for | Read | Edit |
|---|---|:---:|:---:|
| **Standard** | The rules: 236 numbered requirements | [![PDF](https://img.shields.io/badge/open-PDF-86BC24?style=flat-square&labelColor=111111)](docs/LUSMID_Standard_0.1.pdf) | [![Word](https://img.shields.io/badge/get-Word-86BC24?style=flat-square&labelColor=111111)](docs/LUSMID_Standard_0.1.docx) |
| **Full Guide** | Start here: what LUSMID is and how to use it, step by step | [![PDF](https://img.shields.io/badge/open-PDF-86BC24?style=flat-square&labelColor=111111)](docs/LUSMID_Full_Guide_0.1.pdf) | [![Word](https://img.shields.io/badge/get-Word-86BC24?style=flat-square&labelColor=111111)](docs/LUSMID_Full_Guide_0.1.docx) |
| **Guide for contract manufacturers** | For CDMOs and contract labs that hold client data | [![PDF](https://img.shields.io/badge/open-PDF-86BC24?style=flat-square&labelColor=111111)](docs/LUSMID_Contract_Manufacturers_Guide_0.1.pdf) | [![Word](https://img.shields.io/badge/get-Word-86BC24?style=flat-square&labelColor=111111)](docs/LUSMID_Contract_Manufacturers_Guide_0.1.docx) |
| **Local AI Setup Guide** | How to run a language model on your own computer | [![PDF](https://img.shields.io/badge/open-PDF-86BC24?style=flat-square&labelColor=111111)](docs/LUSMID_Local_AI_Setup_Guide_0.1.pdf) | [![Word](https://img.shields.io/badge/get-Word-86BC24?style=flat-square&labelColor=111111)](docs/LUSMID_Local_AI_Setup_Guide_0.1.docx) |
| **Real-data test** | What we tested, and what the tool missed | [Open](real_data_test/README.md) | |
| **Legal notices** | Terms, liability and third-party licences | [Open](LEGAL_NOTICES.md) · [Third parties](THIRD_PARTY_NOTICES.md) | |

## How it works

<p align="center"><img src="docs/img/how-it-works.png" width="100%" alt="Five steps: copy your records, describe them, run lusmid validate, run lusmid gate, and QA decides. Everything runs on your own computer, without internet."></p>

## What is in a package

<p align="center"><img src="docs/img/whats-in-a-package.png" width="100%" alt="The files in a LUSMID package: README.md data card, datapackage.json contents list, data and dictionary, provenance.json, quality.json, croissant.json and dcat.jsonld, and the evidence folder."></p>

Make your own: [step by step](#make-your-own-package).

## The four levels

<p align="center"><img src="docs/img/four-levels.png" width="100%" alt="Level 1 Described, 28 checks. Level 2 Traceable, 34 more. Level 3 AI-ready, 23 more, provisional. Level 3+C Critical use, 11 more, provisional. 96 checks in all."></p>

All checks by name: [Level 1](#the-28-level-1-checks) · [Level 2](#the-34-level-2-checks) · [Level 3](#the-23-level-3-checks) · [Level 3+C](#the-11-module-c-checks-level-3c)

## See it run

<p align="center"><img src="docs/img/terminal.png" width="100%" alt="Screen of lusmid validate on 1,005 real tablet batches: level claimed 2, confirmed 2, 37 checks passed, 1 warning, 0 failed, and the use gate says not cleared for AI because no AI use is declared."></p>

Try it yourself: [install](#install), then [run the examples](#try-it-on-the-examples).

## The use gate

<p align="center"><img src="docs/img/use-gate.png" width="100%" alt="One language model declared in four ways. Not blocked when a trained person checks every answer. Do not use when it is declared as a fixed model, runs at an outside service, or can act before a person approves."></p>

What each gate asks: [UG-0 to UG-9](#use-gate-fail-safe).

## Which AI for which work

Our reading of the July 2025 draft of [EU GMP Annex 22](https://priyalifescience.com/guides/eu-gmp-annex-22). The final text was not published on 17 December 2026 and may differ.

| Type of AI | Critical GMP step | Other GMP work |
|---|---|---|
| Fixed rules and limit checks | Possible. Annex 11 applies | Possible |
| Trained model that is frozen and repeatable | Possible, with Level 3+C evidence | Possible, with Level 3 evidence |
| Model that keeps learning during use | **Not as the decider** | Human review recommended |
| Model whose answers can vary | **Not as the decider** | Human review required |
| Chatbots and other language models | **Not as the decider** | Human review of every output required |

## What our tests found

<p align="center"><img src="docs/img/chart-attacks.png" width="100%" alt="Share of attacks caught. Change the tablet data: 12 of 13 alone, 1 with the fingerprint. Ten more packages: 109 of 120 alone, 11 with the fingerprint. Ten hidden tricks: 2 before the fix, 10 after. New hidden orders to an AI: 7 of 15."></p>

<p align="center"><img src="docs/img/chart-95-datasets.png" width="100%" alt="95 open datasets checked, 3,330,058 rows. 55 had no problem in the data, 40 had something to look at: placeholders in 30, control characters in 14, hidden or look-alike characters in 8, incomplete dates in 5."></p>

Files and limits: [real-data test](real_data_test/README.md). Full story: [test page](https://priyalifescience.com/lusmid/proof).

## Who it is for

<p align="center"><img src="docs/img/who-for.png" width="100%" alt="Medicine manufacturers, contract manufacturers and labs, QA and Qualified Persons, IT and data engineers, AI and software suppliers, researchers and public bodies."></p>

## What it does not do

- It does not make a site, system, model or batch GMP compliant.
- It does not approve an AI use. Your QA decides.
- It sees only what you declare. It cannot find a hidden AI connection.
- It has not been tried at a real manufacturing site.
- No authority has reviewed, approved or endorsed it.

## About the tool

**LUSMID: an open data standard for AI-ready GMP records.** Designed to support work under EU GMP Annex 22 (draft).

LUSMID (Life-science Unified Standard for Machine-ready, Inspectable Data) describes how to package pharma and
life-science data so that people and AI tools can load it, trace it and check it. This folder holds the reference
self-check tool for the draft specification, text version 0.1 (consultation draft).

**Status.** Stage 1 built 25 Level 1 ("Described") checks, 3 security checks followed, Stage 2 the 34 Level 2 ("Traceable") checks,
Stage 3 the 23 Level 3 ("AI-ready") checks and Stage 4 module C (Level 3+C): the 11 P3C checks, `lusmid seal` and
`validate --custody-env`, followed by a hardening round (input sweep, scale test, fresh-user walkthrough and a second
independent review). That is 96 checks. Level 3 and 3+C are **provisional in LUSMID 0.1** (R4-17): the report never
confirms more than Level 2, and a `level3` block gives the Level 3 or 3+C result as advice ("would confirm" or not).
The tool is a public draft, not for live GMP use. It is not on PyPI: install it only from this repository.

**Wording.** The tool reports a *self-check*. It never says a package is certified, compliant or approved, and it
makes no regulatory determination. Its report carries a fixed disclaimer (spec 15.5).

**Documents.** The text of the standard is in `spec/`. The guides are in `docs/`. Start with the full guide.

**At your own risk.** LUSMID is free and is provided "as is", without warranty. To the fullest extent the law allows, Priya
Life Science is not liable for any loss or damage, including lost data. Work only on copies. The full legal notices are in
`LEGAL_NOTICES.md`.

## Install

Python 3.10 or later. From this folder:

    python -m venv .venv
    .venv/Scripts/python -m pip install -e ".[test]"        # Windows
    .venv/bin/python -m pip install -e ".[test]"            # Linux or macOS

The `lusmid` command is then in `.venv/Scripts/` (Windows) or `.venv/bin/`. The commands below use the Windows path.
`python -m lusmid ...` runs the same command.
The checker needs no network. Every schema and SHACL shape it uses is vendored under `src/lusmid/data/schemas/`:

- Data Package v2
- ODCS v3.2.0
- DCAT-AP 3.0.1

Optional extras, used only by the cross-checks:

    .venv/Scripts/python -m pip install -e ".[test,interop]"   # pandas, DuckDB, HF datasets, mlcroissant, Frictionless, prov

`datacontract-cli` is left out of the extras on purpose, because it would downgrade python-dateutil in this venv.
To include it in the cross-check:

1. Install it in a separate venv.
2. Set `LUSMID_DATACONTRACT_VENV` to that venv's folder.

## Try it on the examples

    .venv/Scripts/lusmid validate examples/airmid_cso_pharma_exports --out out/airmid
    .venv/Scripts/lusmid validate examples/fictional_tablet_plant --qms-index examples/fictional_tablet_plant_qms_index.csv --out out/tablets

Each run prints one line per check and writes these files into the `--out` folder:

- `conformance_report.json`
- `conformance_report.json.sha256`
- `conformance_report.html`

Without `--out` the report goes into the package root, where spec 5.2 puts it.

| Example | Claims | Record class and profiles | Data |
| --- | --- | --- | --- |
| Airmid CSO pharma exports | Level 2 | `public_reference` | Real public data, CC BY 4.0. Provenance comes from the Airmid v1 release only. There is no DOI, so the package is "unanchored". |
| Fictional tablet plant | Level 3 | `gmp_record`, with the `qc-results` and `batch-process` profiles; `dataset_role` full | Fictional throughout. A non-critical fictional AI use (ordering the QC review queue; a QC reviewer decides every batch) with a model-feature table, splits, labels, a monitoring baseline, a model binding, a test use and a human-in-the-loop log. It is a pre-release package on purpose, so P2-REL-01 is not run (see "Release" below). |

Both examples confirm Level 2 (exit code 0); for the fictional plant the report adds "Level 3 would confirm"
(provisional, advice only). Their dataset cards were drafted with AI help and reviewed by a person
on 9 December 2026, as spec R11-02 requires; the review roles and date are in each card's front matter. To see the
unreviewed state, where P1-CARD-01 fails on purpose, build with:

    python scripts/make_examples.py --unreviewed --out out/unreviewed

To record a later review:

    python scripts/make_examples.py --author-role ... --reviewer-role ... --review-date YYYY-MM-DD

Neither example gives a warning. The Airmid catalogue entry carries the DCAT-AP recommended publisher type (private
individual(s): the website and its founder publish) and planned availability (stable), set by the owner.

## Make your own package

The steps below take one CSV to Level 1, Level 2 and the Level 3 advice. `build/WALKTHROUGH_P52.md` records a
fresh-user run of them. Use the examples as models: `examples/airmid_cso_pharma_exports` for a `public_reference` or
`research` package, `examples/fictional_tablet_plant` for `gmp_record` and for every Level 3 file. The JSON Schema
of each file is in `src/lusmid/data/schemas/` (`provenance.schema.json`, `quality.schema.json`, `refs.schema.json`,
`intended_use.schema.json`, `split.schema.json`, `labels.schema.json`, `preprocessing.schema.json`,
`monitoring_baseline.schema.json`; `csv_columns.json` for the CSV evidence files). Each schema's `description`
records the field-name decisions.

    .venv/Scripts/lusmid init data/my_table.csv --out my-package    # draft descriptor and card from CSV or Parquet
    # edit my-package/datapackage.json and my-package/README.md (see "Level 1" below)
    .venv/Scripts/lusmid build my-package                           # writes croissant.json and the views, sizes and hashes
    .venv/Scripts/lusmid validate my-package --out out/my-package

Run `lusmid build` again after every edit. It refreshes the sizes, hashes and generated views; a stale hash fails
P1-HASH-01. The console lists every check up to the claimed level and ends with a `Failed:` line naming the checks
to fix. `--quiet` prints only the checks that did not pass; checks out of scope for the package are counted, not
listed.

`init` uses the 100%-parse rule. A column gets a type only if every value parses as that type. Otherwise it stays
`string`, and the values that do not fit are printed. `init` only drafts; a person completes and reviews the package.
Empty templates are in `templates/`; their `$comment` entries give the allowed values of every key.

### Level 1

In `datapackage.json`:

- `title`, `description`, `homepage`, and `contributors`: a list of `{"title": "...", "roles": ["creator"]}`.
  Croissant needs a creator.
- `lusmid.record_class`. Use `public_reference` for published reference data (a subset of the Level 2 checks),
  `research` for data that is not a GMP record, and `gmp_record` for GMP records. A `gmp_record` package runs every
  check and needs the site's QMS index (`--qms-index`).
- `lusmid.access` (`public`, `internal` or `restricted`) and `lusmid.personal_data` (`none`, `pseudonymised` or
  `personal`).
- For `internal` and `restricted` packages, also `lusmid.residency` (country codes where the data may be kept, for
  example `["IE"]`) and `lusmid.external_llm_allowed` (`true` or `false`).
- `lusmid.licences`: a list of `{"name": "<SPDX id>"}`, for example `[{"name": "CC-BY-4.0"}]`. A Data Package
  `licenses` list is optional; when present it is checked too.
- A `description` on every field. Every number field needs `lusmid:unit` (UCUM, for example `mg`, `N`, `mm`, `%`;
  `1` when dimensionless) or `lusmid:currency`.

In `README.md` (the dataset card), fill in:

- the front matter: `license`, `lusmid_author_role`, `lusmid_reviewer_role` and `lusmid_review_date`. A person
  reviews the card (R11-02).
- the seven sections.
- a `Not for:` list of `- ` lines under Uses.

When you raise the level, change `lusmid_level_claimed` in the card together with `lusmid.level_claimed`.

### Level 2

Set `lusmid.level_claimed` to `"2"` and add the files below. **List every file you add** in the `resources` of
`datapackage.json`. Give each a `name`, its `path`, `"lusmid:role": "evidence"` and a `mediatype`
(`application/json` or `text/csv`). `lusmid build` then fills in its bytes and hash. An unlisted file fails
P1-HASH-01 (R5-05).

A Level 2 package needs these files on top of Level 1:

| File | Needed for |
| --- | --- |
| `provenance.json` | Every package |
| `quality.json` | Every package |
| `dictionary.csv` | Every package |
| `exclusions.csv` (with a `table` column) and `evidence/retained_records.csv` | When the transfer record shows records left out |
| `evidence/refs.json` | Every package |
| `dcat.jsonld` | Public packages |
| `odcs.yaml` | Internal and restricted packages |
| The `gmp_record` evidence files under `evidence/` | `gmp_record` packages: audit-trail references, retention and retention inputs, preprocessing |

`lusmid build` generates `dictionary.csv`, `dcat.jsonld` and `odcs.yaml` from the descriptor and the evidence files.
What the other files must hold, in short:

- **Fields.** Every field gets `lusmid:origin` (`raw` or `derived`). A derived field also names its provenance
  activity in `lusmid:derivedBy`.
- **`provenance.json`.** It holds `activities`. Each has:
  - `id` and `activity_type`: one of `extraction`, `transfer`, `derivation`, `pseudonymisation`, `redaction`,
    `retrieval`, `curation`, `transcription` or `other`.
  - `started_at`, `ended_at`, `code`, `parameters` and `agents`.
  - `used`: source entities carry a `source_system_id`.
  - `generated`: `entity` is the package path, with the file's `sha256` and its `row_count`.

  It also holds one `transfer` block with the counts and control totals. The hashes must chain to the descriptor
  (R9-03). So when a data file changes, update its `generated` sha256.
- **`quality.json`.** It holds `claims`. A claim whose `method_ref` is `lusmid-validate:completeness`
  (or `uniqueness`, `type_conformance`, `code_validity`) is recomputed and must match within its `tolerance`.
- **`evidence/refs.json`.** It lists every pointer the package cites: `ref_id`, `kind`, `system` (in the form
  `prefix:id`), `document_id`, `version` and the rest of the schema. `approval` pointers also carry a `sha256`.
  Without `--qms-index`, pointers are reported as format-only. That blocks only `gmp_record` packages.
- **DCAT (public packages).** An optional top-level `lusmid:dcat` block fills the DCAT-AP recommended properties:
  `theme`, `spatial`, `temporal`, `contact_point`, `publisher_type`, `availability` and `licence_types`. See the
  Airmid example. Without it P1-CAT-01 warns, and warnings do not block.

`build/STAGE2_DESIGN.md` holds the build notes behind these rules. They are written for developers.

### Level 3

Set `lusmid.level_claimed` to `"3"`, and set `lusmid.dataset_role` to say what the package holds (R4-18):

- `full`: every record, with its split (train, tune or test), in one package. Use this for a single dataset.
- `development`: train and tune only. It carries no test data and no test manifest, so P3-LEAK-01 is not run there
  and this does not block the Level 3 advice: the comparison with the test records runs in the custody run
  (P3C-SEP-01, R4-18).
- `test`: the test split only. `monitoring`: baseline data only.

Then add these files under `evidence/` (spec 6.13):

| File | What it holds |
| --- | --- |
| `intended_use.json` | Context of use, criticality, `model_components` (one `{model_family, model_class, role}` per model), subgroups with `min_test_n`, human in the loop, input features, SME approval and its master (R6-25) |
| `split.json`, `splits.csv` | How and when the split was made; the split of every record, with a `table` column (R6-27, R6-28) |
| `labels.json` | Label procedure, labellers, verifiers and agreement per label batch (R6-33) |
| `preprocessing.json` | Pre-processing steps specified before the first test use (R6-35) |
| `monitoring_baseline.json` | Reference distributions of every input feature (R6-36) |
| `model_bindings.csv`, `test_events.csv` | Which model version trained on which dataset version; each acceptance-test use (R6-37, R6-45a) |
| `hitl_log.parquet` | AI output, human decision, change, reviewer and time, when a human in the loop is declared (R6-38) |

Points the table does not show:

- **Data tables.** Every data table carries `is_synthetic` (boolean) on every record. Subgroup columns carry
  `lusmid:subgroup` with the subgroup `id` from `intended_use.json`.
- **Synthetic records.** Fictional data counts as synthetic. For synthetic records, the provenance activity that
  made them carries `synthetic`: `generator`, `justification_ref` (a listed pointer), `generative_ai` and `content`
  (P3-SYN-01).
- **Labels.** Each entry in `labels.json` names the label `field` and a `batch_field` (both `table.column`). So
  every record needs a label-batch column whose values are batch ids in `labels.json`.
- **Masters.** `intended_use.json` and `labels.json` each cite a `master`: a pointer in `refs.json` with a
  `sha256`. P3-DEC-01 can match a master only through `--qms-index`; without it the check warns.
- **Pre-processing.** `preprocessing.json` needs at least one step, even when the data are used raw (P52-1). Each
  step's `activity` names a provenance activity. That activity's `code.repo_commit` or `code.script_version` must
  start with the step's `code_hash` (7 or more hex characters).
- **First test use.** `test_events.csv` records the first acceptance-test use. P3-INT-02 and P3-PRE-01 compare
  against it and are not run without it.
- **Split hash.** `split.json` `dataset_hash` is the sha256 over the sorted lines `<sha256>  <path>` of the split
  tables, in the same form as the transfer control totals.
- **Coverage.** `quality.json` gains a `coverage` section with four parts:
  - `by_split`;
  - `by_subgroup`;
  - `rare_variations`, one per `sample_space.rare` entry;
  - `class_balance`, for each label field and split.

  The self-check recounts every number.

`build/STAGE3_DESIGN.md` holds the developers' build notes. Its section 5 has the table of checks by role.

### Level 3+C (module C)

Module C (spec 4.7, 6.14) is for an AI use whose `criticality` is `critical`; without it such a use never gets the
Level 3 advice (R4-03). It is claimed for a **package set**, not for one package (R4-19): a development package
(train and tune) and a sealed test package (the test split), kept apart so that the test data stays independent of
the people who build the model. Like Level 3 it is provisional: the result is advice only.

1. Build a `full` Level 3 package as above. Add the module C pointers to `refs.json` and an `ai_test_evidence`
   entry to `retention.json` before sealing, so that both members carry them.
2. Split it:

       .venv/Scripts/lusmid seal PACKAGE --dev-out DEV --test-out TEST --code-ref REF_ID

   Both members get `level_claimed` `3+C`. The development package gets every record that is not a test record,
   and `evidence/set.json` (member names, the sealed hash, the `split.json` sha256 and the split-table hashes). It
   gets no test manifest (R6-43). The sealed test package gets the test rows and every evidence row that names
   a test record; seal leaves those rows out of the development package and logs what it withheld. `--code-ref`
   names a `change_control` or `validation_report` pointer in `refs.json`; a `gmp_record` package needs it for
   P1-LIN-02 (seal warns without it).
3. Add the module C records to the development package (spec 6.14), then `lusmid build` it: `custody.json`
   (custody pointers, the no-copies attestation, and the test-access and development ID lists bound to access-log
   exports), `test_plan_ref.json` (bound to the sealed hash), `change_triggers.json` and, when the model comes from
   an outside supplier, `supplier_evidence.json`.
4. Run the acceptance test in the custody environment. Its outputs, `evidence/test_usage_log.csv` and
   `evidence/predictions.parquet`, go into the sealed test package (they are left out of the sealed hash). The
   development package carries a byte-identical copy of the usage log.
5. Check the set in one custody run:

       .venv/Scripts/lusmid validate DEV --custody-env TEST --qms-index qms_index.csv

   The sealed test package is checked first, then the development package: the Level 1 to 3 checks, the 11 P3C
   checks, and P3-SPL-04 over the whole set. The report gains a `set` block and `level3.module_c`. Without
   `--custody-env` the checks that need the sealed package are not run (R15-05), and 3+C is not advised.

`examples/fictional_tablet_plant_set/` is a worked, fictional set (`examples/README.md` says how it was made), and
`conformance/level3c/` has a good set and one broken copy per P3C check. `build/STAGE4_DESIGN.md` holds the
developers' build notes.

## Commands

| Command | What it does |
| --- | --- |
| `lusmid validate PACKAGE` | Runs the checks and writes the report. See the options below. |
| `lusmid init SOURCE` | Drafts a package from a CSV or Parquet file, or a folder of them, and lists what to repair in the export. `--out`, `--name` |
| `lusmid build PACKAGE` | Generates `croissant.json` (one per licence if there are several), `dictionary.csv`, `dcat.jsonld` and `odcs.yaml`. Fills in bytes and sha256 and seals the canonical hash |
| `lusmid fingerprint PACKAGE` | Prints the package fingerprint. Keep it outside the package, for example in your quality system. Later, `--expect-hash FINGERPRINT` on `validate` or `gate` fails when the package is a different one, even when somebody rewrote all its hashes (R5-39) |
| `lusmid diff OLD NEW` | Schema diff between two versions of a package: breaking or not, and the version increase it needs (R14-05) |
| `lusmid seal PACKAGE --dev-out DIR --test-out DIR` | Module C: splits a `full` Level 3 package into a development package and a sealed test package (R6-43). `--code-ref REF_ID` names the pointer written into the seal activity. See "Level 3+C (module C)" above |
| `lusmid gate PACKAGE` | The fail-safe use gate (spec 6.17): may this data be used with the declared AI? See "Use gate" below |
| `lusmid qms-import EXPORT` | Turns the document-list export of your eQMS (CSV or Excel) into `qms_index.csv` and `qms_index.meta.json` for `--qms-index`. Nothing partial is written: any unclear row stops the run. See [docs/QMS_IMPORT.md](docs/QMS_IMPORT.md) |
| `lusmid reconcile`, `audit-review`, `testdata`, `exchange`, `qualify` | Review tools beside the checks. See "Review tools" below |
| `lusmid version` | Prints the tool version and the installed versions of its dependencies |

Options for `lusmid validate`:

| Option | What it does |
| --- | --- |
| `--level 1\|2\|3\|3+C` | Level to check. The default is `lusmid.level_claimed` in the package |
| `--strict` | Counts warnings as failures |
| `--qms-index FILE` | The site's `qms_index.csv` export. A `gmp_record` package needs it at both levels: P2-REC-01 at Level 1, the pointer checks at Level 2. Put a `qms_index.meta.json` next to it (P1-REF-02) |
| `--previous DIR` | The previous frozen version, for P1-VER-01. Without it, P1-VER-01 searches the folder that holds the package folder for an earlier frozen version with the same `name` (latest earlier `lusmid.created_at` wins). A folder there that does not match its own hashes is skipped with a note. The report records the folder used and those skipped in `options.previous_found`. When nothing is found, a first version passes with a note |
| `--verify-release` | Release-verification run: P2-REL-01 checks `release_ref.json` (R6-14). Needs `--out DIR` outside the package, or `--no-report`: the run refuses (exit 3) to write its report into the package, where it would replace the pre-release report that `release_ref.json` cites |
| `--custody-env DIR` | Module C: the sealed test package, for a custody run of a 3+C package set (R4-19). PACKAGE is then the development package |
| `--out DIR` | Folder for the report files |
| `--no-report` | Prints only; writes no report file |
| `--quiet` | Prints only the checks that did not pass, the notes and the result lines. Checks out of scope for the package are counted, not listed |

### Review tools

Five review aids work on exported files. They never change the level of a package, and they can miss problems. Each one writes a report with the SHA-256 of every file it read (`--json`, or `--html` for a printable report with a sign-off box). Run `lusmid <command> --help` for the options.

| Command | What it does |
| --- | --- |
| `lusmid reconcile` | Data move check: compares the export made before a transfer, migration or archive with the export made after it. Missing, added and changed records, lost or emptied columns, and a fingerprint of each data set. [docs/tools/RECONCILE.md](docs/tools/RECONCILE.md) |
| `lusmid audit-review` | Audit trail review aid: flags entries for a closer look (changes without a reason, results changed after entry, reprocessing, changes after approval, shared accounts, audit-trail or clock changes, time problems) and makes a worksheet. [docs/tools/AUDIT_REVIEW.md](docs/tools/AUDIT_REVIEW.md) |
| `lusmid testdata` | AI test data check: rows and IDs in both training and test data, subgroups too small for the confidence you need, generated rows. [docs/tools/TESTDATA.md](docs/tools/TESTDATA.md) |
| `lusmid exchange` | Partner exchange: makes a manifest of files sent to a partner, or checks received files against it. It does not sign. [docs/tools/EXCHANGE.md](docs/tools/EXCHANGE.md) |
| `lusmid qualify` | Qualification kit: records what is installed (one installation fingerprint) and runs the 31 Level 1 conformance cases. It supports your own qualification; it is not a validation |

The same tools, and the LUSMID checks, also run in a web browser without uploading anything: see [checker/README.md](checker/README.md).

### Release (gmp_record, in GMP use)

The release takes four steps:

1. Run `validate` before release. P2-REL-01 is not run, and the run does not block the level.
2. QA releases the package against that pre-release report.
3. Add `release_ref.json`. It holds a `package_release` pointer bound to the package hash and citing the pre-release
   report.
4. Run `validate --verify-release --out DIR`, with `DIR` outside the package (or `--no-report`). The pre-release
   report stays in the package, unchanged: the release record cites it, and a second identical run gives the same
   result. A `--verify-release` run that would write into the package is refused (exit 3).

### Use gate (fail-safe)

`lusmid gate PACKAGE --qms-index FILE --expect-hash FINGERPRINT` answers one question: does anything the site declared block this data from being
used with, or connected to, the declared AI? It starts closed. It exits 0 only when nothing blocks the use, and 5 for
everything else: a broken rule, a missing answer, an unreadable file or a crash. `lusmid validate` runs the same gate
and exits 5 instead of 0 when it is closed.

| Gate | What must be answered |
| --- | --- |
| UG-0 | The files can be read and are bound to the package hash |
| UG-1 | The model rules: for example, no LLM decides a critical GMP step |
| UG-2 | How each AI component is connected, and that no generative or probabilistic one (or learning one, in a critical use) acts before a person approves |
| UG-3 | Data protection (GDPR), when the package holds personal data |
| UG-4 | Each of the 30 EU GMP texts (`data/gmp_rules.json`), for a GMP use |
| UG-5 | The LUSMID checks pass at the level the use needs |
| UG-6 | Whether the medicines are for the US market and, if so, each of the 19 US GMP texts (`data/us_gmp_rules.json`) |
| UG-7 | The EU AI Act: prohibited practices, risk class, AI literacy, informing people |
| UG-8 | When a language model reads free text: which texts it may read and who read them first, that texts are data only, that the model can send or change nothing, who compares every answer |
| UG-9 | For a GMP use: this is the package whose fingerprint the quality system holds (`--expect-hash`, or the release record in the QMS index). Only `lusmid gate` closes for this; `validate` warns |

`--write-form` writes a blank `evidence/use_gate.json` to fill in. `--family F --hosting H` also checks that the AI you
are about to connect is a declared one. The gate reads only what people declare. An open gate is not an approval: QA
decides. It is not legal advice.

## Results

Each check returns one status (spec R15-05):

| Status | Meaning |
| --- | --- |
| `pass` | No problem found. "nothing to check" in the detail means the subject is absent (for example, no list fields) |
| `warn` | A problem that does not block the level, unless `--strict` is set |
| `advisory` | Information only; never blocks |
| `fail` | Blocks every level that includes the check |
| `n/a-justified` | Recorded in `lusmid.not_applicable[]` with a justification, decided_by, decided_at and, for `gmp_record`, a QMS pointer (R4-10). Checks whose subject always exists cannot be n/a (R4-09): 5 at Level 1 (P1-LAY-01, P1-FMT-01, P1-ROLE-01, P1-CRS-01, P1-CRS-02) and 21 at Level 2 |
| `not-run` | One of three cases, each with a reason given. Outside the claimed level. Out of scope for the record class, profile or dataset role: does not block. An input is missing: blocks the level |

Exit codes (R15-06):

| Code | Meaning |
| --- | --- |
| 0 | Claimed level confirmed |
| 1 | Level downgraded |
| 2 | No level reached |
| 3 | Usage, descriptor-parse or internal error |
| 4 | Environment mismatch. Not produced yet; see build/SPEC_ISSUES.md row 5 |
| 5 | Use gate closed (spec 6.17) |

One more rule can lower the confirmed level: a `gmp_record` package is capped at Level 1 while its QMS evidence
(P1-REF-01) is unresolved, missing or marked n/a (R15-10a).

For a Level 3 claim, exit code 0 means Level 2 is confirmed and the Level 3 advice would confirm. A package whose
intended use is `critical` never would-confirm Level 3 without module C (R4-03). For a 3+C claim, exit code 0
means Level 2 is confirmed and the 3+C advice would confirm, which needs a custody run in which both members pass.

## The 28 Level 1 checks

| Check | What it looks at |
| --- | --- |
| P1-LAY-01 | Package layout: required root files, exact names and locations |
| P1-DP-01 | `datapackage.json` validates against the LUSMID 0.1 profile |
| P1-DP-02 | Table values meet their Table Schema v2 rules (types, constraints, keys) |
| P1-DP-03 | Fields have a type and a description; identifiers are strings |
| P1-FMT-01 | Only allowed media types; no table present only as PDF or image |
| P1-LIC-01 | Licences are SPDX or LicenseRef with terms; access, personal data and residency are declared |
| P1-ROLE-01 | Every resource carries a valid `lusmid:role` |
| P1-RPT-01 | The report records spec, profiles, level, baseline, validator, dependencies, date and disclaimer |
| P1-UNIT-01 | Every number field declares a UCUM unit or an ISO 4217 currency |
| P1-TIME-01 | Dates are RFC 3339 full-date; date-times carry an offset |
| P1-CODE-01 | Every code-list table carries a version |
| P1-VAL-01 | No cell holds a placeholder that means missing |
| P1-VAL-02 | Partial dates have a `<field>_precision` column |
| P1-VAL-03 | CSV list fields declare a delimiter that no item contains |
| P1-VAL-04 | Text is Unicode NFC with no control characters other than line feed |
| P1-HASH-01 | Listed files exist and match bytes and sha256; no unlisted files; the canonical hash matches |
| P1-VIEW-01 | Generated views carry the canonical hash or regenerate byte for byte |
| P1-CRS-01 | `croissant.json` has the Croissant 1.1 required properties, and every RecordSet yields records |
| P1-CRS-02 | `conformsTo` lists Croissant 1.1, RAI 1.0 and the LUSMID IRI; minimal RAI and provenance fields |
| P1-CRS-03 | One Croissant file per licence, each listing only its own resources |
| P1-CARD-01 | Dataset card: front matter, the seven sections, a "Not for" list, author and reviewer roles |
| P1-LNT-01 | Wording lint: no compliance or certification claims |
| P1-SEC-01 | No hidden characters and no known text that tries to steer an AI, in tables, the card and the other files (R7-15) |
| P1-SEC-02 | No spreadsheet formulas in tables; no passwords, keys or access tokens anywhere (R7-16) |
| P1-SEC-03 | A package that declares no personal data holds no e-mail address in its tables (R7-17) |
| P2-REC-01 | `gmp_record`: record status, original medium and system of record per table; the scope approval resolves in the QMS index |
| P2-PII-01 | `gmp_record`: actor values match `actor_id_pattern`; e-mail addresses and titled names are flagged |
| P2-PII-02 | `gmp_record`: pseudonymised or redacted tables are derived extracts |

The three P2 checks run at Level 1 for `gmp_record` packages, as the spec's Level 1 table requires.

## The 34 Level 2 checks

Level 2 ("Traceable") adds these checks to the Level 1 checks.

Which checks apply depends on the record class:

| Record class | Checks that apply |
| --- | --- |
| `public_reference` | 11 checks: PRV-01, LIN-01, XFR-01, EXC-01, QUA-01, QUA-02, DIC-01, CAT-01, REF-01, VER-01, ANC-01 |
| `research` | The Level 2 checks whose ID starts with P1, within the rules below |
| `gmp_record` | All 34 |

These rules apply on top of that:

- P1-LIN-02, P1-REF-02 and P1-REF-03 apply to `gmp_record` only.
- P4 checks apply when the package declares their profile (not for `public_reference`).
- CAT-01 applies to public packages.
- ODCS-01 and ODCS-02 apply to internal and restricted packages.
- A check outside the scope is reported as `not-run` with the reason "not in scope", and does not block the level.

| Check | What it looks at |
| --- | --- |
| P1-PRV-01 | `provenance.json` validates; every resource has a generating activity with times, agents and sources with system IDs (R9-01) |
| P1-LIN-01 | Every derived field is traced to an activity with code, parameters and run time; input and output hashes chain back to the descriptor (R9-02, R9-03) |
| P1-LIN-02 | Each activity's code reference carries a change_control or validation_report pointer (R9-01) |
| P1-XFR-01 | The transfer reconciles: source count = package count + package-scope exclusions; control totals match (R9-04) |
| P1-EXC-01 | Every exclusion row is complete; package-scope rows resolve in the retained raw set or its hash list; split and analysis rows refer to records in the package (R9-05) |
| P1-QUA-01 | Every quality claim validates and has a dimension, method, target, result, evidence, date and checker (R10-01) |
| P1-QUA-02 | Recomputed completeness, uniqueness, type conformance and code validity match the declared claims within tolerance (R10-02) |
| P1-DIC-01 | `dictionary.csv` lists exactly the schema fields, in schema order (R5-31) |
| P1-ODCS-01 | `odcs.yaml` meets the ODCS v3.2.0 JSON Schema; LUSMID customProperties carry vendor `lusmid`; `lusmid:packageHash` matches (R5-21, R5-24) |
| P1-ODCS-02 | `odcs.yaml` servers name the system of record and hold no credentials; the context block carries every "Not for" item, residency and external_llm_allowed (R5-22, R5-23) |
| P1-CAT-01 | `dcat.jsonld` meets the DCAT-AP 3.0.1 SHACL shapes; mandatory and range shapes fail, recommended shapes warn (R5-26, R5-27) |
| P1-REF-01 | Every pointer is listed in `evidence/refs.json`, is well formed, and is reported as format-only, resolved, mismatch or attested (R15-10a) |
| P1-REF-02 | The QMS index has a companion `qms_index.meta.json`: source system, exported_at, exported_by and an export_interface_ref pointer (R13-10a) |
| P1-REF-03 | Each activity started while every SOP it cites was effective, and no document it cites was superseded or obsolete at that time |
| P1-SNAP-01 | Lakehouse anchors resolve; any pushdown sampling is declared with method and fraction (R5-35, R5-36) |
| P1-VER-01 | Schema diff against the previous frozen version: breaking changes need a MAJOR version increase (R14-05) |
| P2-ANC-01 | Reports the external anchor of the package hash: anchored (resolved), anchored (format-only) or unanchored (R5-38) |
| P2-ALC-01 | `gmp_record`: every mandatory ALCOA+ role maps to a column or constant; actor, timestamp and source roles have no nulls unless the record is excluded (R6-06) |
| P2-ALC-02 | `gmp_record`: actor values identify an individual; actor_role is separate (R6-07, R13-05) |
| P2-ALC-03 | `gmp_record`: timestamps carry an offset; no recorded_at after the package creation time; sequence fields are monotonic (R6-09) |
| P2-ALC-04 | `gmp_record`: review roles are mapped where the source has a review workflow; non-final records are declared (R6-06a) |
| P2-ALC-05 | `gmp_record`: actor_kind = system only with a validation or SOP pointer and no manual-entry indicator (R6-08) |
| P2-GOV-01 | `gmp_record`: the governance block is complete; the scope-decision and criticality pointers carry sha256 and resolve (R6-10, R6-13) |
| P2-GOV-02 | `gmp_record` used outside GMP: scope_rationale is present, and the card's "Not for" list names the GMP decisions the data must not support (6.1) |
| P2-AUD-01 | `gmp_record`: `audit_trail_refs.json` gives items a) to d) of R6-11 for each source system. It checks presence, form and pointer binding only; the audit trail itself is not checked (R6-12) |
| P2-RET-01 | `gmp_record`: the retention class is valid; retain_until is the maximum over the retention inputs; read-only; restore-test date (R6-15) |
| P2-HYB-01 | `gmp_record` paper or hybrid tables: derived extract; capture-procedure and verification-record pointers; true-copy procedure (R6-05b) |
| P2-MAN-01 | `gmp_record`: manual transcription feeding a critical field has a second-person verification pointer (warning) |
| P2-SDV-01 | `gmp_record`: a source_verification record by a verifier independent of the extraction (R9-04a) |
| P2-TXT-01 | `gmp_record`: every free-text field has a per-record redaction_status column, and redaction is a preprocessing step (R13-06) |
| P2-REL-01 | `gmp_record` in GMP use: `release_ref.json` holds a resolving package_release pointer bound to the package hash (release-verification run, R6-14) |
| P4-QC-01 | `qc-results`: invalidated results are present (not deleted) and carry an investigation pointer (R6-21) |
| P4-QC-02 | `qc-results`: the R6-20 fields are present or mapped, including OOS and OOT flags and processing_method_version |
| P4-BAT-01 | `batch-process`: required batch fields; time series declare sampling, compression, time zone and retrieval mode; only recorded values are raw (R6-23, R6-24) |

## The 23 Level 3 checks

Level 3 ("AI-ready") adds these checks to the Level 2 checks. They are provisional in 0.1 (R4-17). Which ones run
depends on `lusmid.dataset_role` (R4-18): a `monitoring` package skips the split, leakage, pre-processing and
coverage checks; SPL-04, SPL-05, LAB-01 and USE-01 run for `test` and `full`; MON-01 for `monitoring` and `full`;
HIT-01 only when a human in the loop is declared. In a `non_critical` use SPL-04, SPL-05 and LAB-01 warn instead
of failing (R4-16), and any Level 3 check can be recorded as n/a with a justification; INT-01
can never be n/a, and in a `critical` use neither can SPL-01 and SPL-02 (R4-11).

| Check | What it looks at |
| --- | --- |
| P3-INT-01 | `intended_use.json` validates; criticality takes an allowed value; an individual SME approver, a time and a master (R6-25, R4-16) |
| P3-INT-02 | The intended use was approved before the first acceptance-test use and before the test-plan approval (R6-25, R6-45a) |
| P3-INT-03 | Fail-safe: in a critical use every `decision` component is `static_deterministic`, and an `assist` component of another class has human in the loop; no pointer clears it (R6-25a, R6-25b) |
| P3-INT-04 | Human in the loop is declared, described and has a listed operator-monitoring pointer for a probabilistic or generative component, and for a dynamic `assist` component in a critical use; W for a dynamic component in a non-critical use (R6-25c) |
| P3-INT-05 | Each component's family, class and role agree with Table 6.13.1-A; no top-level `model_class` or `model_family` (R6-25d, R6-37a) |
| P3-SUB-01 | Each declared subgroup has a column marked `lusmid:subgroup` (R6-26) |
| P3-SPL-01 | `splits.csv` lists only records in the package and assigns each record exactly once, or as unused or excluded with a reason (R6-27) |
| P3-SPL-02 | No record, split unit or physical object is in more than one of train, tune and test unless a justified overlap is declared (R6-28) |
| P3-SPL-03 | The split came before training and every aggregate normalisation, or test records were captured after training ended (R6-28, R6-29) |
| P3-SPL-04 | Every subgroup value has at least `min_test_n` test records, or an SME justification (R6-31) |
| P3-SPL-05 | Test records have a final review status, or an SME justification covers them (R6-06a) |
| P3-LEAK-01 | Warning: test rows whose normalised features equal a train or tune row's; image perceptual hashes are reported not-run in 0.1 (R6-32) |
| P3-LAB-01 | Every test label has a verification method, a verifier who is not a labeller, and an agreement statistic where several experts labelled (R6-33) |
| P3-SYN-01 | Synthetic records or labels in the test split need a justification pointer; synthetic records in train and tune are reported (R6-34) |
| P3-SYN-02 | `gmp_record`: no synthetic row in a data table outside a `_synthetic` resource (R6-34a) |
| P3-SYN-03 | `is_synthetic` is present and set on every record of every data table (R6-34) |
| P3-PRE-01 | Each pre-processing step's code hash matches its lineage activity; specified before the first test use (R6-35) |
| P3-COV-01 | `quality.json` coverage per split and subgroup matches the data (R6-30, R6-40) |
| P3-MON-01 | A monitoring baseline for every input feature in the intended use (R6-36) |
| P3-BND-01 | Every model binding names an existing dataset version and hash or anchor (R6-37) |
| P3-HIT-01 | Every human-in-the-loop row has an AI output, a human decision, a reviewer and a time (R6-38) |
| P3-DEC-01 | Decision files are bound both ways: the file cites its master, the master cites the file's sha256 (R6-13, R4-16, R9-05a) |
| P3-USE-01 | Warning: the test split was used for more than one acceptance test of the same model (R6-45a) |

A `monitoring` package whose `splits.csv` holds a test split is checked as `full`, and one holding both train and
tune as `development`. In the development package of a package set, P3-SPL-04 runs over the whole set in the custody
run (subgroup values from both members, test counts from the sealed test package) and is not run without it.

## The 11 module C checks (Level 3+C)

Module C adds these checks to the Level 3 checks for a 3+C claim. They run on the development package of a package
set; the checks that need the sealed test package run only in a custody run (`--custody-env`). They are provisional
in 0.1 (R4-17). None of them can be marked n/a (R4-09); P3C-SUP-01 is out of scope when
`intended_use.json` `model_supplier.regulated_user` is true. Findings about sealed records give row numbers and
counts, never test record IDs, because the development package's report must name no test ID (R6-43).

| Check | What it looks at |
| --- | --- |
| P3C-SEP-01 | The development package holds no test rows and no test IDs: record keys, feature hashes recomputed from the sealed test rows, FileSet indexes with record metadata, no test manifest, every listed evidence file; both members bound by `set.json` (R6-43, R4-19) |
| P3C-CUS-01 | `custody.json` is valid; the ACL, access-log, change-log and master pointers resolve; the no-copies attestation has an individual attester and a time (R6-44, R6-13) |
| P3C-IND-01 | The test-access and development ID lists are bound access-log exports; an ID on both lists needs a four-eyes pairing record and an approved justification (R6-44) |
| P3C-LOG-01 | The usage log is chronological with one row per run and pseudonymous user IDs; it reconciles with the loader events; the development copy equals the sealed one (R6-45) |
| P3C-TPL-01 | The test plan binds the sealed hash; otherwise "dataset changed since approval: change-control reference required" (R6-46, R6-18) |
| P3C-TPL-02 | Every subgroup has an acceptance-criterion pointer; a baseline or a justified n/a; the plan was approved before the first test use (R6-46) |
| P3C-PRD-01 | Every test record has a prediction row per tested model version, or a justified `unused` row; confidence, threshold, decision and a listed attribution pointer (R6-47) |
| P3C-DEV-01 | Every run has an outcome; every failed run has a resolved deviation pointer; every unused test record a resolved justification (R6-48) |
| P3C-CHG-01 | Change triggers cover the R6-49 categories, each mapped to a procedure; the recorded configuration hashes match the files and the model record (R6-49, R6-19) |
| P3C-RET-01 | The `ai_test_evidence` retention entry is read-only and restore-tested within its interval; custody pointers and physical test-object sets are kept as long as the evidence (R6-15) |
| P3C-SUP-01 | `supplier_evidence.json` is present and complete when the model supplier is not the regulated user (R6-50) |

## Folder map

| Path | Contents |
| --- | --- |
| `src/lusmid/` | The tool. `checks/` holds one module per group of checks (`l2_*.py` for Level 2, `l3_*.py` for Level 3, `l3c_*.py` for module C); `seal.py` and `level3c.py` hold `lusmid seal` and the package-set run |
| `src/lusmid/data/schemas/` | LUSMID profile, Level 2 file and report schemas. `vendor/` holds the vendored files byte for byte, with sha256 in `SOURCES.json`, plus patched copies (see below the table) |
| `examples/` | The two example packages (see "Try it on the examples") and the fictional module C package set `fictional_tablet_plant_set/` |
| `conformance/` | Level 1: one good package and 27 broken copies (P1-RPT-01 is checked through a report hook on `good`). `conformance/level2/`: `fixtures/` holds two good packages (`good_gmp`, `good_public`) and 34 broken copies, each failing only its own check; `previous/` holds an earlier version for P1-VER-01; plus a QMS index. `conformance/level3/`: `fixtures/` holds a good package per dataset role (`good_development`, `good_test`, `good_monitoring`, `good_full`) and `good_gmp`, and 21 broken copies, each failing (or warning on) only its own check; `qms/` holds each fixture's QMS index. `conformance/level3c/`: two good package sets (`good`, `good_supplier`) and 11 broken sets, each failing only its own P3C check, run 14 times (the good set also without `--custody-env`). Each has an `expected.json` |
| `templates/` | Empty descriptor, field and card templates |
| `checker/` | The browser checker: screens, build script and browser test (see `checker/README.md`) |
| `docs/QMS_IMPORT.md`, `docs/tools/` | QMS import and the review tools |
| `scripts/` | Generators for the examples, fixtures and templates. `interop_check.py`, `interop_l2.py`, `interop_l3.py` and `interop_l3c.py` run the outside-tools tests; `input_sweep.py` and `scale_check.py` the Stage 4 robustness runs |
| `tests/` | The test suite |
| `build/` | Build plans, token log, spec issues list, outside-tools results, input sweep and scale results, Stage 1 to 4 summaries |

`vendor/` holds the Data Package v2 profiles, the ODCS v3.2.0 schema and the DCAT-AP 3.0.1 shapes. Two patched
copies sit next to them:

- The Data Package profiles, patched to add the `list` type (build/SPEC_ISSUES.md row 38).
- The DCAT-AP shapes, patched to replace `sh:shape` with `sh:node` (P26-8).

## Tests and cross-checks

    .venv/Scripts/python -m pytest -q                          # whole suite, about 30 minutes; interop tests skip without the extra
    .venv/Scripts/python scripts/make_fixtures.py --check       # rebuild the Level 1 fixtures and verify all 26
    .venv/Scripts/python scripts/make_fixtures_l2.py --check    # rebuild the Level 2 fixtures, verify all 37 runs, byte-identical
    .venv/Scripts/python scripts/make_templates.py --check
    .venv/Scripts/python scripts/interop_check.py               # interop extra; writes build/INTEROP_RESULTS.md
    .venv/Scripts/python scripts/make_fixtures_l3.py --check    # rebuild the Level 3 fixtures, verify all 30 runs, byte-identical
    .venv/Scripts/python scripts/interop_l2.py                  # Level 2 files read by rdflib, pySHACL, ODCS, prov, pandas, DuckDB
    .venv/Scripts/python scripts/interop_l3.py                  # reruns the two above, then Level 3 files: pandas, DuckDB, pyarrow, mlcroissant, jsonschema
    .venv/Scripts/python scripts/make_fixtures_l3c.py --check   # rebuild the Level 3+C package sets, verify all 14 runs, byte-identical
    .venv/Scripts/python scripts/interop_l3c.py                 # module C files: pandas, DuckDB, pyarrow, jsonschema, Frictionless

## Known limits

- `lusmid build` renews every hash after an edit, also after a bad one. Only a fingerprint kept outside the package shows that the
  whole package was replaced. Record `lusmid fingerprint PACKAGE` in your quality system at release and give it to every later
  `validate` and `gate` with `--expect-hash`.
- P1-SEC-01 finds known forms of text that tries to steer an AI. New wordings get through, so a pass does not show that a text is safe.
- Level 3 and module C (Level 3+C) are provisional (advice only, never reported as confirmed). The 11 module C checks,
  `lusmid seal` and `validate --custody-env` exist and are provisional (R4-17).
- A live copy (`lusmid.frozen` false) gets a level note that its result is no claim of its own (R4-04); the level is
  still reported.
- P3-LEAK-01 does not compute perceptual hashes of images (no imaging library); it reports that part not-run.
- Units are checked against the UCUM grammar and unit table. Text inside braces, such as `{tablet}`, has no meaning in UCUM
  and is not judged. The tool cannot know whether a correct unit is the right one for the values.
- Personal names in free text are flagged only when a title (Dr, Mr, Ms ...) comes before them.
- QMS pointers can be resolved only through a site's `qms_index.csv` export. The tool never contacts a QMS, an
  audit trail or a lakehouse. Anything it cannot see is reported as format-only or attested. A pointer found in
  the index whose details or hashes differ is reported as mismatch, with a warning, and blocks the level wherever a
  resolved pointer is needed.

- `provenance.json` and `quality.json` have no JSON-LD context in the spec. `scripts/interop_l2.py` maps them to
  PROV-O and DQV for the cross-check only (build/SPEC_ISSUES.md P27-1, P27-4).

- Every place where the build had to read or correct the spec is in `build/SPEC_ISSUES.md`. The short list of
  proposed corrections is `build/SPEC_CORRECTIONS.md`.

## Credit

If you share or publish LUSMID, changed or not, the licences require you to credit Priya Life Science. Use this line and keep
both links:

> LUSMID by Priya Life Science, licensed under CC BY 4.0, provided "as is" without warranty. Web page: https://priyalifescience.com/lusmid. Source: https://github.com/priyalifescience/lusmid

Say what you changed. If you share the software, or a product that contains it, also keep `LICENSE` and `NOTICE`. Internal
use needs no credit line. If you say in public that you use LUSMID, we ask you to show it. The credit must not suggest that
Priya Life Science approves you, your product or your data.

## Licence

The software, schemas and shapes in this repository are under the Apache License 2.0 (`LICENSE`). The text of the LUSMID
standard is under CC BY 4.0. The fictional example data is CC0 1.0. Stored third-party vocabularies and schemas keep
their own terms: see `THIRD_PARTY_NOTICES.md`.

## Who makes LUSMID

LUSMID is made in Ireland by [Priya Life Science](https://priyalifescience.com), a life-science publisher founded by
**Sreepriya Prasannan**, Founder & Editor ([ORCID 0009-0002-2392-0806](https://orcid.org/0009-0002-2392-0806)).

**How to cite:** Prasannan, S. and Priya Life Science (2026). *LUSMID: open standard and self-check tool for AI-ready GMP data*, version 0.1.0-draft. https://doi.org/10.5281/zenodo.25329179

<p>
  <a href="https://github.com/priyalifescience"><img alt="Sreepriya Prasannan on GitHub" src="https://img.shields.io/badge/GitHub-Sreepriya%20Prasannan-86BC24?style=for-the-badge&labelColor=111111&logo=github&logoColor=white"></a>
  <a href="https://orcid.org/0009-0002-2392-0806"><img alt="Sreepriya Prasannan on ORCID, 0009-0002-2392-0806" src="https://img.shields.io/badge/ORCID-0009--0002--2392--0806-A6CE39?style=for-the-badge&labelColor=111111&logo=orcid&logoColor=white"></a>
  <a href="https://www.kaggle.com/sreepriyaprasannan"><img alt="Sreepriya Prasannan on Kaggle" src="https://img.shields.io/badge/Kaggle-sreepriyaprasannan-20BEFF?style=for-the-badge&labelColor=111111&logo=kaggle&logoColor=white"></a>
  <a href="https://priyalifescience.com/about"><img alt="About Priya Life Science" src="https://img.shields.io/badge/about-Priya%20Life%20Science-86BC24?style=for-the-badge&labelColor=111111"></a>
</p>

| More from Priya Life Science | |
|---|---|
| [Airmid Éireann](https://github.com/priyalifescience/airmed) | Ireland's open pharma data: 95 open datasets |
| [Ireland Clinical Trials Performance Index](https://github.com/priyalifescience/ireland-trials-index) | Ireland and 10 European countries compared |
| [Private AI server kit](https://github.com/priyalifescience/private-ai-server-kit) | Run a private, local AI server in a small life-science company |
| [EU GMP Annex 22 explained](https://priyalifescience.com/guides/eu-gmp-annex-22) | Our free guide to the draft, section by section |

Comments and corrections: use the [forms](../../issues/new/choose) or write to info@priyalifescience.com.

---

<p align="center">
  <img src="docs/img/lusmid-icon.svg" alt="LUSMID icon" width="56"><br>
  <a href="https://priyalifescience.com/lusmid"><b>priyalifescience.com/lusmid</b></a> ·
  <a href="https://priyalifescience.com/lusmid/standard">Standard</a> ·
  <a href="https://priyalifescience.com/lusmid/guides">Guides</a> ·
  <a href="https://priyalifescience.com/lusmid/proof">Test results</a> ·
  <a href="https://priyalifescience.com/lusmid/legal">Legal</a>
</p>
