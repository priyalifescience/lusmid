"""FROZEN Stage 1 (P11) builder of the fictional tablet plant at Level 1. Do not change.

The committed example (examples/fictional_tablet_plant, scripts/make_examples.py) claims Level 2 since P25. The
Level 1 conformance fixtures (conformance/fixtures, scripts/make_fixtures.py) need a package that claims Level 1, so
that each broken copy fails exactly one Level 1 check and no Level 2 check runs. This module keeps the P11 builder
byte for byte (copied from scripts/make_examples.py as of the last commit before P25); make_examples.make_fictional_level1()
calls it. Everything it writes is FICTIONAL.
"""
import csv
import io
import hashlib
import json
import os
import random
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "src"))

from lusmid.build import build, write_descriptor  # noqa: E402

PROFILE = "https://w3id.org/lusmid/profiles/0.1/datapackage.json"
SPEC = "https://w3id.org/lusmid/spec/0.1"
BASELINE = "xw-2026.12-a22draft2025-07"

DRAFT_NOTE = ("<!-- Draft written with AI assistance on 9 December 2026. Before release a person reviews and edits it, "
              "then fills lusmid_author_role, lusmid_reviewer_role and lusmid_review_date (R11-02, R11-03). -->")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def front_matter(pretty, licence, tags, review):
    r = review or {}
    lines = ["---", f'pretty_name: "{pretty}"', f"license: {licence}", "tags: [" + ", ".join(tags) + "]",
             f"lusmid_spec: {SPEC}", 'lusmid_level_claimed: "1"',
             f'lusmid_author_role: "{r.get("author_role", "")}"',
             f'lusmid_reviewer_role: "{r.get("reviewer_role", "")}"',
             f'lusmid_review_date: "{r.get("review_date", "")}"', "---", ""]
    return "\n".join(lines)


def write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data if isinstance(data, bytes) else data.encode("utf-8"))


def csv_bytes(header, rows):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")  # RFC 4180: quotes values that hold a comma or a quote
    w.writerow(header)
    w.writerows(rows)
    return buf.getvalue().encode("utf-8")


def table(name, path, fields, key, desc, extra=None, role="data"):
    sch = {"fields": fields, "primaryKey": key, "missingValues": [""]}
    sch.update(extra or {})
    return {"name": name, "path": path, "type": "table", "format": "csv", "mediatype": "text/csv",
            "encoding": "utf-8", "lusmid:role": role, "description": desc, "schema": sch}


def f(name, typ, desc, **kw):
    d = {"name": name, "type": typ, "description": desc}
    if typ == "boolean":
        d["trueValues"], d["falseValues"] = ["true"], ["false"]
    d.update(kw)
    return d


# ---- fictional tablet plant ------------------------------------------------------------------------

def ts(day0, minutes):
    import datetime as dt
    t = dt.datetime(2026, 1, 5, 6, 0, tzinfo=dt.timezone.utc) + dt.timedelta(days=day0, minutes=minutes)
    return t.isoformat()


def fictional_rows(seed=20260105):
    rnd = random.Random(seed)
    analysts = ["U-7Q2K9P", "U-5KD20M", "U-3HX8TA", "U-9MW4RC"]
    operators = ["U-2PL6QE", "U-8ZN1VB", "U-4TR7JS"]
    batches, qc, devs = [], [], []
    n = 0
    for i in range(60):
        n += 1
        bid = f"FX-B{n:04d}"
        prod = "PRD-A" if i % 3 else "PRD-B"
        line = "LINE-1" if i % 2 == 0 else "LINE-2"
        start = i * 1.5 * 24 * 60 + rnd.randint(0, 120)
        dur = rnd.randint(9 * 60, 13 * 60)
        theo = 120000 if prod == "PRD-A" else 90000
        y = round(rnd.uniform(94.0, 99.4), 1)
        made = int(round(theo * y / 100))
        op = rnd.choice(operators)
        batches.append([bid, prod, line, ts(0, start), ts(0, start + dur), str(theo), f"{y:.1f}", str(made), op,
                        ts(0, start + dur + 20), "true"])
        tested = start + dur + 24 * 60
        assay = round(rnd.uniform(96.5, 103.5), 1)
        diss = round(rnd.uniform(84.0, 97.0), 1)
        water = round(rnd.uniform(0.8, 2.6), 1)
        if i == 41:
            water = 3.4  # one out-of-specification result, with a deviation
        for code, val, lo, hi in (("ASSAY", assay, "95.0", "105.0"), ("DISS30", diss, "80.0", ""),
                                  ("WATER", water, "", "3.0")):
            ok = (lo == "" or val >= float(lo)) and (hi == "" or val <= float(hi))
            qc.append([f"QC-{len(qc) + 1:06d}", bid, code, rnd.choice(analysts), ts(0, tested + rnd.randint(0, 300)),
                       f"{val:.1f}", lo, hi, "true" if ok else "false", "true"])
        if i in (7, 19, 41, 52):
            k = len(devs) + 1
            text = {7: ("equipment", "Tablet press stopped for 40 minutes; restarted after a bearing check."),
                    19: ("documentation", "Line clearance record signed 15 minutes after the start of compression."),
                    41: ("process", "Water content above the limit in the release test; drying time reviewed."),
                    52: ("environment", "Room humidity above the alert level for two hours during compression.")}[i]
            closed = "" if i == 52 else ts(0, start + dur + 7 * 24 * 60)
            devs.append([f"DEV-2026-{k:03d}", bid, ts(0, start + dur // 2), text[0], text[1],
                         rnd.choice(operators + analysts), closed, "true"])
    return batches, qc, devs


FICT_CARD = """# Fictional tablet plant: batch, QC and deviation records (LUSMID example)

{note}

**Everything in this package is fictional.** The plant, the products, the people (pseudonymous IDs such as U-7Q2K9P
are invented), the systems and every number were generated by a seeded script (`scripts/make_examples.py`) for the
LUSMID self-check tool. It shows the format of a `gmp_record` package. It can never be GMP evidence.

## Motivation

To show what a LUSMID Level 1 package of GMP records looks like, and to test the self-check tool on it. Nobody asked
for this data for a real decision. The fictional QA scope decision QA-SCOPE-0001 places the package in GMP scope so
that the gmp-record items can be shown.

## Composition

Three tables and two code lists. One row of `batch_records` is one fictional tablet batch (60 batches, January to
April 2026, two products, two lines). One row of `qc_results` is one release test result (180 rows: assay,
dissolution at 30 minutes, water content). One row of `deviations` is one deviation (4 rows, one still open). Units
are declared per column: percent for yields and results, a count for tablets. One water result (batch FX-B0042) is
outside its limit, with a deviation. Empty cells mean "no value": an open deviation has no close time, and a test
with a one-sided limit has no lower or upper limit. Every record is synthetic. There is no personal data: actor IDs
are invented and resolve to nobody.

## Collection

Generated by a script with a fixed random seed, not collected from any system. The systems of record named in
`evidence/refs.json` (MES-01, LIMS-01, QMS-01) are fictional, as is the QMS index next to the package.

## Preprocessing/cleaning/labelling

None. The script writes the final values directly. No labels.

## Uses

Learning the LUSMID format, testing tools that read LUSMID packages, and showing the gmp-record items of Level 1.

### Known biases

The numbers come from uniform random ranges, so they show none of the drift, seasonality, shift patterns or
correlations of a real plant. Only one result is out of specification.

Not for:
- any real GMP decision, such as batch release
- training, tuning or testing a real model, or as test evidence for one (Annex 22 draft s.5.6)
- benchmarking real process performance

## Distribution

Public, CC0 1.0. Nothing in it came from a site, so nothing leaves one.

## Maintenance

Maintained with the LUSMID tool by Priya Life Science. Changes follow the tool's version history; the package is
regenerated by `scripts/make_examples.py`, never edited by hand. Report errors to the LUSMID maintainers.
"""


def make_fictional(out, review=None):
    if os.path.exists(out):
        shutil.rmtree(out)
    batches, qc, devs = fictional_rows()
    files = {
        "data/batch_records.csv": csv_bytes(["batch_id", "product_code", "line_id", "started_at", "ended_at",
                                             "theoretical_tablets", "yield_pct", "tablets_made", "operator",
                                             "recorded_at", "is_synthetic"], batches),
        "data/qc_results.csv": csv_bytes(["result_id", "batch_id", "test_code", "analyst", "tested_at",
                                          "result_pct", "limit_min_pct", "limit_max_pct", "within_limits",
                                          "is_synthetic"], qc),
        "data/deviations.csv": csv_bytes(["deviation_id", "batch_id", "opened_at", "category", "summary",
                                          "raised_by", "closed_at", "is_synthetic"], devs),
        "codelists/products.csv": csv_bytes(["code", "label", "version"],
                                            [["PRD-A", "Fictional product A 10 mg tablet", "2026.1"],
                                             ["PRD-B", "Fictional product B 25 mg tablet", "2026.1"]]),
        "codelists/qc_tests.csv": csv_bytes(["code", "label", "version"],
                                            [["ASSAY", "Assay, percent of label claim", "2026.1"],
                                             ["DISS30", "Dissolution at 30 minutes, percent released", "2026.1"],
                                             ["WATER", "Water content, percent w/w", "2026.1"]]),
    }
    scope_doc = b"FICTIONAL QA scope decision QA-SCOPE-0001 version 1: package in GMP scope (example only)."
    scope_sha = sha(scope_doc)
    refs = {"$schema": "https://w3id.org/lusmid/schemas/0.1/refs.schema.json", "refs": [
        {"ref_id": "ref-scope-01", "kind": "approval", "system": "eqms:QMS-01", "document_id": "QA-SCOPE-0001",
         "version": "1", "approved_at": "2026-01-02T10:00:00+00:00", "sha256": scope_sha,
         "retrieved_at": "2026-12-09T08:00:00+00:00", "attested_by": "U-5KD20M"},
        {"ref_id": "ref-mes-01", "kind": "validation_report", "system": "eqms:QMS-01", "document_id": "VAL-MES-0001",
         "version": "3", "retrieved_at": "2026-12-09T08:00:00+00:00", "attested_by": "U-5KD20M"},
        {"ref_id": "ref-lims-01", "kind": "validation_report", "system": "eqms:QMS-01",
         "document_id": "VAL-LIMS-0002", "version": "2", "retrieved_at": "2026-12-09T08:00:00+00:00",
         "attested_by": "U-5KD20M"},
        {"ref_id": "ref-qms-01", "kind": "validation_report", "system": "eqms:QMS-01", "document_id": "VAL-QMS-0001",
         "version": "4", "retrieved_at": "2026-12-09T08:00:00+00:00", "attested_by": "U-5KD20M"}]}
    files["evidence/refs.json"] = (json.dumps(refs, indent=2) + "\n").encode()
    files["README.md"] = (front_matter("Fictional tablet plant (LUSMID example)", "cc0-1.0",
                                       ["tabular", "synthetic", "gmp-format-example"], review)
                          + FICT_CARD.format(note=DRAFT_NOTE)).encode()
    for rel, b in files.items():
        write(os.path.join(out, *rel.split("/")), b)

    def gmp(ref):
        return {"lusmid:recordStatus": "derived_extract", "lusmid:originalMedium": "electronic",
                "lusmid:systemOfRecord": {"ref_id": ref}}
    syn = f("is_synthetic", "boolean", "Always true: every record is fictional (R6-34)")
    actor = "Pseudonymous ID of the person (fictional)"
    res = [
        table("batch_records", "data/batch_records.csv", [
            f("batch_id", "string", "Batch identifier"),
            f("product_code", "string", "Product code", **{"lusmid:vocabulary": "codelists/products.csv"}),
            f("line_id", "string", "Packing line identifier"),
            f("started_at", "datetime", "Start of compression"),
            f("ended_at", "datetime", "End of compression"),
            f("theoretical_tablets", "integer", "Theoretical batch size", **{"lusmid:unit": "{count}"}),
            f("yield_pct", "number", "Batch yield against the theoretical size", **{"lusmid:unit": "%"}),
            f("tablets_made", "integer", "Tablets made", **{"lusmid:unit": "{count}"}),
            f("operator", "string", actor),
            f("recorded_at", "datetime", "When the batch record was completed"),
            syn], ["batch_id"], "Fictional batch records, one row per batch",
            {**gmp("ref-mes-01"), "foreignKeys": [{"fields": ["product_code"],
                                                    "reference": {"resource": "products", "fields": ["code"]}}]}),
        table("qc_results", "data/qc_results.csv", [
            f("result_id", "string", "Result identifier"),
            f("batch_id", "string", "Batch tested"),
            f("test_code", "string", "Test code", **{"lusmid:vocabulary": "codelists/qc_tests.csv"}),
            f("analyst", "string", actor),
            f("tested_at", "datetime", "When the result was entered"),
            f("result_pct", "number", "Reported result", **{"lusmid:unit": "%"}),
            f("limit_min_pct", "number", "Lower limit; empty when the limit is one-sided", **{"lusmid:unit": "%"}),
            f("limit_max_pct", "number", "Upper limit; empty when the limit is one-sided", **{"lusmid:unit": "%"}),
            f("within_limits", "boolean", "Result within its limits"),
            syn], ["result_id"], "Fictional release test results, one row per result",
            {**gmp("ref-lims-01"), "foreignKeys": [
                {"fields": ["batch_id"], "reference": {"resource": "batch_records", "fields": ["batch_id"]}},
                {"fields": ["test_code"], "reference": {"resource": "qc_tests", "fields": ["code"]}}]}),
        table("deviations", "data/deviations.csv", [
            f("deviation_id", "string", "Deviation identifier"),
            f("batch_id", "string", "Batch concerned"),
            f("opened_at", "datetime", "When the deviation was opened"),
            f("category", "string", "Deviation category",
              categories=["equipment", "process", "documentation", "environment"]),
            f("summary", "string", "Short description, no names"),
            f("raised_by", "string", actor),
            f("closed_at", "datetime", "When the deviation was closed; empty while open"),
            syn], ["deviation_id"], "Fictional deviations, one row per deviation",
            {**gmp("ref-qms-01"), "foreignKeys": [
                {"fields": ["batch_id"], "reference": {"resource": "batch_records", "fields": ["batch_id"]}}]}),
        table("products", "codelists/products.csv", [
            f("code", "string", "Product code"), f("label", "string", "Product name (fictional)"),
            f("version", "string", "Code list version")], ["code"], "Code list of fictional products",
            role="codelist"),
        table("qc_tests", "codelists/qc_tests.csv", [
            f("code", "string", "Test code"), f("label", "string", "Test name"),
            f("version", "string", "Code list version")], ["code"], "Code list of release tests", role="codelist"),
    ]
    for r in res:
        r["lusmid:synthetic"] = True
    res += [{"name": "refs", "path": "evidence/refs.json", "lusmid:role": "evidence", "mediatype": "application/json",
             "description": "QMS pointers used in this package (fictional)"},
            {"name": "readme", "path": "README.md", "lusmid:role": "card", "mediatype": "text/markdown"}]
    desc = {
        "$schema": PROFILE,
        "name": "lusmid-example-fictional-tablet-plant",
        "title": "Fictional tablet plant: batch, QC and deviation records (LUSMID example)",
        "description": "FICTIONAL gmp_record example package for the LUSMID self-check tool. Every record is "
                       "synthetic; it can never be GMP evidence.",
        "homepage": "https://priyalifescience.com/lusmid/examples/fictional-tablet-plant",
        "contributors": [{"title": "Priya Life Science (LUSMID maintainers)", "roles": ["creator"]}],
        "licenses": [{"name": "CC0-1.0", "path": "https://creativecommons.org/publicdomain/zero/1.0/"}],
        "lusmid": {
            "spec": SPEC, "level_claimed": "1", "profiles": ["lusmid:gmp-record/0.1"],
            "record_class": "gmp_record", "access": "public", "personal_data": "none",
            "licences": [{"name": "CC0-1.0"}], "dataset_version": "0.1.0+data.2026-12-09", "frozen": True,
            "regulatory_baseline": BASELINE, "created_at": "2026-12-09T09:00:00+00:00",
            "actor_id_pattern": "^U-[A-Z0-9]{6}$", "synthetic_example": True,
            "governance": {"gmp_scope_decision": {"decision": "in_gmp",
                                                  "approval": {"ref_id": "ref-scope-01", "sha256": scope_sha}}},
        },
        "resources": res,
    }
    write_descriptor(out, desc)
    build(out, strict=True)
    qms = ("ref_id,system,document_id,version,status,effective_from,effective_to,approved_at,sha256,bound_sha256\r\n"
           f"ref-scope-01,eqms:QMS-01,QA-SCOPE-0001,1,effective,2026-01-02,,2026-01-02T10:00:00+00:00,{scope_sha},\r\n")
    write(out.rstrip("/\\") + "_qms_index.csv", qms)
    return out


