"""Level 2 conformance fixtures (P26, R15-13): two good Level 2 packages and one broken copy per Level 2 check.

  conformance/level2/fixtures/good_gmp/       gmp_record (gmp-record + qc-results + batch-process), released:
                                              confirms Level 2 pre-release and in a release-verification run
  conformance/level2/fixtures/good_public/    public_reference: confirms Level 2
  conformance/level2/fixtures/<CHECK-ID>/     a copy with exactly one rule broken; only <CHECK-ID> fails (or warns,
                                              for the W checks)
  conformance/level2/qms_index.csv            fictional QMS index export (+ qms_index.meta.json, R13-10a) shared by
                                              every gmp_record fixture
  conformance/level2/qms/<ID>_qms_index.csv   a fixture's own QMS index, only where the broken rule lives in the
                                              index or its meta file
  conformance/level2/previous/<name>/         the previous frozen version that the P1-VER-01 fixture is compared with
  conformance/level2/expected.json            what each fixture must give, with the run options it needs

The packages come from tests/helpers_l2.py (make_gmp, make_public). Everything is FICTIONAL.

Broken gmp_record copies are pre-release packages (a package with a failing check is not released): they carry no
release_ref.json, so P2-REL-01 reports not-run "pre-release" (non-blocking, R6-14) and P2-ANC-01 is advisory. The
P2-REL-01 and P2-ANC-01 fixtures run with --verify-release.

The pre-release report bound by release_ref.json (good_gmp, P2-REL-01) is written with three volatile fields fixed
so that regeneration is byte-identical whatever the validator build or machine: run_at_utc, validator.sha256
(64 zeros) and validator.dependencies ("fixture"); report_sha256 is recomputed. The release binds the report's
content hash (report_content_sha256), which leaves these fields out (owner decision 3, M3). See conformance/README.md.

Run:  python scripts/make_fixtures_l2.py            write the fixtures, then verify them
      python scripts/make_fixtures_l2.py --check    rebuild in a temp folder, verify every fixture and compare the
                                                    rebuild with conformance/level2 byte for byte (exit 1 on a miss)
"""
import csv
import io
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, os.path.join(ROOT, "tests"))

import helpers_l2 as H  # noqa: E402
from lusmid.build import write_descriptor  # noqa: E402

SUITE_VERSION = "0.1.0-draft"
OUT = os.path.join(ROOT, "conformance", "level2")
REPORT_RUN_AT = "2026-12-09T09:45:00Z"
DATA_PATHS = ["data/qc_results.csv", "data/batch_records.csv", "data/process_timeseries.csv", "data/deviations.csv"]
PREVIOUS = "lusmid-l2-test-fictional-exports-1.0.0"


# ---- editing helpers (draft level: before build) ---------------------------------------------------------------

def rows_of(b):
    return list(csv.reader(io.StringIO(b.decode("utf-8"), newline="")))


def edit_data(draft, rel, fn):
    """Edit one packaged CSV (fn(header, rows)) and re-seal its provenance chain: the generated sha256 of that path
    and transfer.control_totals.after, so only the rule under test breaks (helpers_l2 computes the chain before
    `mutate`)."""
    allrows = rows_of(draft.files[rel])
    fn(allrows[0], allrows[1:])
    draft.files[rel] = H.csv_bytes(allrows[0], allrows[1:])
    new = H.sha(draft.files[rel])
    prov = draft.docs["provenance.json"]
    for a in prov["activities"]:
        for g in a.get("generated", []):
            if isinstance(g, dict) and g.get("entity") == rel:
                g["sha256"] = new
    t = prov.get("transfer", {})
    paths = DATA_PATHS if draft.kind == "gmp" else ["data/exports.csv"]
    if t.get("control_totals", {}).get("kind", "sha256") == "sha256":
        t["control_totals"]["after"] = H.list_hash([(p, H.sha(draft.files[p])) for p in paths])


def set_cell(draft, rel, key_value, col, value):
    def fn(header, rows):
        r = next(r for r in rows if r[0] == key_value)
        r[header.index(col)] = value
    edit_data(draft, rel, fn)


def res(desc, name):
    return next(r for r in desc["resources"] if r.get("name") == name)


def schema(draft, name):
    return res(draft.desc, name)["schema"]


def ref(draft, rid):
    return next(p for p in draft.docs["evidence/refs.json"]["refs"] if p["ref_id"] == rid)


def act(draft, aid):
    return next(a for a in draft.docs["provenance.json"]["activities"] if a["id"] == aid)


def claim(draft, cid):
    return next(c for c in draft.docs["quality.json"]["claims"] if c["id"] == cid)


def qms_row(draft, rid):
    return next(r for r in draft.qms if r["ref_id"] == rid)


def outside_gmp(draft):
    g = draft.desc["lusmid"]["governance"]
    g["gmp_scope_decision"]["decision"] = "outside_gmp"
    g["scope_rationale"] = ("Fictional: the data feed a non-GMP training exercise only; QA decision ref-scope-01 "
                            "places the package outside GMP")


# ---- editing helpers (sealed package: after build) -------------------------------------------------------------

def read_desc(root):
    with open(os.path.join(root, "datapackage.json"), encoding="utf-8") as f:
        return json.load(f)


def refresh_view(root, rel):
    """Update a listed view's bytes and sha256 in the descriptor. Views are outside the canonical hash (R5-08), so
    lusmid.package_hash is unchanged."""
    from lusmid.canonical import sha256_file
    d = read_desc(root)
    r = next(x for x in d["resources"] if x["path"] == rel)
    p = os.path.join(root, *rel.split("/"))
    r["bytes"], r["hash"] = os.path.getsize(p), "sha256:" + sha256_file(p)
    write_descriptor(root, d)


def edit_text(root, rel, old, new):
    p = os.path.join(root, *rel.split("/"))
    with open(p, encoding="utf-8", newline="") as f:
        t = f.read()
    assert old in t, (rel, old)
    with open(p, "w", encoding="utf-8", newline="") as f:
        f.write(t.replace(old, new, 1))


def edit_json_file(root, rel, fn):
    p = os.path.join(root, *rel.split("/"))
    with open(p, encoding="utf-8") as f:
        d = json.load(f)
    fn(d)
    with open(p, "wb") as f:
        f.write(H.json_bytes(d))


# ---- one mutation per Level 2 check ----------------------------------------------------------------------------
# Each entry: (check id, base, what is broken, mutate(draft) or None, after(root) or None, run options).
# base: "gmp" (pre-release copy of good_gmp built from the mutated draft), "gmp-released" (a copy of the released
# good_gmp), "public".

def m_prv01(d):
    act(d, "act-curate-01")["ended_at"] = "2026-12-08T09:19:58+00:00"  # started 09:20:00


def m_lin01(d):
    f = next(f for f in schema(d, "qc_results")["fields"] if f["name"] == "within_limits")
    f["lusmid:derivedBy"] = "act-derive-99"


def m_lin02(d):
    del act(d, "act-curate-01")["code"]["change_control_ref"]


def m_xfr01(d):
    d.docs["provenance.json"]["transfer"]["source_count"] += 1


def m_exc01(d):
    rows = rows_of(d.files["exclusions.csv"])
    rows[1][rows[0].index("justification")] = ""
    d.files["exclusions.csv"] = H.csv_bytes(rows[0], rows[1:])


def m_qua01(d):
    del claim(d, "q-dev-redact-01")["checked_by_role"]


def m_qua02(d):
    claim(d, "q-qc-01")["result"] = 0.8571


def m_dic01(root):
    """Sealed without dictionary.csv (as a non-LUSMID build tool would): the views and package_hash are
    regenerated by build.seal, which (unlike build.build) does not add the dictionary."""
    from lusmid import croissant, views_l2
    from lusmid.build import seal
    os.remove(os.path.join(root, "dictionary.csv"))
    desc = read_desc(root)
    desc["resources"] = [r for r in desc["resources"] if r.get("path") != "dictionary.csv"]
    write_descriptor(root, desc)
    gens = dict(croissant.generators(desc, strict=True))
    gens.update(views_l2.generators(desc, strict=True))
    seal(root, gens)


def m_odcs01(root):
    edit_text(root, "odcs.yaml", "vendor: lusmid", "vendor: example-vendor")
    refresh_view(root, "odcs.yaml")


def m_odcs02(root):
    edit_text(root, "odcs.yaml", "servers:\n", "servers:\n- server: fictional-export-share\n  type: sftp\n"
                                              "  location: sftp://svc-export:Secr3tPass@files.example.org/exports\n")
    refresh_view(root, "odcs.yaml")


def m_ref01(d):
    ref(d, "ref-inv-01")["attested_by"] = "QA-TEAM"


def m_ref02(d):
    d.meta["exported_by"] = "QA-TEAM"


def m_ref03(d):
    ref(d, "ref-sop-extract-01")["effective_from"] = "2026-12-09"
    qms_row(d, "ref-sop-extract-01")["effective_from"] = "2026-12-09"


def m_snap01(d):
    d.desc["lusmid"]["lakehouse_anchors"] = [{
        "resource": "process_timeseries", "format": "iceberg", "table_uuid": "9b1f0c4e-2a77-4d1e-8c3b-5f6a7b8c9d0e",
        "snapshot_id": "4127730193", "catalog": "fictional-catalog/plant_historian",
        "retrieved_at": "2026-12-08T09:00:00+00:00", "sampling": {"fraction": 0.1}}]


def m_man01(d):
    for a in d.docs["provenance.json"]["activities"]:
        for u in a.get("used", []):
            if u.get("entity") == "src-lims-results":
                u["extraction_method"] = "manual_transcription"


def m_alc01(d):
    del schema(d, "qc_results")["lusmid:alcoaMap"]["instrument_or_equipment_id"]


def m_alc02(d):
    schema(d, "deviations")["lusmid:alcoaMap"]["actor_role"] = "raised_by"


def m_alc03(d):
    set_cell(d, "data/batch_records.csv", "BR-0004", "recorded_at", "2026-12-10T09:00:00+00:00")


def m_alc04(d):
    schema(d, "qc_results")["lusmid:reviewState"] = "all_final"
    set_cell(d, "data/qc_results.csv", "QCR-0006", "review_status", "entered")


def m_alc05(d):
    del schema(d, "process_timeseries")["lusmid:alcoaMap"]["actor"]["evidence"]


def m_gov01(d):
    del d.desc["lusmid"]["governance"]["data_risk"]["rationale"]


def m_gov02(d):
    outside_gmp(d)
    card = d.files["README.md"].decode("utf-8")
    old = "- any real GMP decision, such as batch release\n"
    assert old in card
    d.files["README.md"] = card.replace(old, "- any statement about a real plant\n").encode("utf-8")


def m_aud01(d):
    del d.docs["evidence/audit_trail_refs.json"]["systems"][1]["electronic_copy"]


def m_ret01(d):
    d.docs["evidence/retention.json"]["entries"][0]["read_only"] = False


def m_hyb01(d):
    schema(d, "deviations")["lusmid:originalMedium"] = "hybrid"


def m_sdv01(d):
    d.docs["provenance.json"]["source_verification"]["verifier"] = H.ENGINEER


def m_txt01(d):
    pre = d.docs["evidence/preprocessing.json"]
    pre["steps"] = [s for s in pre["steps"] if s["kind"] != "redaction"]


def m_rel01(root):
    edit_json_file(root, "release_ref.json", lambda r: r.update(report_content_sha256="0" * 64))


def m_anc01(d):
    outside_gmp(d)


def m_qc01(d):
    set_cell(d, "data/qc_results.csv", "QCR-0099", "investigation_ref", "ref-inv-99")


def m_qc02(d):
    del schema(d, "qc_results")["lusmid:profileMap"]["specification_id"]


def m_bat01(d):
    del schema(d, "process_timeseries")["lusmid:retrievalMode"]


def m_cat01(root):
    def fn(doc):
        del doc["dcat:distribution"][0]["dcat:accessURL"]
    edit_json_file(root, "dcat.jsonld", fn)
    refresh_view(root, "dcat.jsonld")


def m_ver01(d):
    d.desc["lusmid"]["dataset_version"] = "1.1.0+data.2026-12-08"


def m_previous(d):
    """The previous frozen version (1.0.0, a month earlier) had a column the new version removed."""
    d.desc["lusmid"]["dataset_version"] = "1.0.0+data.2026-11-08"
    d.desc["lusmid"]["created_at"] = "2026-11-09T09:00:00+00:00"
    rows = rows_of(d.files["data/exports.csv"])
    rows[0].append("flow")
    for r in rows[1:]:
        r.append("export")
    d.files["data/exports.csv"] = H.csv_bytes(rows[0], rows[1:])
    res(d.desc, "exports")["schema"]["fields"].append(H.fld("flow", "string", "Trade flow (always export)"))


VR = {"verify_release": True}
STRICT = {"strict": True}

MUTATIONS = [
    ("P1-PRV-01", "gmp", "an activity ends before it starts", m_prv01, None, {}),
    ("P1-LIN-01", "gmp", "a derived field names an activity that is not in provenance.json", m_lin01, None, {}),
    ("P1-LIN-02", "gmp", "an activity's code reference is a bare commit (no change_control pointer)", m_lin02, None,
     {}),
    ("P1-XFR-01", "gmp", "source_count is one more than package_count + package-scope exclusions", m_xfr01, None, {}),
    ("P1-EXC-01", "gmp", "an exclusion row has an empty justification", m_exc01, None, {}),
    ("P1-QUA-01", "gmp", "a quality claim has no checker (checked_by_role)", m_qua01, None, {}),
    ("P1-QUA-02", "gmp", "a completeness claim of 0.8571 where the table gives 1.0", m_qua02, None, {}),
    ("P1-VER-01", "public", "a column removed with a MINOR version step (1.0.0 -> 1.1.0)", m_ver01, None,
     {"previous": "previous/" + PREVIOUS}),
    ("P1-DIC-01", "gmp", "dictionary.csv missing", None, m_dic01, {}),
    ("P1-CAT-01", "public", "the dcat.jsonld distribution has no dcat:accessURL (mandatory)", None, m_cat01, {}),
    ("P1-ODCS-01", "gmp", "odcs.yaml customProperties carry vendor 'example-vendor', not 'lusmid'", None, m_odcs01,
     {}),
    ("P1-ODCS-02", "gmp", "odcs.yaml servers hold a user:password@ URI", None, m_odcs02, {}),
    ("P1-REF-01", "gmp", "a pointer attested by 'QA-TEAM' (not an individual pseudonymous ID)", m_ref01, None, {}),
    ("P1-REF-02", "gmp", "the QMS index meta file names exported_by 'QA-TEAM' (not an individual)", m_ref02, None,
     {}),
    ("P1-REF-03", "gmp", "an activity started before the SOP it cites became effective", m_ref03, None, {}),
    ("P1-SNAP-01", "gmp", "pushdown sampling declared without a method (R5-36)", m_snap01, None, {}),
    ("P2-MAN-01", "gmp", "manual transcription feeds a critical field with no second-person verification pointer",
     m_man01, None, STRICT),
    ("P2-ALC-01", "gmp", "the qc_results alcoaMap lacks instrument_or_equipment_id", m_alc01, None, {}),
    ("P2-ALC-02", "gmp", "actor_role maps to the actor column", m_alc02, None, {}),
    ("P2-ALC-03", "gmp", "a recorded_at later than the package creation time", m_alc03, None, {}),
    ("P2-ALC-04", "gmp", "a not-final review status in a table declared all_final", m_alc04, None, {}),
    ("P2-ALC-05", "gmp", "a system actor without a validation_report or sop pointer", m_alc05, None, {}),
    ("P2-GOV-01", "gmp", "the data-risk class has no rationale", m_gov01, None, {}),
    ("P2-GOV-02", "gmp", "outside_gmp, and the card's Not for list names no GMP decision", m_gov02, None, STRICT),
    ("P2-AUD-01", "gmp", "one source system has no electronic-copy confirmation (R6-11 d)", m_aud01, None, {}),
    ("P2-RET-01", "gmp", "retention read_only is false", m_ret01, None, {}),
    ("P2-HYB-01", "gmp", "a hybrid table with no capture-procedure or verification pointer", m_hyb01, None, {}),
    ("P2-SDV-01", "gmp", "the source verifier is the data engineer who ran the extraction", m_sdv01, None, {}),
    ("P2-TXT-01", "gmp", "no redaction step in evidence/preprocessing.json", m_txt01, None, {}),
    ("P2-REL-01", "gmp-released", "release_ref.json cites a report content hash that is not the pre-release report's", None,
     m_rel01, VR),
    ("P2-ANC-01", "gmp", "an unreleased frozen gmp_record package (outside_gmp) in a release-verification run",
     m_anc01, None, VR),
    ("P4-QC-01", "gmp", "an invalidated result whose investigation pointer is not in evidence/refs.json", m_qc01,
     None, {}),
    ("P4-QC-02", "gmp", "specification_id is neither a column nor mapped", m_qc02, None, {}),
    ("P4-BAT-01", "gmp", "a time-series table declares no lusmid:retrievalMode", m_bat01, None, {}),
]

# Co-failures the spec makes unavoidable: {check id: (other check ids, reason)}. Keep this rare.
CO_FAILURES = {"P1-ODCS-02": (["P1-SEC-02"], "the password in the URI is a credential for P1-SEC-02 too")}


# ---- release (deterministic pre-release report) ---------------------------------------------------------------

def fixed_report(rep):
    from lusmid.canonical import canonical_bytes, sha256_bytes
    rep = json.loads(json.dumps(rep))
    rep["run_at_utc"] = REPORT_RUN_AT
    rep["validator"]["sha256"] = "0" * 64
    rep["validator"]["dependencies"] = {k: "fixture" for k in rep["validator"].get("dependencies", {})}
    rep.pop("report_sha256", None)
    rep["report_sha256"] = sha256_bytes(canonical_bytes(rep))
    return rep


def release(root, qms_path, draft):
    """helpers_l2._release with a fixed pre-release report (R6-14 b, R5-38)."""
    from lusmid.cli import validate
    from lusmid.report import write_report
    from lusmid.tables import clear_cache
    rep, _ = validate(root, quiet=True, qms_index=qms_path)
    clear_cache()
    write_report(fixed_report(rep), root)
    with open(os.path.join(root, "conformance_report.json"), encoding="utf-8") as f:
        report_sha = json.load(f)["report_content_sha256"]  # owner decision 3 (M3)
    ph = read_desc(root)["lusmid"]["package_hash"]
    ptr = {"ref_id": "ref-release-01", "kind": "package_release", "system": H.SYSTEMS["qms"],
           "document_id": "REL-PKG-2026-0007", "version": "1", "approved_at": "2026-12-09T10:00:00+00:00",
           "sha256": draft.notes["release_doc_sha"], "bound_sha256": ph, "retrieved_at": "2026-12-09T10:05:00+00:00",
           "attested_by": H.QA}
    with open(os.path.join(root, "release_ref.json"), "wb") as f:
        f.write(H.json_bytes({"$schema": H.S + "release_ref.schema.json", "pointer": ptr, "report_content_sha256": report_sha}))
    rows = list(draft.qms) + [H.qms_row(ptr, bound_sha256=f"{ph};{report_sha}")]
    H.write_qms(qms_path, rows)


# ---- build -----------------------------------------------------------------------------------------------------

def _read(p):
    with open(p, "rb") as f:
        return f.read()


def _place_qms(fx, cid, out, shared):
    """make_gmp writes <folder>_qms_index.csv (+ .meta.json) beside the folder. Keep them only when they differ
    from the shared pre-release index; return the qms_index path relative to `out`, or the shared one."""
    csv_p = os.path.join(fx, cid + "_qms_index.csv")
    meta_p = os.path.splitext(csv_p)[0] + ".meta.json"
    own_csv = _read(csv_p)
    own_meta = _read(meta_p) if os.path.exists(meta_p) else None
    if own_csv == shared[0] and own_meta == shared[1]:
        os.remove(csv_p)
        if own_meta is not None:
            os.remove(meta_p)
        return "qms_index.csv"
    qd = os.path.join(out, "qms")
    os.makedirs(qd, exist_ok=True)
    os.replace(csv_p, os.path.join(qd, cid + "_qms_index.csv"))
    if own_meta is not None:
        os.replace(meta_p, os.path.join(qd, cid + "_qms_index.meta.json"))
    return "qms/" + cid + "_qms_index.csv"


def make(out=OUT):
    if os.path.exists(out):
        shutil.rmtree(out)
    fx = os.path.join(out, "fixtures")
    os.makedirs(fx)
    noop = lambda d: None  # noqa: E731  (a mutate hook forces a fresh build, not the session cache)

    # good gmp_record package, released; its index and meta become the shared ones
    g = H.make_gmp(os.path.join(fx, "good_gmp"), mutate=noop, release=False)
    qms = os.path.join(out, "qms_index.csv")
    os.replace(g.qms_index, qms)
    os.replace(g.meta_path, os.path.join(out, "qms_index.meta.json"))
    shared = (_read(qms), _read(os.path.join(out, "qms_index.meta.json")))
    release(g.root, qms, g.draft)
    H.make_public(os.path.join(fx, "good_public"), mutate=noop)
    H.make_public(os.path.join(out, "previous", PREVIOUS), mutate=m_previous)

    gmp_opts = {"qms_index": "qms_index.csv"}
    expected = {
        "suite_version": SUITE_VERSION,
        "note": "FICTIONAL Level 2 fixtures. Run each fixture with its options (paths relative to this file). "
                "good_gmp and good_public confirm Level 2; each other fixture fails (or, for a W check, warns on) "
                "exactly its check and no other check. Broken gmp_record copies are pre-release: P2-REL-01 is "
                "not-run 'pre-release' (non-blocking) and P2-ANC-01 advisory there.",
        "fixtures": [
            {"fixture": "good_gmp", "check": None, "broken": None, "options": dict(gmp_opts),
             "expect_fail": [], "expect_warn": [], "level_confirmed": 2},
            {"fixture": "good_gmp", "check": None, "broken": None, "options": dict(gmp_opts, verify_release=True),
             "expect_fail": [], "expect_warn": [], "level_confirmed": 2},
            {"fixture": "good_public", "check": None, "broken": None, "options": {},
             "expect_fail": [], "expect_warn": [], "level_confirmed": 2},
        ]}
    for cid, base, what, mutate, after, opts in MUTATIONS:
        dst = os.path.join(fx, cid)
        o = dict(opts)
        if base == "public":
            H.make_public(dst, mutate=mutate or noop)
        elif base == "gmp-released":
            shutil.copytree(g.root, dst)
            o["qms_index"] = "qms_index.csv"
        else:
            H.make_gmp(dst, mutate=mutate or noop, release=False)
            o["qms_index"] = _place_qms(fx, cid, out, shared)
        if after:
            after(dst)
        co, why = CO_FAILURES.get(cid, ([], None))
        w = cid in ("P2-MAN-01", "P2-GOV-02")
        e = {"fixture": cid, "check": cid, "broken": what, "options": dict(sorted(o.items())),
             "expect_fail": [] if w else sorted([cid] + co), "expect_warn": [cid] if w else [],
             "level_confirmed": 0 if any(x.startswith("P1-SEC-") for x in co) else 1}  # a Level 1 check fails too
        if co:
            e["allowed_co_failures"] = {"checks": co, "reason": why}
        expected["fixtures"].append(e)
    with open(os.path.join(out, "expected.json"), "wb") as f:
        f.write(H.json_bytes(expected))
    return out


# ---- verify ----------------------------------------------------------------------------------------------------

def run(out, e):
    """validate() one expected.json entry with its options; returns the report."""
    from lusmid.cli import validate
    o = e.get("options", {})
    rep, _ = validate(os.path.join(out, "fixtures", e["fixture"]), quiet=True,
                      qms_index=os.path.join(out, o["qms_index"]) if o.get("qms_index") else None,
                      verify_release=bool(o.get("verify_release")), strict=bool(o.get("strict")),
                      previous=os.path.join(out, o["previous"]) if o.get("previous") else None)
    return rep


def verify(out=OUT):
    """[(fixture, check, fails, warns, level_confirmed, ok)] for every entry of expected.json."""
    with open(os.path.join(out, "expected.json"), encoding="utf-8") as f:
        exp = json.load(f)
    rows = []
    for e in exp["fixtures"]:
        rep = run(out, e)
        fails = sorted(c["id"] for c in rep["checks"] if c["status"] == "fail")
        warns = sorted(c["id"] for c in rep["checks"] if c["status"] == "warn")
        ok = (fails == e["expect_fail"] and warns == e["expect_warn"]
              and rep["level_confirmed"] == e["level_confirmed"])
        rows.append((e["fixture"], e["check"] or "-", fails, warns, rep["level_confirmed"], ok))
    return rows


def tree(folder):
    out = {}
    for d, _, fs in os.walk(folder):
        for f in fs:
            p = os.path.join(d, f)
            out[os.path.relpath(p, folder).replace(os.sep, "/")] = _read(p)
    return out


def main(argv):
    diff = []
    if "--check" in argv:
        tmp = tempfile.mkdtemp(prefix="lusmid-conformance-l2-")
        try:
            built = make(os.path.join(tmp, "level2"))
            rows = verify(built)
            got, want = tree(built), tree(OUT)
            diff = sorted(set(got) ^ set(want)) + sorted(k for k in set(got) & set(want) if got[k] != want[k])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    else:
        rows = verify(make(OUT))
    bad = [r for r in rows if not r[5]]
    for fixture, cid, fails, warns, lvl, ok in rows:
        print(f"{'ok  ' if ok else 'MISS'} {fixture:<12} expect {cid:<11} level {lvl} "
              f"fail: {', '.join(fails) or 'none'}" + (f" | warn: {', '.join(warns)}" if warns else ""))
    print(f"{len(rows) - len(bad)} of {len(rows)} fixture runs as expected")
    for k in diff:
        print(f"DIFF {k}")
    if "--check" in argv:
        print(f"byte-identical rebuild: {'yes' if not diff else f'no, {len(diff)} files differ'}")
    return 1 if bad or diff else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
