"""Build the two example packages (P11, raised to Level 2 in P25).

  examples/fictional_tablet_plant/        FICTIONAL gmp_record package (gmp-record + qc-results + batch-process):
                                          a made-up tablet plant, seeded and reproducible, with every Level 2 file
  examples/fictional_tablet_plant_qms_index.csv        the fictional site's QMS index export (outside the package)
  examples/fictional_tablet_plant_qms_index.meta.json  its companion export record (R13-10a)
  examples/airmid_cso_pharma_exports/     one real Airmid Eireann dataset (CSO TSM10, CC BY 4.0), copied unchanged,
                                          public_reference at Level 2 (public-reference subset of checks, spec 4.3)
  examples/fictional_tablet_plant_set/    FICTIONAL module C package set (P47, scripts/example_l3c.py): a critical
                                          use derived from the plant, sealed into dev/ and test/, with its QMS index

Both cards were drafted with AI assistance. R11-02 needs a person to review and edit them. The owner reviewed both
on 9 December 2026 (OWNER_REVIEW below, used by default) and added the contact address. To build the unreviewed
draft state (empty review fields, P1-CARD-01 fails on purpose) use --unreviewed; to record another review:
  python scripts/make_examples.py --author-role ... --reviewer-role ... --review-date YYYY-MM-DD

The fictional package is built pre-release: no release_ref.json, so P2-REL-01 reports not-run "pre-release" and the
report says it is not released for GMP use. release_fictional() shows the QA release step on a copy (tests only).

Airmid facts come only from the Airmid v1 release (dist/v1/catalog.json, the dataset's datapackage.json) and the
collector code of that version (airmed/collectors/cso_pharma_exports.py, airmed 0.2.0). Facts the release does not
record are written as "not recorded in the Airmid v1 release" (AIRMID_NOT_RECORDED).

Run: python scripts/make_examples.py [--out examples] [--airmid-csv PATH]
"""
import argparse
import copy
import csv
import datetime as dt
import hashlib
import io
import json
import os
import random
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "src"))

from lusmid import __version__  # noqa: E402
from lusmid.build import build, write_descriptor  # noqa: E402

AIRMID_CSV_SHA = "2a0a0bf2126378fffabac149fe7b283e19f4a701ffa1166cb599bfa3b491f320"  # Airmid v1 catalog, 2026-10-13
AIRMID_CATALOG_SHA = "b835faa870528e345d0b7f8a5950092b760e99ccc647c6fa1f38e642798cea2c"  # dist/v1/catalog.json
AIRMID_DEFAULT = "../airmid/dist/v1/cso_pharma_exports/cso_pharma_exports.csv"
PROFILE = "https://w3id.org/lusmid/profiles/0.1/datapackage.json"
SPEC = "https://w3id.org/lusmid/spec/0.1"
S = "https://w3id.org/lusmid/schemas/0.1/"
BASELINE = "xw-2026.12-a22draft2025-07"
CREATED_AT = "2026-12-09T09:00:00+00:00"
QUALITY_EVIDENCE = "conformance_report.json#P1-QUA-02"  # spec 10.6 example form (helpers_l2_p18)

# The owner's review of both cards (R11-02, R11-03): roles only, no names.
OWNER_REVIEW = {"author_role": "Founder & Editor, Priya Life Science",
                "reviewer_role": "Data editor, Priya Life Science", "review_date": "2026-12-09"}
CONTACT_EMAIL = "info@priyalifescience.com"

DRAFT_NOTE = ("<!-- Draft written with AI assistance on 9 December 2026. Before release a person reviews and edits it, "
              "then fills lusmid_author_role, lusmid_reviewer_role and lusmid_review_date (R11-02, R11-03). -->")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def list_hash(entries):
    """control_totals.after for kind sha256 (spec_issues_P16): sha256 of sorted '<sha256>  <path>\\n' lines."""
    return sha("".join(sorted(f"{h}  {p}\n" for p, h in entries)).encode("utf-8"))


def card_note(review):
    """The card's HTML comment: the draft note until a review is recorded, then who reviewed it and when."""
    if not review or not all(review.get(k) for k in ("author_role", "reviewer_role", "review_date")):
        return DRAFT_NOTE
    return (f"<!-- Drafted with AI assistance on 9 December 2026; reviewed and edited by a person "
            f"({review['reviewer_role']}) on {review['review_date']} (R11-02, R11-03). -->")


def front_matter(pretty, licence, tags, review, level="2"):
    r = review or {}
    lines = ["---", f'pretty_name: "{pretty}"', f"license: {licence}", "tags: [" + ", ".join(tags) + "]",
             f"lusmid_spec: {SPEC}", f'lusmid_level_claimed: "{level}"',
             f'lusmid_author_role: "{r.get("author_role", "")}"',
             f'lusmid_reviewer_role: "{r.get("reviewer_role", "")}"',
             f'lusmid_review_date: "{r.get("review_date", "")}"', "---", ""]
    return "\n".join(lines)


def write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(data if isinstance(data, bytes) else data.encode("utf-8"))


def csv_bytes(header, rows):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")  # RFC 4180: quotes values that hold a comma or a quote
    w.writerow(header)
    w.writerows(rows)
    return buf.getvalue().encode("utf-8")


def json_bytes(obj):
    return (json.dumps(obj, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def table(name, path, fields, key, desc, extra=None, role="data"):
    sch = {"fields": fields, "primaryKey": key, "missingValues": [""]}
    sch.update(extra or {})
    return {"name": name, "path": path, "type": "table", "format": "csv", "mediatype": "text/csv",
            "encoding": "utf-8", "lusmid:role": role, "description": desc, "schema": sch}


def f(name, typ, desc, origin="raw", **kw):
    d = {"name": name, "type": typ, "description": desc, "lusmid:origin": origin}
    if typ == "boolean":
        d["trueValues"], d["falseValues"] = ["true"], ["false"]
    d.update(kw)
    return d


def derived(name, typ, desc, activity, **kw):
    return f(name, typ, desc, origin="derived", **{"lusmid:derivedBy": activity}, **kw)


def evidence(name, path, desc, mediatype="application/json"):
    return {"name": name, "path": path, "lusmid:role": "evidence", "mediatype": mediatype, "description": desc}


def view(name, path, mediatype, desc):
    """Generated views listed up front so they get the right media type (helpers_l2_p20, spec_issues_P20 P20-1)."""
    return {"name": name, "path": path, "lusmid:role": "view", "mediatype": mediatype, "description": desc}


# ---- quality measures (definitions in build/STAGE2_DESIGN.md 5; same as helpers_l2._measure) ---------------

def measure(kind, values, allowed=None, parse=None):
    present = [v for v in values if v != ""]
    if kind == "completeness":
        return len(present) / len(values) if values else 1.0
    if not present:
        return 1.0
    if kind == "uniqueness":
        return len(set(present)) / len(present)
    if kind == "type_conformance":
        ok = 0
        for v in present:
            try:
                parse(v)
                ok += 1
            except ValueError:
                pass
        return ok / len(present)
    if kind == "code_validity":
        return sum(1 for v in present if v in allowed) / len(present)
    raise ValueError(kind)


SUBDIM = {"completeness": ("extensiveness", "completeness"), "uniqueness": ("coherence", "uniqueness"),
          "type_conformance": ("coherence", "conformance"), "code_validity": ("coherence", "conformance")}


def claim(cid, table_name, field, kind, values, target, checked_at, role, allowed=None, parse=None):
    dim, sub = SUBDIM[kind]
    return {"id": cid, "dimension": dim, "sub_dimension": sub, "scope": {"table": table_name, "field": field},
            "measure": kind, "method_ref": f"lusmid-validate:{kind}",
            "result": round(measure(kind, values, allowed, parse), 4), "target": target, "tolerance": 0.0005,
            "evidence": QUALITY_EVIDENCE, "checked_at": checked_at, "checked_by_role": role,
            "tool": "lusmid-validate", "tool_version": __version__}


def col(header, rows, name):
    i = header.index(name)
    return [r[i] for r in rows]


def parse_yearmonth(v):
    m = re.fullmatch(r"(\d{4})-(\d{2})", v)
    if not m or not 1 <= int(m.group(2)) <= 12:
        raise ValueError(v)
    return v


def plus_years(day, n):
    d = dt.date.fromisoformat(day)
    try:
        return d.replace(year=d.year + n).isoformat()
    except ValueError:  # 29 February -> 28 February (same rule as P2-RET-01)
        return d.replace(year=d.year + n, day=28).isoformat()


# ==== fictional tablet plant (gmp_record, Level 2) ============================================================

SYSTEMS = {"lims": "lims:LIMS-01", "mes": "mes:MES-01", "qms": "eqms:QMS-01", "hist": "historian:HIST-01"}
ANALYSTS = ["U-7Q2K9P", "U-4TR7JS", "U-1LV8XN"]
OPERATORS = ["U-2PL6QE", "U-8ZN1VB", "U-5JA3GT"]
QC_REVIEWER = "U-6WB3NF"     # second-person review of QC results (fictional)
PROD_REVIEWER = "U-0RT4HJ"   # second-person review of batch records (fictional)
QA = "U-5KD20M"              # fictional QA person: e-signs batch records, attests pointers
ENGINEER = "U-3HX8TA"        # fictional data engineer who runs the extraction
VERIFIER = "U-9MW4RC"        # fictional second person, independent of the extraction (R9-04a)
# Pseudonymisation (fictional): pseudonym -> source-system user ID. The map itself stays in the fictional QMS.
SOURCE_ID = {"U-7Q2K9P": "LIMSUSR-0042", "U-4TR7JS": "LIMSUSR-0017", "U-1LV8XN": "LIMSUSR-0051",
             "U-2PL6QE": "MESUSR-0105", "U-8ZN1VB": "MESUSR-0211", "U-5JA3GT": "MESUSR-0168",
             "U-6WB3NF": "LIMSUSR-0003", "U-0RT4HJ": "MESUSR-0009", QA: "QMSUSR-0007"}
ACTOR_COLS = ("analyst", "reviewed_by", "operator", "approved_by", "raised_by")
CODE = {"repo_commit": "4e7a1c9b2d5f8a0c3e6b9d2f5a8c1e4b7d0a3f6c", "change_control_ref": "ref-cc-etl-01"}
SCOPE_DOC = b"FICTIONAL QA scope decision QA-SCOPE-0001 version 1: package in GMP scope (example only)."

BATCH_HEADER = ["batch_id", "product_code", "line_id", "started_at", "ended_at", "theoretical_tablets", "yield_pct",
                "tablets_made", "operator", "operator_role", "recorded_at", "review_status", "reviewed_by",
                "reviewed_at", "approved_by", "approved_at", "signature_meaning", "is_synthetic"]
PHASE_HEADER = ["record_id", "batch_id", "product_code", "material_id", "line_id", "equipment_id", "recipe_id",
                "recipe_version", "unit_procedure_id", "operation_id", "phase_id", "phase_start", "phase_end",
                "parameter_tag", "setpoint", "actual_value", "unit", "operator", "operator_role", "recorded_at",
                "review_status", "reviewed_by", "reviewed_at", "approved_by", "approved_at", "signature_meaning",
                "is_synthetic"]
QC_HEADER = ["result_id", "sample_id", "batch_id", "test_code", "test_method_id", "test_method_version", "spec_id",
             "specification_version", "limit_min_pct", "limit_max_pct", "result_pct", "unit", "within_limits",
             "analyst", "analyst_role", "instrument_id", "processing_method_version", "raw_data_ref", "oos_flag",
             "oot_flag", "result_status", "investigation_ref", "tested_at", "review_status", "reviewed_by",
             "reviewed_at", "is_synthetic"]
TS_HEADER = ["point_id", "sequence", "tag_id", "ts", "value", "unit", "hist_quality", "batch_id", "equipment_id",
             "is_synthetic"]
DEV_HEADER = ["deviation_id", "batch_id", "opened_at", "category", "summary", "redaction_status", "raised_by",
              "raised_by_role", "closed_at", "review_status", "reviewed_by", "reviewed_at", "is_synthetic"]
OOS_BATCH = 41  # batch FX-B0042: one water result outside its limit, with a deviation and an investigation pointer
TS_BATCH = 0    # batch FX-B0001: drying-phase historian values (the time-series table)
TS_DUPLICATE = "TS-000008"  # the historian returned TS-000007 twice; the copy is excluded (exclusions.csv)


def ts(day0, minutes):
    t = dt.datetime(2026, 1, 5, 6, 0, tzinfo=dt.timezone.utc) + dt.timedelta(days=day0, minutes=minutes)
    return t.isoformat()


def fictional_rows(seed=20260105):
    """Final (packaged) rows. Values come from the Stage 1 generator (same seed and draw order); P25 added the
    Level 2 columns, drawn from a second generator so the Stage 1 values do not move."""
    rnd = random.Random(seed)
    rnd2 = random.Random(seed + 1)
    batches, phases, qc, devs, retention = [], [], [], [], []
    drying_start = None
    for i in range(60):
        bid = f"FX-B{i + 1:04d}"
        prod = "PRD-A" if i % 3 else "PRD-B"
        line = "LINE-1" if i % 2 == 0 else "LINE-2"
        start = i * 1.5 * 24 * 60 + rnd.randint(0, 120)
        dur = rnd.randint(9 * 60, 13 * 60)
        theo = 120000 if prod == "PRD-A" else 90000
        y = round(rnd.uniform(94.0, 99.4), 1)
        made = int(round(theo * y / 100))
        op = rnd.choice(OPERATORS)
        end = start + dur
        rec, rev, sig = end + 20, end + 180, end + 2 * 24 * 60  # QA e-signs after QC review
        meaning = "QA review of the executed batch record"
        batches.append([bid, prod, line, ts(0, start), ts(0, end), str(theo), f"{y:.1f}", str(made), op, "operator",
                        ts(0, rec), "approved", PROD_REVIEWER, ts(0, rev), QA, ts(0, sig), meaning, "true"])
        # two phase parameters per batch (batch-process profile, R6-23)
        n = len(phases)
        unit_no = "01" if line == "LINE-1" else "02"
        for k, (up, op_id, ph, eq, tag, sp, p0, p1) in enumerate((
                ("UP-GRAN", "OP-GRAN-01", "PH-WET-MIX", f"EQ-GRAN-{unit_no}", "TT-101", 25.0, 30, 150),
                ("UP-DRY", "OP-DRY-01", "PH-DRY", f"EQ-DRY-{unit_no}", "TT-201", 60.0, 180, 330))):
            act = round(sp + rnd2.uniform(-0.8, 0.8), 1)
            phases.append([f"BP-{n + k + 1:05d}", bid, prod, "MAT-API-" + prod[-1], line, eq, "RCP-" + prod,
                           "3.2.0", up, op_id, ph, ts(0, start + p0), ts(0, start + p1), tag, f"{sp:.1f}",
                           f"{act:.1f}", "Cel", op, "operator", ts(0, start + p1 + 10), "approved", PROD_REVIEWER,
                           ts(0, rev), QA, ts(0, sig), meaning, "true"])
            if i == TS_BATCH and up == "UP-DRY":
                drying_start = start + p0
        tested = end + 24 * 60
        assay = round(rnd.uniform(96.5, 103.5), 1)
        diss = round(rnd.uniform(84.0, 97.0), 1)
        water = round(rnd.uniform(0.8, 2.6), 1)
        if i == OOS_BATCH:
            water = 3.4  # one out-of-specification result, with a deviation
        for code, val, lo, hi in (("ASSAY", assay, "95.0", "105.0"), ("DISS30", diss, "80.0", ""),
                                  ("WATER", water, "", "3.0")):
            ok = (lo == "" or val >= float(lo)) and (hi == "" or val <= float(hi))
            m = len(qc) + 1
            analyst = rnd.choice(ANALYSTS)
            t_at = tested + rnd.randint(0, 300)
            inst = {"ASSAY": rnd2.choice(["INS-HPLC-01", "INS-HPLC-02"]), "DISS30": "INS-DISS-01",
                    "WATER": "INS-KF-01"}[code]
            raw = f"cds:CDS-01/RUN-{m:05d}" if code != "WATER" else f"lims:LIMS-01/KF-{m:05d}"
            qc.append([f"QC-{m:06d}", f"SMP-{bid}-{code}", bid, code, f"TM-{code}", "2.1.0", f"SPEC-{prod}-{code}",
                       "4.0.0", lo, hi, f"{val:.1f}", "%", "true" if ok else "false", analyst, "qc_analyst", inst,
                       "PM-3.1" if code == "ASSAY" else "PM-1.0", raw, "false" if ok else "true", "false",
                       "reportable", "" if ok else "ref-inv-01", ts(0, t_at), "approved", QC_REVIEWER,
                       ts(0, t_at + 180), "true"])
        if i in (7, 19, 41, 52):
            k = len(devs) + 1
            text = {7: ("equipment", "Tablet press stopped for 40 minutes; {who} restarted it after a bearing check.",
                        "U-2PL6QE"),
                    19: ("documentation", "Line clearance record signed 15 minutes after the start of compression.",
                         None),
                    41: ("process", "Water content above the limit in the release test; drying time reviewed.", None),
                    52: ("environment", "Room humidity above the alert level for two hours during compression.",
                         None)}[i]
            raiser = rnd.choice(OPERATORS + ANALYSTS)
            closed = "" if i == 52 else ts(0, end + 7 * 24 * 60)
            done = closed != ""
            opened = tested + 360 if i == OOS_BATCH else start + dur // 2  # the OOS deviation follows the test
            devs.append([f"DEV-2026-{k:03d}", bid, ts(0, opened), text[0], text[1], text[2],
                         raiser, "operator" if raiser in OPERATORS else "qc_analyst", closed,
                         "approved" if done else "entered", QA if done else "",
                         ts(0, end + 7 * 24 * 60 + 60) if done else "", "true"])
        qp = (dt.datetime(2026, 1, 5) + dt.timedelta(minutes=end) + dt.timedelta(days=9)).date()
        made_on = (dt.datetime(2026, 1, 5) + dt.timedelta(minutes=start)).date().replace(day=1)
        nxt = (made_on + dt.timedelta(days=32)).replace(day=1)
        exp = nxt.replace(year=nxt.year + 2) - dt.timedelta(days=1)  # end of the month of manufacture + 2 years
        retention.append([bid, exp.isoformat(), qp.isoformat(), "", "fictional"])
    # deviation free text: the packaged text is pseudonymised; the source text names the source user ID
    final_devs, source_devs = [], []
    for d in devs:
        who = d[5]
        final_devs.append(d[:4] + [d[4].format(who=f"[PSEUDONYM {who}]") if who else d[4],
                                   "pseudonymised" if who else "not_needed"] + d[6:])
        source_devs.append(d[:4] + [d[4].format(who=SOURCE_ID[who]) if who else d[4], ""] + d[6:])
    # historian values for the drying phase of FX-B0001, long form, one point per tag per minute
    rnd3 = random.Random(seed + 2)
    series, seq = [], 0
    for minute in range(12):
        for tag, base in (("TT-201", 60.0), ("TT-202", 41.0)):
            seq += 1
            series.append([f"TS-{seq:06d}", str(seq), tag, ts(0, drying_start + minute),
                           f"{base + rnd3.uniform(-0.4, 0.4):.1f}", "Cel", "good", f"FX-B{TS_BATCH + 1:04d}",
                           "EQ-DRY-01", "true"])
            if seq == 7:
                seq += 1  # TS-000008 (the duplicate) was removed; ids and sequence numbers keep their source values
    extract = []
    for r in series:
        extract.append(r)
        if r[0] == "TS-000007":
            dup = list(r)
            dup[0], dup[1] = TS_DUPLICATE, "8"
            extract.append(dup)
    return dict(batches=batches, phases=phases, qc=qc, devs=final_devs, source_devs=source_devs, series=series,
                series_extract=extract, retention=retention)


def to_source_ids(header, rows):
    """Undo the pseudonymisation for the (fictional) pre-pseudonymisation extracts."""
    idx = [i for i, h in enumerate(header) if h in ACTOR_COLS]
    out = []
    for r in rows:
        r = list(r)
        for i in idx:
            r[i] = SOURCE_ID.get(r[i], r[i])
        out.append(r)
    return out


def doc_sha(name):
    if name == "scope":
        return sha(SCOPE_DOC)
    return sha(f"FICTIONAL QMS record '{name}' for the LUSMID example package".encode())


def fictional_refs(extra=None):
    def p(ref_id, kind, doc, version="1", **kw):
        d = {"ref_id": ref_id, "kind": kind, "system": SYSTEMS["qms"], "document_id": doc, "version": version}
        d.update(kw)
        d.update(retrieved_at="2026-12-09T08:00:00+00:00", attested_by=QA)
        return d
    refs = [
        p("ref-scope-01", "approval", "QA-SCOPE-0001", approved_at="2026-01-02T10:00:00+00:00",
          sha256=doc_sha("scope")),
        p("ref-crit-01", "approval", "QA-CRIT-0001", approved_at="2026-01-02T11:00:00+00:00",
          sha256=doc_sha("criticality")),
        p("ref-risk-01", "approval", "QA-RISK-0001", approved_at="2026-01-02T11:30:00+00:00", sha256=doc_sha("risk")),
        p("ref-val-lims-01", "validation_report", "VAL-LIMS-0002", "2"),
        p("ref-val-mes-01", "validation_report", "VAL-MES-0001", "3"),
        p("ref-val-qms-01", "validation_report", "VAL-QMS-0001", "4"),
        p("ref-val-hist-01", "validation_report", "VAL-HIST-0001", "2"),
        p("ref-val-hist-auto-01", "validation_report", "VAL-HIST-0003", "1"),
        p("ref-cc-etl-01", "change_control", "CC-2026-0412", "1"),
        p("ref-sop-extract-01", "sop", "SOP-DATA-0007", "2", effective_from="2026-01-01"),
        p("ref-idmap-01", "verification_record", "IDMAP-PSEUDO-0001", "12"),
        p("ref-xfer-at-01", "audit_trail_export", "ATX-XFER-2026-12-08", "1"),
        p("ref-sdv-01", "verification_record", "SDV-2026-12-08", "1"),
        p("ref-inv-01", "deviation", "DEV-2026-003", "1"),
        p("ref-atr-xfer-01", "verification_record", "ATR-XFER-2026-12-08", "1"),
    ]
    for key in SYSTEMS:
        up = key.upper()
        refs += [p(f"ref-sop-atr-{key}", "sop", f"SOP-ATR-{up}", "3", effective_from="2026-01-01"),
                 p(f"ref-atr-routine-{key}", "verification_record", f"ATR-ROUTINE-{up}-2026-04", "1"),
                 p(f"ref-at-copy-{key}", "audit_trail_export", f"ATX-COPY-{up}", "1")]
    if extra:
        refs += extra(p)
    return refs


QMS_HEADER = ["ref_id", "system", "document_id", "version", "status", "effective_from", "effective_to", "approved_at",
              "sha256", "bound_sha256"]
EXPORT_IF = {"ref_id": "ref-qms-export-if-01", "kind": "validation_report", "system": SYSTEMS["qms"],
             "document_id": "VAL-QMS-EXPORT-0002", "version": "1", "retrieved_at": "2026-12-09T08:00:00+00:00",
             "attested_by": QA}


def qms_rows(refs):
    rows = []
    for p in refs + [EXPORT_IF]:
        r = {k: p.get(k, "") for k in QMS_HEADER}
        r["status"] = "effective"
        r["effective_from"] = p.get("effective_from") or ("2026-01-02" if p["ref_id"] == "ref-scope-01"
                                                          else "2026-01-01")
        rows.append(r)
    return rows


def write_qms(path, rows):
    write(path, csv_bytes(QMS_HEADER, [[str(r.get(k, "")) for k in QMS_HEADER] for r in rows]))


FICT_CARD = """# Fictional tablet plant: batch, process, QC and deviation records (LUSMID example)

{note}

**Everything in this package is fictional.** The plant, the products, the people (pseudonymous IDs such as U-7Q2K9P
are invented), the systems (LIMS-01, MES-01, QMS-01, HIST-01), the QMS records the pointers name and every number
were generated by a seeded script (`scripts/make_examples.py`) for the LUSMID self-check tool. It shows the format of
a Level 3 `gmp_record` package with the qc-results and batch-process profiles: the GMP records, and the evidence for
a fictional AI use built on them. It can never be GMP evidence, and the fictional model FX-DISS-RISK does not exist.

## Motivation

To show what a LUSMID Level 3 package of GMP records looks like, and to test the self-check tool on it. Nobody asked
for this data for a real decision. The fictional QA scope decision QA-SCOPE-0001 places the package in GMP scope so
that every gmp-record item can be shown. The fictional AI use (`evidence/intended_use.json`, non-critical, a person
decides): order the QC batch-review queue by the risk that dissolution at 30 minutes comes out low, so a QC reviewer
looks at those batches first. The reviewer decides every batch.

## Composition

Five tables and three code lists. One row of `batch_records` is one fictional tablet batch (60 batches, January to
April 2026, two products, two lines). One row of `batch_phase_parameters` is one process parameter of one phase (two
per batch: wet-mix temperature and dryer inlet temperature, 120 rows). `process_timeseries` holds historian values of
the drying phase of batch FX-B0001 in long form (24 rows, two temperature tags, one point per minute). One row of
`qc_results` is one release test result (180 rows: assay, dissolution at 30 minutes, water content), with test
method, specification, instrument, raw-data location and OOS/OOT flags. One row of `deviations` is one deviation (4
rows, one still open and not yet reviewed). One row of `dissolution_model_features` is one batch with four process
and release features, a dissolution-risk label and its split (60 rows: 36 train, 8 tune, 16 test, stratified by
product and line; `evidence/splits.csv`). Units are declared per column. One water result (batch FX-B0042) is
outside its limit; it stays reportable, flagged OOS, and points to deviation DEV-2026-003. Empty cells mean "no
value": an open deviation has no close time, and a test with a one-sided limit has no lower or upper limit. Every
record is synthetic. Actor IDs are pseudonyms of invented source-system users; the identity map stays in the
fictional QMS.

## Collection

Generated by a script with a fixed random seed, not collected from any system. The package describes the fictional
path a real one would take: extraction from LIMS-01, MES-01, QMS-01 and HIST-01 through validated interfaces, with a
transfer check and a second-person source verification (`provenance.json`). One duplicated historian point was removed
and is listed in `exclusions.csv`. Every QMS record the pointers in `evidence/refs.json` name is fictional, as is the
QMS index next to the package.

## Preprocessing/cleaning/labelling

Fictional steps, each a provenance activity: removal of one duplicate historian point, derivation of
`within_limits` from the result and its limits, pseudonymisation of actor IDs and of a user ID in one deviation text
(each deviation row carries a `redaction_status`), derivation of the per-batch model features, the split, and one
normalisation fitted on the training split after the split (`evidence/preprocessing.json`). Labels: a batch is "at
risk" when its dissolution result is below 87 %, from the fictional release test, verified by a second person
(`evidence/labels.json`).

## Uses

Learning the LUSMID format, testing tools that read LUSMID packages, and showing the Level 2 gmp-record, qc-results
and batch-process items and the Level 3 evidence for a fictional AI use (intended use, splits, labels, coverage,
monitoring baseline, model bindings and the log of a fictional pilot review in which a person decided). Level 3 is
provisional in LUSMID 0.1.

### Known biases

The numbers come from uniform random ranges, so they show none of the drift, seasonality, shift patterns or
correlations of a real plant. Only one result is out of specification and no result was invalidated. The
dissolution-risk label is not related to the features in any real way, so no model can learn anything from them.
Product B has fewer batches than product A (20 against 40); the test split holds 6 and 10.

Not for:
- any real GMP decision, such as batch release
- training, tuning or testing a real model, or as test evidence for one (Annex 22 draft s.5.6)
- benchmarking real process performance

## Distribution

The package is marked `restricted`, with residency IE and no external LLM use, to show the format of a GMP exchange
package (R4-08). Because nothing in it is real, the example files themselves are published under CC0 1.0.

## Maintenance

Maintained with the LUSMID tool by Priya Life Science. Changes follow the tool's version history; the package is
regenerated by `scripts/make_examples.py`, never edited by hand. Report errors to Priya Life Science at
info@priyalifescience.com or through priyalifescience.com.
"""


def make_fictional(out, review=None, level3=True):
    """The fictional gmp_record example. level3=True (P37) adds the fictional AI use and its Level 3 evidence
    (scripts/example_l3.py) and claims Level 3; level3=False builds the Level 2 package of P25."""
    if os.path.exists(out):
        shutil.rmtree(out)
    rows = fictional_rows()
    l3 = None
    if level3:
        if HERE not in sys.path:
            sys.path.insert(0, HERE)
        from example_l3 import Level3
        l3 = Level3(rows, {"batches": BATCH_HEADER, "phases": PHASE_HEADER, "qc": QC_HEADER})
    batches, phases, qc, devs, series = rows["batches"], rows["phases"], rows["qc"], rows["devs"], rows["series"]
    review_codes = [["entered", "Entered, not reviewed", "false", "2026.1.0"],
                    ["reviewed", "Second-person reviewed", "true", "2026.1.0"],
                    ["approved", "Signed off with e-signature", "true", "2026.1.0"]]
    files = {
        "data/batch_records.csv": csv_bytes(BATCH_HEADER, batches),
        "data/batch_phase_parameters.csv": csv_bytes(PHASE_HEADER, phases),
        "data/process_timeseries.csv": csv_bytes(TS_HEADER, series),
        "data/qc_results.csv": csv_bytes(QC_HEADER, qc),
        "data/deviations.csv": csv_bytes(DEV_HEADER, devs),
        "codelists/products.csv": csv_bytes(["code", "label", "version"],
                                            [["PRD-A", "Fictional product A 10 mg tablet", "2026.1.0"],
                                             ["PRD-B", "Fictional product B 25 mg tablet", "2026.1.0"]]),
        "codelists/qc_tests.csv": csv_bytes(["code", "label", "version"],
                                            [["ASSAY", "Assay, percent of label claim", "2026.1.0"],
                                             ["DISS30", "Dissolution at 30 minutes, percent released", "2026.1.0"],
                                             ["WATER", "Water content, percent w/w", "2026.1.0"]]),
        "codelists/review_status.csv": csv_bytes(["code", "label", "final", "version"], review_codes),
    }
    if l3:
        files.update(l3.files)
    H = {k: sha(v) for k, v in files.items()}
    data_paths = [p for p in files if p.startswith("data/")]
    counts = {"data/batch_records.csv": len(batches), "data/batch_phase_parameters.csv": len(phases),
              "data/process_timeseries.csv": len(series), "data/qc_results.csv": len(qc),
              "data/deviations.csv": len(devs)}
    if l3:
        counts["data/dissolution_model_features.csv"] = len(l3.recs)
    # intermediates (never packaged; only their hashes are recorded): extract -> curate / derive -> pseudonymise
    wl = QC_HEADER.index("within_limits")
    qc_hdr_x = [h for h in QC_HEADER if h != "within_limits"]
    x_qc = csv_bytes(qc_hdr_x, to_source_ids(qc_hdr_x, [r[:wl] + r[wl + 1:] for r in qc]))
    x_qc_d = csv_bytes(QC_HEADER, to_source_ids(QC_HEADER, qc))
    x_batch = csv_bytes(BATCH_HEADER, to_source_ids(BATCH_HEADER, batches))
    x_phase = csv_bytes(PHASE_HEADER, to_source_ids(PHASE_HEADER, phases))
    x_ts = csv_bytes(TS_HEADER, rows["series_extract"])
    x_dev = csv_bytes(DEV_HEADER, to_source_ids(DEV_HEADER, rows["source_devs"]))

    files["exclusions.csv"] = csv_bytes(
        ["record_id", "exclusion_scope", "reason_code", "justification", "decided_by", "decided_at", "retained_in",
         "table"],
        [[TS_DUPLICATE, "package", "DUPLICATE_POINT",
          "Historian returned TS-000007 twice; rule DUP-01 of the site's exclusion rule set (fictional)", ENGINEER,
          "2026-12-08T09:20:00+00:00", "sha256:" + sha(x_ts), "process_timeseries"]])
    files["evidence/retained_records.csv"] = csv_bytes(
        ["retained_in", "record_id", "record_sha256"],
        [["sha256:" + sha(x_ts), next(csv.reader([ln]))[0], sha(ln.encode("utf-8"))]
         for ln in x_ts.decode("utf-8").splitlines()[1:] if ln])
    files["evidence/retention_inputs.csv"] = csv_bytes(
        ["batch_id", "expiry_date", "qp_certification_date", "last_trial_end_date", "note"], rows["retention"])
    retain_until = max(max(plus_years(r[1], 1), plus_years(r[2], 5)) for r in rows["retention"])
    files["README.md"] = (front_matter("Fictional tablet plant (LUSMID example)", "cc0-1.0",
                                       ["tabular", "synthetic", "gmp-format-example"], review,
                                       level="3" if l3 else "2")
                          + FICT_CARD.format(note=card_note(review))).encode()

    refs = fictional_refs(l3.refs if l3 else None)
    docs = {"evidence/refs.json": {"$schema": S + "refs.schema.json", "refs": refs}}

    etl = [{"id": "S-ETL001", "kind": "system", "role": "extraction_service"},
           {"id": ENGINEER, "kind": "individual", "role": "data_engineer"}]

    def src(key, entity, n):
        return {"entity": entity, "source_system_id": SYSTEMS[key], "validated_state_ref": f"ref-val-{key}-01",
                "extraction_method": "validated_interface", "original_medium": "electronic",
                "record_status": "derived_extract", "row_count": n}

    def act(aid, atype, start, end, params, used, generated, run):
        return {"id": aid, "activity_type": atype, "run_id": run, "started_at": start, "ended_at": end,
                "code": dict(CODE), "parameters": params, "agents": copy.deepcopy(etl), "used": used,
                "generated": generated, "sop_refs": ["ref-sop-extract-01"]}

    def gen(path, n):
        return {"entity": path, "sha256": H[path], "row_count": n}

    package_count = sum(counts.values())
    pseudo_fields = {"qc_results": ("analyst", "reviewed_by"),
                     "batch_records": ("operator", "reviewed_by", "approved_by"),
                     "batch_phase_parameters": ("operator", "reviewed_by", "approved_by"),
                     "deviations": ("raised_by", "reviewed_by")}
    docs["provenance.json"] = {
        "$schema": S + "provenance.schema.json",
        "activities": [
            act("act-extract-01", "extraction", "2026-12-08T08:00:00+00:00", "2026-12-08T08:21:37+00:00",
                {"window_start": "2026-01-01", "window_end": "2026-04-30", "batches": "FX-B0001..FX-B0060"},
                [src("lims", "src-lims-results", len(qc)), src("mes", "src-mes-batch", len(batches)),
                 src("mes", "src-mes-phase-parameters", len(phases)),
                 src("hist", "src-hist-dryer", len(rows["series_extract"])),
                 src("qms", "src-qms-deviations", len(devs)), src("qms", "src-qms-codelists", 8)],
                [{"entity": "extract/qc_results.csv", "sha256": sha(x_qc), "row_count": len(qc)},
                 {"entity": "extract/batch_records.csv", "sha256": sha(x_batch), "row_count": len(batches)},
                 {"entity": "extract/batch_phase_parameters.csv", "sha256": sha(x_phase), "row_count": len(phases)},
                 {"entity": "extract/process_timeseries.csv", "sha256": sha(x_ts),
                  "row_count": len(rows["series_extract"])},
                 {"entity": "extract/deviations.csv", "sha256": sha(x_dev), "row_count": len(devs)},
                 gen("codelists/products.csv", 2), gen("codelists/qc_tests.csv", 3),
                 gen("codelists/review_status.csv", 3)], "run-2026-12-08-01"),
            act("act-curate-01", "curation", "2026-12-08T09:20:00+00:00", "2026-12-08T09:20:02+00:00",
                {"rule_set": "DUP-01", "key": ["tag_id", "ts"]},
                [{"entity": "extract/process_timeseries.csv", "sha256": sha(x_ts)}],
                [gen("data/process_timeseries.csv", len(series))], "run-2026-12-08-02"),
            act("act-derive-01", "derivation", "2026-12-08T09:30:00+00:00", "2026-12-08T09:30:01+00:00",
                {"field": "within_limits",
                 "rule": "limit_min_pct <= result_pct <= limit_max_pct, empty limit = open"},
                [{"entity": "extract/qc_results.csv", "sha256": sha(x_qc)}],
                [{"entity": "extract/qc_results_derived.csv", "sha256": sha(x_qc_d), "row_count": len(qc)}],
                "run-2026-12-08-03"),
            act("act-pseudonymise-01", "pseudonymisation", "2026-12-08T09:40:00+00:00", "2026-12-08T09:40:06+00:00",
                {"identity_map_version": "12", "actor_fields": sorted(ACTOR_COLS),
                 "free_text_fields": ["deviations.summary"]},
                [{"entity": "extract/qc_results_derived.csv", "sha256": sha(x_qc_d)},
                 {"entity": "extract/batch_records.csv", "sha256": sha(x_batch)},
                 {"entity": "extract/batch_phase_parameters.csv", "sha256": sha(x_phase)},
                 {"entity": "extract/deviations.csv", "sha256": sha(x_dev)},
                 {"entity": "identity-map", "identity_map_ref": "ref-idmap-01"}],
                [gen(p, counts[p]) for p in ("data/qc_results.csv", "data/batch_records.csv",
                                             "data/batch_phase_parameters.csv", "data/deviations.csv")],
                "run-2026-12-08-04"),
        ] + (l3.activities(act, H) if l3 else []),
        "transfer": {"method": "validated_interface", "source_count": package_count + 1,
                     "package_count": package_count, "excluded_count": 1,
                     "control_totals": {"before": sha(x_qc + x_batch + x_phase + x_ts + x_dev),
                                        "after": list_hash([(p, H[p]) for p in data_paths]), "kind": "sha256"},
                     "audit_trail_ref": "ref-xfer-at-01"},
        "source_verification": {
            "sample_size": 10, "selection": "two records per source table, critical fields first (criticality "
                                            "decision ref-crit-01)",
            "fields": ["result_pct", "actual_value", "value", "recorded_at", "tested_at", "analyst", "operator",
                       "batch_id"],
            "differences": 0, "verifier": VERIFIER, "verified_at": "2026-12-08T14:00:00+00:00",
            "record_ref": "ref-sdv-01"},
    }

    ck, role = "2026-12-08T16:00:00+00:00", "data_engineer"
    qv = {h: col(QC_HEADER, qc, h) for h in QC_HEADER}
    bv = {h: col(BATCH_HEADER, batches, h) for h in BATCH_HEADER}
    pv = {h: col(PHASE_HEADER, phases, h) for h in PHASE_HEADER}
    dv = {h: col(DEV_HEADER, devs, h) for h in DEV_HEADER}
    finals = {"entered", "reviewed", "approved"}
    docs["quality.json"] = {"$schema": S + "quality.schema.json", "claims": [
        claim("q-qc-01", "qc_results", "result_pct", "completeness", qv["result_pct"], 1.0, ck, role),
        claim("q-qc-02", "qc_results", "result_id", "uniqueness", qv["result_id"], 1.0, ck, role),
        claim("q-qc-03", "qc_results", "result_pct", "type_conformance", qv["result_pct"], 1.0, ck, role,
              parse=float),
        claim("q-qc-04", "qc_results", "test_code", "code_validity", qv["test_code"], 1.0, ck, role,
              allowed={"ASSAY", "DISS30", "WATER"}),
        claim("q-qc-05", "qc_results", "review_status", "code_validity", qv["review_status"], 1.0, ck, role,
              allowed=finals),
        claim("q-qc-06", "qc_results", "investigation_ref", "completeness", qv["investigation_ref"],
              "sparse by design: only the out-of-specification result carries an investigation", ck, role),
        claim("q-bat-01", "batch_records", "batch_id", "uniqueness", bv["batch_id"], 1.0, ck, role),
        claim("q-bat-02", "batch_records", "yield_pct", "completeness", bv["yield_pct"], 1.0, ck, role),
        claim("q-bat-03", "batch_records", "product_code", "code_validity", bv["product_code"], 1.0, ck, role,
              allowed={"PRD-A", "PRD-B"}),
        claim("q-pp-01", "batch_phase_parameters", "actual_value", "completeness", pv["actual_value"], 1.0, ck,
              role),
        claim("q-pp-02", "batch_phase_parameters", "actual_value", "type_conformance", pv["actual_value"], 1.0, ck,
              role, parse=float),
        claim("q-dev-01", "deviations", "closed_at", "completeness", dv["closed_at"],
              "open deviations have no close time", ck, role),
        {"id": "q-dev-redact-01", "dimension": "reliability", "sub_dimension": "accuracy",
         "scope": {"table": "deviations", "field": "summary"}, "measure": "false_redaction_rate",
         "method_ref": "second-person review of every deviation text against the source record (fictional)",
         "result": 0.0, "target": "no equipment or material name lost (false-redaction rate 0 on the verified "
                                  "sample)",
         "evidence": "ref-sdv-01", "checked_at": "2026-12-08T15:30:00+00:00", "checked_by_role": "qa_reviewer"},
    ]}
    if l3:
        docs["quality.json"]["coverage"] = l3.coverage()
        docs.update(l3.docs(S))
    docs["evidence/audit_trail_refs.json"] = {"$schema": S + "audit_trail_refs.schema.json", "systems": [
        {"source_system_id": sysid, "review_procedure_ref": f"ref-sop-atr-{key}",
         "routine_review": {"refs": [f"ref-atr-routine-{key}"], "scope": "per batch",
                            "statement": "records reviewed under the routine audit-trail review before final status "
                                         "(fictional)"},
         "extraction_review": {"ref": "ref-atr-xfer-01", "reviewer": VERIFIER,
                               "reviewed_at": "2026-12-08T15:00:00+00:00",
                               "window_start": "2026-12-08T08:00:00+00:00",
                               "window_end": "2026-12-08T09:41:00+00:00"},
         "electronic_copy": {"obtainable": True, "ref": f"ref-at-copy-{key}"}}
        for key, sysid in SYSTEMS.items()]}
    docs["evidence/retention.json"] = {"$schema": S + "retention.schema.json", "entries": [
        {"retention_class": "batch_record_commercial", "product_type": "commercial",
         "basis": "Chapter 4 consultation draft s.4.77 (draft value): longer of expiry + 1 year and QP "
                  "certification + 5 years",
         "retain_until": retain_until, "read_only": True, "location_class": "eqms_read_only_archive",
         "last_restore_test": "2026-11-02"}]}
    docs["evidence/preprocessing.json"] = {
        "$schema": S + "preprocessing.schema.json", "specified_at": "2026-12-01T10:00:00+00:00",
        "rationale": "Actor IDs and user IDs in free text are pseudonymised before packaging (R13-05, R13-06).",
        "steps": [
            {"id": "step-pseudonymise-01", "kind": "pseudonymisation", "parameters": {"identity_map_version": "12"},
             "code_hash": CODE["repo_commit"], "activity": "act-pseudonymise-01",
             "fields": [f"{t}.{c}" for t, cs in pseudo_fields.items() for c in cs]},
            {"id": "step-redact-01", "kind": "redaction",
             "parameters": {"pattern_set": "source-user-ids-v2", "replacement": "[PSEUDONYM <id>]"},
             "code_hash": CODE["repo_commit"], "activity": "act-pseudonymise-01",
             "fields": ["deviations.summary"]}] + ([l3.preprocessing_step()] if l3 else [])}

    for rel, b in files.items():
        write(os.path.join(out, *rel.split("/")), b)
    for rel, obj in docs.items():
        write(os.path.join(out, *rel.split("/")), json_bytes(obj))

    # ---- descriptor
    actor_d = "Pseudonymous ID of the person (fictional)"
    pseudo = {"lusmid:origin": "derived", "lusmid:derivedBy": "act-pseudonymise-01"}

    def actor(name, desc=actor_d):
        return f(name, "string", desc, **{k: v for k, v in pseudo.items() if k != "lusmid:origin"},
                 origin="derived")
    syn = f("is_synthetic", "boolean", "Always true: every record is fictional (R6-34)")
    rs = f("review_status", "string", "Review state (site code list)",
           **{"lusmid:vocabulary": "codelists/review_status.csv"})
    fk_rs = {"fields": ["review_status"], "reference": {"resource": "review_status", "fields": ["code"]}}
    fk_prod = {"fields": ["product_code"], "reference": {"resource": "products", "fields": ["code"]}}
    fk_batch = {"fields": ["batch_id"], "reference": {"resource": "batch_records", "fields": ["batch_id"]}}

    def gmp(sor, state="all_final", manual=True):
        return {"lusmid:recordStatus": "derived_extract", "lusmid:originalMedium": "electronic",
                "lusmid:systemOfRecord": {"ref_id": sor}, "lusmid:manualEntry": manual, "lusmid:reviewState": state}

    def esig():
        return [actor("approved_by", "Pseudonymous ID of the person who e-signed the record (fictional)"),
                f("approved_at", "datetime", "When the record was e-signed"),
                f("signature_meaning", "string", "Meaning of the e-signature")]

    review_map = {"review_status": "review_status", "reviewed_by": "reviewed_by", "reviewed_at": "reviewed_at"}
    esig_map = {"approved_by": "approved_by", "approved_at": "approved_at", "signature_meaning": "signature_meaning"}

    batch_fields = [
        f("batch_id", "string", "Batch identifier"),
        f("product_code", "string", "Product code", **{"lusmid:vocabulary": "codelists/products.csv"}),
        f("line_id", "string", "Packing line identifier"),
        f("started_at", "datetime", "Start of compression"),
        f("ended_at", "datetime", "End of compression"),
        f("theoretical_tablets", "integer", "Theoretical batch size", **{"lusmid:unit": "{count}"}),
        f("yield_pct", "number", "Batch yield against the theoretical size", **{"lusmid:unit": "%"}),
        f("tablets_made", "integer", "Tablets made", **{"lusmid:unit": "{count}"}),
        actor("operator"), f("operator_role", "string", "Role of the operator"),
        f("recorded_at", "datetime", "When the batch record was completed"), rs, actor("reviewed_by"),
        f("reviewed_at", "datetime", "When the batch record was reviewed")] + esig() + [syn]
    batch_extra = gmp("ref-val-mes-01")
    batch_extra.update({
        "lusmid:alcoaMap": {"record_id": "batch_id", "actor": "operator", "actor_role": "operator_role",
                            "recorded_at": "recorded_at", "source_system_id": {"constant": SYSTEMS["mes"]},
                            "batch_or_material_id": "batch_id", **review_map, **esig_map},
        "foreignKeys": [fk_prod, fk_rs]})

    phase_fields = [
        f("record_id", "string", "Record identifier"), f("batch_id", "string", "Batch"),
        f("product_code", "string", "Product code", **{"lusmid:vocabulary": "codelists/products.csv"}),
        f("material_id", "string", "Active substance material"), f("line_id", "string", "Line"),
        f("equipment_id", "string", "Equipment"), f("recipe_id", "string", "Master recipe"),
        f("recipe_version", "string", "Master recipe version"),
        f("unit_procedure_id", "string", "Unit procedure"), f("operation_id", "string", "Operation"),
        f("phase_id", "string", "Phase"), f("phase_start", "datetime", "Phase start"),
        f("phase_end", "datetime", "Phase end"), f("parameter_tag", "string", "Parameter tag"),
        f("setpoint", "number", "Setpoint", **{"lusmid:unit": "Cel"}),
        f("actual_value", "number", "Actual value at the end of the phase",
          **{"lusmid:unit": "Cel", "lusmid:criticality": "critical"}),
        f("unit", "string", "Unit (UCUM)"), actor("operator"), f("operator_role", "string", "Role of the operator"),
        f("recorded_at", "datetime", "When the phase record was completed"), rs, actor("reviewed_by"),
        f("reviewed_at", "datetime", "When the record was reviewed")] + esig() + [syn]
    phase_extra = gmp("ref-val-mes-01")
    phase_extra.update({
        "lusmid:profileTable": "batch",
        "lusmid:profileMap": {"product_id": "product_code", "site_id": {"constant": "SITE-FX-01"},
                              "area_id": {"constant": "AREA-OSD-1"}, "line_or_unit_id": "line_id",
                              "procedure_id": "recipe_id", "procedure_version": "recipe_version"},
        "lusmid:alcoaMap": {"record_id": "record_id", "actor": "operator", "actor_role": "operator_role",
                            "recorded_at": "recorded_at", "source_system_id": {"constant": SYSTEMS["mes"]},
                            "instrument_or_equipment_id": "equipment_id", "batch_or_material_id": "batch_id",
                            **review_map, **esig_map},
        "foreignKeys": [fk_batch, fk_prod, fk_rs]})

    ts_fields = [
        f("point_id", "string", "Historian point identifier"),
        f("sequence", "integer", "Historian sequence number", **{"lusmid:unit": "{count}"}),
        f("tag_id", "string", "Tag"), f("ts", "datetime", "Time of the value"),
        f("value", "number", "Recorded value", **{"lusmid:unit": "Cel"}), f("unit", "string", "Unit (UCUM)"),
        f("hist_quality", "string", "Historian quality flag", categories=["good", "uncertain", "bad"]),
        f("batch_id", "string", "Batch"), f("equipment_id", "string", "Equipment"), syn]
    ts_extra = {"lusmid:recordStatus": "derived_extract", "lusmid:originalMedium": "electronic",
                "lusmid:systemOfRecord": {"ref_id": "ref-val-hist-01"}, "lusmid:manualEntry": False,
                "lusmid:profileTable": "time_series", "lusmid:retrievalMode": "recorded",
                "lusmid:timeSeries": {"sampling_interval": "PT1M", "compression": "none", "deadband": "0.1 Cel",
                                      "interpolation": "none", "time_zone": "UTC", "historian_id": SYSTEMS["hist"]},
                "lusmid:sequenceFields": ["sequence"],
                "lusmid:profileMap": {"timestamp": "ts", "quality_flag": "hist_quality"},
                "lusmid:alcoaMap": {"record_id": "point_id",
                                    "actor": {"constant": "S-HIST01", "actor_kind": "system",
                                              "evidence": {"ref_id": "ref-val-hist-auto-01"}},
                                    "actor_role": {"constant": "historian_service_account"},
                                    "recorded_at": "ts", "source_system_id": {"constant": SYSTEMS["hist"]},
                                    "instrument_or_equipment_id": "equipment_id", "batch_or_material_id": "batch_id"},
                "foreignKeys": [fk_batch]}

    qc_fields = [
        f("result_id", "string", "Result identifier"), f("sample_id", "string", "Sample identifier"),
        f("batch_id", "string", "Batch tested"),
        f("test_code", "string", "Test code", **{"lusmid:vocabulary": "codelists/qc_tests.csv"}),
        f("test_method_id", "string", "Test method"), f("test_method_version", "string", "Test method version"),
        f("spec_id", "string", "Specification identifier"),
        f("specification_version", "string", "Specification version"),
        f("limit_min_pct", "number", "Lower limit; empty when the limit is one-sided", **{"lusmid:unit": "%"}),
        f("limit_max_pct", "number", "Upper limit; empty when the limit is one-sided", **{"lusmid:unit": "%"}),
        f("result_pct", "number", "Reported result", **{"lusmid:unit": "%", "lusmid:criticality": "critical"}),
        f("unit", "string", "Unit of the result (UCUM)"),
        derived("within_limits", "boolean", "Result within its limits", "act-derive-01"),
        actor("analyst"), f("analyst_role", "string", "Role of the analyst"),
        f("instrument_id", "string", "Instrument used"),
        f("processing_method_version", "string", "Processing method version (R6-22)"),
        f("raw_data_ref", "string", "Raw-data location in the chromatography data system or the LIMS"),
        f("oos_flag", "boolean", "Out of specification"), f("oot_flag", "boolean", "Out of trend"),
        f("result_status", "string", "Result status (R6-20)",
          categories=["reportable", "invalidated", "under_investigation"]),
        f("investigation_ref", "string", "Pointer (ref_id) to the investigation; empty when there is none"),
        f("tested_at", "datetime", "When the result was entered"), rs, actor("reviewed_by"),
        f("reviewed_at", "datetime", "When the result was reviewed"), syn]
    qc_extra = gmp("ref-val-lims-01")
    qc_extra.update({
        "lusmid:profileTable": "qc_results",
        "lusmid:profileMap": {"specification_id": "spec_id", "limit_low": "limit_min_pct",
                              "limit_high": "limit_max_pct", "result": "result_pct"},
        "lusmid:alcoaMap": {"record_id": "result_id", "actor": "analyst", "actor_role": "analyst_role",
                            "recorded_at": "tested_at", "source_system_id": {"constant": SYSTEMS["lims"]},
                            "instrument_or_equipment_id": "instrument_id", "batch_or_material_id": "batch_id",
                            **review_map},
        "foreignKeys": [fk_batch, {"fields": ["test_code"], "reference": {"resource": "qc_tests", "fields": ["code"]}},
                        fk_rs]})

    dev_fields = [
        f("deviation_id", "string", "Deviation identifier"), f("batch_id", "string", "Batch concerned"),
        f("opened_at", "datetime", "When the deviation was opened"),
        f("category", "string", "Deviation category",
          categories=["equipment", "process", "documentation", "environment"]),
        f("summary", "string", "Short free-text description, pseudonymised (R13-06)", **pseudo),
        f("redaction_status", "string", "Per-record redaction status (R13-06)",
          categories=["pseudonymised", "redacted", "not_needed"]),
        actor("raised_by"), f("raised_by_role", "string", "Role of the person who raised it"),
        f("closed_at", "datetime", "When the deviation was closed; empty while open"), rs, actor("reviewed_by"),
        f("reviewed_at", "datetime", "When the deviation was reviewed; empty while not reviewed"), syn]
    dev_extra = gmp("ref-val-qms-01", state="includes_not_final")
    dev_extra.update({
        "lusmid:alcoaMap": {"record_id": "deviation_id", "actor": "raised_by", "actor_role": "raised_by_role",
                            "recorded_at": "opened_at", "source_system_id": {"constant": SYSTEMS["qms"]},
                            "batch_or_material_id": "batch_id", **review_map},
        "foreignKeys": [fk_batch, fk_rs]})

    def codelist(name, path, desc, extra_fields=()):
        return table(name, path, [f("code", "string", "Code"), f("label", "string", "Label")] + list(extra_fields)
                     + [f("version", "string", "Code list version")], ["code"], desc, role="codelist")

    res = [
        table("batch_records", "data/batch_records.csv", batch_fields, ["batch_id"],
              "Fictional batch records, one row per batch", batch_extra),
        table("batch_phase_parameters", "data/batch_phase_parameters.csv", phase_fields, ["record_id"],
              "Fictional phase parameters, one row per phase parameter of a batch (batch-process profile)",
              phase_extra),
        table("process_timeseries", "data/process_timeseries.csv", ts_fields, ["point_id"],
              "Fictional historian values of one drying phase, long form", ts_extra),
        table("qc_results", "data/qc_results.csv", qc_fields, ["result_id"],
              "Fictional release test results, one row per result (qc-results profile)", qc_extra),
        table("deviations", "data/deviations.csv", dev_fields, ["deviation_id"],
              "Fictional deviations, one row per deviation", dev_extra),
    ]
    l3_evidence = []
    if l3:
        model_table, l3_evidence = l3.resources(f, derived, table, evidence, SYSTEMS)
        res.append(model_table)
    res += [
        codelist("products", "codelists/products.csv", "Code list of fictional products"),
        codelist("qc_tests", "codelists/qc_tests.csv", "Code list of release tests"),
        codelist("review_status", "codelists/review_status.csv", "Code list of review states (fictional site)",
                 [f("final", "boolean", "Final review status")]),
    ]
    for r in res:
        r["lusmid:synthetic"] = True
    res += [evidence("refs", "evidence/refs.json", "QMS pointers used in this package (fictional)"),
            evidence("provenance", "provenance.json", "Provenance of every resource (clause 9)"),
            evidence("quality", "quality.json", "Quality claims (clause 10)"),
            evidence("exclusions", "exclusions.csv", "Excluded records (R9-05)", "text/csv"),
            evidence("retained_records", "evidence/retained_records.csv", "Hash list of the retained raw set (R9-05)",
                     "text/csv"),
            evidence("audit_trail_refs", "evidence/audit_trail_refs.json", "Audit-trail linkage (R6-11)"),
            evidence("retention", "evidence/retention.json", "Retention (R6-15)"),
            evidence("retention_inputs", "evidence/retention_inputs.csv", "Per-batch retention inputs (R6-15)",
                     "text/csv"),
            evidence("preprocessing", "evidence/preprocessing.json", "Pre-processing steps (R13-06)"),
            *l3_evidence,
            view("odcs", "odcs.yaml", "application/yaml", "ODCS v3.2.0 data contract generated by lusmid build "
                                                         "(5.8.2)"),
            {"name": "readme", "path": "README.md", "lusmid:role": "card", "mediatype": "text/markdown"}]
    desc = {
        "$schema": PROFILE,
        "name": "lusmid-example-fictional-tablet-plant",
        "title": "Fictional tablet plant: batch, process, QC and deviation records (LUSMID example)",
        "description": "FICTIONAL gmp_record example package for the LUSMID self-check tool (gmp-record, qc-results "
                       "and batch-process profiles). Every record is synthetic; it can never be GMP evidence.",
        "homepage": "https://priyalifescience.com/lusmid/examples/fictional-tablet-plant",
        "contributors": [{"title": "Priya Life Science (LUSMID maintainers)", "roles": ["creator"]}],
        "licenses": [{"name": "CC0-1.0", "path": "https://creativecommons.org/publicdomain/zero/1.0/"}],
        "lusmid": {
            "spec": SPEC, "level_claimed": "3" if l3 else "2",
            "profiles": ["lusmid:gmp-record/0.1", "lusmid:qc-results/0.1", "lusmid:batch-process/0.1"],
            "record_class": "gmp_record", "access": "restricted", "personal_data": "pseudonymised",
            "licences": [{"name": "CC0-1.0"}],
            "dataset_version": "0.3.0+data.2026-12-08" if l3 else "0.2.0+data.2026-12-08", "frozen": True,
            "regulatory_baseline": BASELINE, "created_at": CREATED_AT, "residency": ["IE"],
            "external_llm_allowed": False, "actor_id_pattern": "^(U|S)-[A-Z0-9]{6}$",
            "identity_map_ref": {"ref_id": "ref-idmap-01"}, "synthetic_example": True,
            "governance": {
                "gmp_scope_decision": {"decision": "in_gmp",
                                       "approval": {"ref_id": "ref-scope-01", "sha256": doc_sha("scope")}},
                "data_criticality": {"class": "high", "rationale": "Release test results and batch records feed "
                                                                   "batch review (fictional)",
                                     "pointer": {"ref_id": "ref-crit-01", "sha256": doc_sha("criticality")}},
                "data_risk": {"class": "medium", "rationale": "Validated interfaces and a second-person source "
                                                             "verification (fictional)",
                              "pointer": {"ref_id": "ref-risk-01", "sha256": doc_sha("risk")}},
                "data_owner": {"role": "qc_data_owner", "id": QC_REVIEWER},
                "process_sme": {"role": "process_sme", "id": PROD_REVIEWER},
                "qa_approver": {"role": "qa_approver", "id": QA},
                "regulated_user": {"name": "Fictional Tablet Company (example entity, not a real company)"},
            },
        },
        "resources": res,
    }
    if l3:
        desc["lusmid"]["dataset_role"] = "full"
        for r in res:
            if r.get("name") == "exclusions":  # R6-13 b, R9-05a: the duplicate rule DUP-01 is an approved rule
                r["lusmid:master"] = {"ref_id": "ref-excl-rules-01", "rule_based": True}
    write_descriptor(out, desc)
    build(out, strict=True)
    qms_path = out.rstrip("/\\") + "_qms_index.csv"
    qrows = qms_rows(refs)
    if l3:  # R6-13 a: the approved QMS records cite the sha256 of the decision files
        bound = l3.bound(out)
        for r in qrows:
            if r["ref_id"] in bound:
                r["bound_sha256"] = bound[r["ref_id"]]
    write_qms(qms_path, qrows)
    meta = {"$schema": S + "qms_index_meta.schema.json", "source_system": SYSTEMS["qms"],
            "exported_at": "2026-12-09T08:30:00+00:00", "exported_by": QA, "export_interface_ref": EXPORT_IF}
    write(os.path.splitext(qms_path)[0] + ".meta.json", json_bytes(meta))
    return out


def make_fictional_level1(out, review=None):
    """The Stage 1 fictional package claiming Level 1 (frozen in scripts/fictional_level1.py), byte for byte as
    committed before P25. For the Level 1 conformance fixtures (scripts/make_fixtures.py), which break one Level 1
    rule per copy and must not trip Level 2 checks. Writes <out> and <out>_qms_index.csv."""
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import fictional_level1
    return fictional_level1.make_fictional(out, review)


def release_fictional(root, qms_path):
    """The QA release step (R6-14 b, R5-38) on a COPY of the fictional package: write the pre-release report into
    the package root, then release_ref.json bound to the package hash and that report, and add the fictional
    release record to the QMS index. Not run by main(): the committed example stays pre-release (its report would
    change with every validator build). Used by tests/test_p25_examples.py."""
    from lusmid.cli import validate
    from lusmid.tables import clear_cache
    validate(root, out=root, quiet=True, qms_index=qms_path)
    clear_cache()
    with open(os.path.join(root, "conformance_report.json"), encoding="utf-8") as fh:
        report_sha = json.load(fh)["report_content_sha256"]  # owner decision 3 (M3)
    with open(os.path.join(root, "datapackage.json"), encoding="utf-8") as fh:
        ph = json.load(fh)["lusmid"]["package_hash"]
    ptr = {"ref_id": "ref-release-01", "kind": "package_release", "system": SYSTEMS["qms"],
           "document_id": "REL-PKG-2026-0001", "version": "1", "approved_at": "2026-12-09T10:00:00+00:00",
           "sha256": doc_sha("package release"), "bound_sha256": ph, "retrieved_at": "2026-12-09T10:05:00+00:00",
           "attested_by": QA}
    write(os.path.join(root, "release_ref.json"),
          json_bytes({"$schema": S + "release_ref.schema.json", "pointer": ptr, "report_content_sha256": report_sha}))
    with open(qms_path, "ab") as fh:
        row = {k: ptr.get(k, "") for k in QMS_HEADER}
        row.update(status="effective", effective_from="2026-12-09", bound_sha256=f"{ph};{report_sha}")
        fh.write(csv_bytes(QMS_HEADER, [[row[k] for k in QMS_HEADER]]).split(b"\r\n", 1)[1])
    return ptr


# ==== Airmid example (public_reference, Level 2) ==============================================================

AIRMID_CATALOG_DEFAULT = "../airmid/dist/v1/catalog.json"
# Facts from the Airmid v1 release (dist/v1/catalog.json, dist/v1/cso_pharma_exports/datapackage.json)
AIRMID = {
    "retrieved": "2026-10-13T05:47:44+00:00",          # catalog datasets[cso_pharma_exports].retrieved
    "catalog_release": "2026-10-13T05:55:09+00:00",    # catalog.release
    "generator": "airmed 0.2.0",                       # catalog.generator
    "endpoint": "https://ws.cso.ie/public/api.jsonrpc",  # catalog source_endpoint
    "records": 6811,                                    # catalog records; datapackage airmed.records
    "blanked_by_privacy_guard": 0,                      # datapackage airmed.values_blanked_by_privacy_guard
    "file_url": "https://priyalifescience.com/opendata/airmid/v1/cso_pharma_exports/cso_pharma_exports.csv",
}
# Query of the collector (airmed/collectors/cso_pharma_exports.py; the file is unchanged since the airmed 0.2.0 commit)
AIRMID_QUERY = {"method": "PxStat.Data.Cube_API.ReadDataset", "matrix": "TSM10",
                "STATISTIC": "TSM10C02", "C02487V03011": "006004", "format": "JSON-stat 2.0", "language": "en",
                "unit_checked": "Euro Thousand"}
AIRMID_NOT_RECORDED = [
    "run ID of the collector run",
    "separate start and end times of the retrieval (only one 'retrieved' time is recorded)",
    "the git commit of the collector (only the generator version airmed 0.2.0 is recorded)",
    "who ran the collector (no person ID)",
    "a hash or copy of the raw CSO API response",
    "an audit trail of the run (the release catalogue is the only record of it)",
]

AIRMID_CARD = """# Irish exports of medicinal and pharmaceutical products by country (CSO TSM10, Airmid Éireann)

{note}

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
"""


def make_airmid(out, source_csv, review=None, catalog=AIRMID_CATALOG_DEFAULT):
    with open(source_csv, "rb") as fh:
        data = fh.read()
    if sha(data) != AIRMID_CSV_SHA:
        raise SystemExit(f"{source_csv}: sha256 is not the Airmid v1 release file; refusing to build the example")
    if catalog and os.path.isfile(catalog):  # optional cross-check; the build works without the airmed folder
        with open(catalog, "rb") as fh:
            if sha(fh.read()) != AIRMID_CATALOG_SHA:
                raise SystemExit(f"{catalog}: sha256 is not the Airmid v1 catalogue; refusing to build the example")
    if os.path.exists(out):
        shutil.rmtree(out)
    rows = list(csv.reader(io.StringIO(data.decode("utf-8"), newline="")))
    header, body = rows[0], rows[1:]
    if len(body) != AIRMID["records"]:
        raise SystemExit(f"{source_csv}: {len(body)} rows, the Airmid v1 catalogue records {AIRMID['records']}")
    months = sorted(set(col(header, body, "month")))
    last = dt.date.fromisoformat(months[-1] + "-01")
    last = (last.replace(day=28) + dt.timedelta(days=4)).replace(day=1) - dt.timedelta(days=1)
    path = "data/cso_pharma_exports.csv"
    write(os.path.join(out, "data", "cso_pharma_exports.csv"), data)
    write(os.path.join(out, "README.md"),
          front_matter("Irish pharma exports by country (CSO TSM10, Airmid Éireann)", "cc-by-4.0",
                       ["tabular", "ireland", "pharmaceutical-exports"], review) + AIRMID_CARD.format(note=card_note(review)))
    release_entity = "airmid-v1:cso_pharma_exports/cso_pharma_exports.csv"
    nr = "not recorded in the Airmid v1 release"
    docs = {}
    docs["evidence/refs.json"] = {"$schema": S + "refs.schema.json", "refs": [
        {"ref_id": "ref-airmid-catalog-v1", "kind": "run_record", "system": "airmid:release-v1",
         "document_id": "catalog.json", "version": "v1", "sha256": AIRMID_CATALOG_SHA,
         "retrieved_at": CREATED_AT, "attested_by": "LUSMID example maintainers (Priya Life Science); person ID "
                                                     + nr}]}
    docs["provenance.json"] = {
        "$schema": S + "provenance.schema.json",
        "activities": [
            {"id": "act-retrieve-01", "activity_type": "retrieval",
             "run_id": f"airmid-v1 catalogue release {AIRMID['catalog_release']} (run ID {nr})",
             "started_at": AIRMID["retrieved"], "ended_at": AIRMID["retrieved"],
             "code": {"script_id": "airmed/collectors/cso_pharma_exports.py", "script_version": AIRMID["generator"]},
             "parameters": {"endpoint": AIRMID["endpoint"], **AIRMID_QUERY,
                            "times": f"start and end {nr}; both are the recorded retrieval time",
                            "values_blanked_by_privacy_guard": AIRMID["blanked_by_privacy_guard"],
                            "release_file": AIRMID["file_url"]},
             "agents": [{"id": "airmid-collector", "kind": "system", "role": f"collector ({AIRMID['generator']})"}],
             "used": [{"entity": "cso-pxstat-TSM10", "source_system_id": "cso-pxstat:TSM10",
                       "extraction_method": "report_export", "original_medium": "electronic",
                       "record_status": "derived_extract", "row_count": AIRMID["records"]}],
             "generated": [{"entity": release_entity, "sha256": AIRMID_CSV_SHA, "row_count": AIRMID["records"]}]},
            {"id": "act-copy-01", "activity_type": "transfer", "run_id": "lusmid-make-examples",
             "started_at": CREATED_AT, "ended_at": CREATED_AT,
             "code": {"script_id": "lusmid/scripts/make_examples.py", "script_version": __version__},
             "parameters": {"copy": "byte for byte", "check": "sha256 equals the Airmid v1 catalogue value"},
             "agents": [{"id": "lusmid-make-examples", "kind": "system", "role": "packager"}],
             "used": [{"entity": release_entity, "sha256": AIRMID_CSV_SHA}],
             "generated": [{"entity": path, "sha256": sha(data), "row_count": len(body)}]}],
        "transfer": {"method": "CSO PxStat API retrieval by the Airmid collector, then a byte-for-byte copy",
                     "source_count": AIRMID["records"], "package_count": len(body), "excluded_count": 0,
                     "control_totals": {"kind": "row_count", "before": AIRMID["records"], "after": len(body)},
                     "audit_trail_ref": "ref-airmid-catalog-v1"},
    }
    ck, role = CREATED_AT, "lusmid_example_maintainer"
    v = {h: col(header, body, h) for h in header}
    t = "cso_pharma_exports"
    docs["quality.json"] = {"$schema": S + "quality.schema.json", "claims": [
        claim("q-air-01", t, "exports_eur_thousand", "completeness", v["exports_eur_thousand"],
              "every value CSO published; the empty cells are months CSO did not publish for ZZEU99", ck, role),
        claim("q-air-02", t, "exports_eur_thousand", "type_conformance", v["exports_eur_thousand"], 1.0, ck, role,
              parse=float),
        claim("q-air-03", t, "month", "completeness", v["month"], 1.0, ck, role),
        claim("q-air-04", t, "month", "type_conformance", v["month"], 1.0, ck, role, parse=parse_yearmonth),
        claim("q-air-05", t, "country_code", "completeness", v["country_code"], 1.0, ck, role),
        claim("q-air-06", t, "country", "completeness", v["country"], 1.0, ck, role)]}
    for rel, obj in docs.items():
        write(os.path.join(out, *rel.split("/")), json_bytes(obj))
    desc = {
        "$schema": PROFILE,
        "name": "lusmid-example-airmid-cso-pharma-exports",
        "title": "Irish exports of medicinal and pharmaceutical products by country (CSO TSM10, Airmid Éireann)",
        "description": "Monthly Irish exports of SITC 54 medicinal and pharmaceutical products by destination, "
                       "euro thousand. Source: Central Statistics Office, Ireland (table TSM10), CC BY 4.0. "
                       "Collected by Airmid Éireann.",
        "homepage": "https://priyalifescience.com/airmed",
        "keywords": ["Ireland", "pharmaceutical exports", "SITC 54", "CSO", "Airmid Éireann", "open data"],
        "contributors": [{"title": "Priya Life Science (Airmid Éireann); Sreepriya, Founder & Editor",
                          "roles": ["creator", "publisher"]},
                         {"title": "Central Statistics Office, Ireland", "roles": ["source"]}],
        "sources": [{"title": "Central Statistics Office, Ireland, table TSM10", "path": AIRMID["endpoint"]}],
        "licenses": [{"name": "CC-BY-4.0", "path": "https://creativecommons.org/licenses/by/4.0/"}],
        "lusmid:dcat": {
            "theme": [{"code": "ECON", "label": "Economy and finance"}],
            # approximate envelope and centre of the state (mainland extremes), WKT lon lat; not an Airmid fact.
            # publisher_type and availability are left out: neither is recorded for Airmid (owner decision,
            # build/spec_issues_P25.md), so P1-CAT-01 warns twice.
            "spatial": [{"iri": "http://publications.europa.eu/resource/authority/country/IRL",
                         "bbox": "POLYGON((-10.48 51.42, -5.99 51.42, -5.99 55.39, -10.48 55.39, -10.48 51.42))",
                         "centroid": "POINT(-7.94 53.42)"}],
            "temporal": {"start": months[0] + "-01", "end": last.isoformat()},
            "contact_point": {"name": "Priya Life Science (Airmid Éireann)", "email": CONTACT_EMAIL,
                              "url": "https://priyalifescience.com/airmed"},
            "licence_types": {"CC-BY-4.0": "Attribution"},
            # owner 9 Dec 2026: the website and its founder publish; founder-run, not a registered company
            "publisher_type": {"code": "PrivateIndividual(s)", "label": "Private individual(s)"},
            "publisher_description": "Independent data and news website on the pharma and life-science industry "
                                     "in Ireland, run by its founder",
            "availability": "STABLE",  # owner 9 Dec 2026: versioned releases with DOIs, old releases stay online
        },
        "lusmid": {
            "spec": SPEC, "level_claimed": "2", "profiles": ["lusmid:public-reference/0.1"],
            "record_class": "public_reference", "access": "public", "personal_data": "none",
            "licences": [{"name": "CC-BY-4.0"}], "dataset_version": "0.2.0+data.2026-10-13", "frozen": True,
            "regulatory_baseline": BASELINE, "created_at": CREATED_AT,
        },
        "resources": [
            table("cso_pharma_exports", path, [
                f("month", "yearmonth", "Month (YYYY-MM)"),
                f("country_code", "string", "CSO country or territory code",
                  **{"lusmid:vocabulary": "CSO TSM10 destination codes"}),
                f("country", "string", "Destination country or territory, as named by CSO"),
                f("exports_eur_thousand", "number",
                  "Value of exports of SITC 54 medicinal and pharmaceutical products, euro thousand; empty = not "
                  "published", **{"lusmid:currency": "EUR", "lusmid:missingMeaning": "not published by CSO"}),
            ], ["month", "country_code"], "One row per month and destination"),
            evidence("refs", "evidence/refs.json", "Pointer to the Airmid v1 release catalogue"),
            evidence("provenance", "provenance.json", "Provenance of the data file (clause 9)"),
            evidence("quality", "quality.json", "Quality claims, recomputed by the self-check (clause 10)"),
            view("dcat", "dcat.jsonld", "application/ld+json", "DCAT-AP 3.0.1 view generated by lusmid build "
                                                               "(5.8.3)"),
            {"name": "readme", "path": "README.md", "lusmid:role": "card", "mediatype": "text/markdown"},
        ],
    }
    write_descriptor(out, desc)
    build(out, strict=True)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(ROOT, "examples"))
    ap.add_argument("--airmid-csv", default=AIRMID_DEFAULT)
    ap.add_argument("--author-role")
    ap.add_argument("--reviewer-role")
    ap.add_argument("--review-date")
    ap.add_argument("--unreviewed", action="store_true", help="build the AI-drafted cards with empty review fields")
    a = ap.parse_args(argv)
    review = None if a.unreviewed else dict(OWNER_REVIEW)
    if a.author_role or a.reviewer_role or a.review_date:
        review = {"author_role": a.author_role or "", "reviewer_role": a.reviewer_role or "",
                  "review_date": a.review_date or ""}
    src = a.airmid_csv
    committed = os.path.join(a.out, "airmid_cso_pharma_exports", "data", "cso_pharma_exports.csv")
    if not os.path.exists(src) and os.path.exists(committed):
        src = committed
    if os.path.abspath(src) == os.path.abspath(committed):  # rebuilding in place: keep a copy before the folder goes
        with open(src, "rb") as fh:
            keep = fh.read()
        src = os.path.join(a.out, ".airmid_source.csv")
        write(src, keep)
    make_fictional(os.path.join(a.out, "fictional_tablet_plant"), review)
    make_airmid(os.path.join(a.out, "airmid_cso_pharma_exports"), src, review)
    if src.endswith(".airmid_source.csv"):
        os.remove(src)
    # P47: the module C package set (fictional critical use), built from its own temporary copy of the plant
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import example_l3c
    set_review = dict(review, review_date=example_l3c.SET_REVIEW_DATE) if review == OWNER_REVIEW else review
    example_l3c.make_set(os.path.join(a.out, example_l3c.SET_FOLDER), set_review)
    print(f"examples written to {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
