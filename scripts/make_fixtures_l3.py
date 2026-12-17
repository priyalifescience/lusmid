"""Level 3 conformance fixtures (P38, R4-17, R15-13): one good package per dataset role and one broken copy per
Level 3 check.

  conformance/level3/fixtures/good_<role>/   research package (tests/helpers_l3.make_l3), non_critical, human in the
                                             loop declared, role development / test / monitoring / full: every
                                             in-scope Level 3 check passes (P3-SYN-01 advisory: synthetic train and
                                             tune records are reported) and the Level 3 advisory would confirm
  conformance/level3/fixtures/good_gmp/      the fictional tablet plant example (gmp_record, in_gmp, P37)
  conformance/level3/fixtures/good_g5_*/     Annex G.5 worked declarations (critical, with human in the loop) that
                                             pass P3-INT-03, -04 and -05; critical without module C, so Level 3
                                             would not confirm (R4-03)
  conformance/level3/fixtures/<CHECK-ID>/    a copy with exactly one rule broken; only <CHECK-ID> fails (or warns,
                                             for the W checks)
  conformance/level3/qms/<fixture>_qms_index.csv (+ .meta.json)   each fixture's fictional QMS index
  conformance/level3/expected.json           what each fixture must give, with its run options

The R4-16 rows (P3-SPL-04, P3-SPL-05, P3-LAB-01) are broken in a critical package, where they fail (E); the
non-critical warning is covered by the unit tests. A critical package claiming Level 3 without module C never
would-confirm (R4-03), which expected.json records.

Run:  python scripts/make_fixtures_l3.py            write the fixtures, then verify them
      python scripts/make_fixtures_l3.py --check    rebuild in a temp folder, verify, and compare byte for byte
Everything is FICTIONAL.
"""
import copy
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
sys.path.insert(0, HERE)

import helpers_l3 as L3  # noqa: E402
from helpers_l2 import csv_bytes, list_hash, sha  # noqa: E402

SUITE_VERSION = "0.1.0-draft"
OUT = os.path.join(ROOT, "conformance", "level3")
ROLES = ("development", "test", "monitoring", "full")
DATA = f"data/{L3.TABLE}.csv"


# ---- editing helpers (draft level, before build) ---------------------------------------------------------------

def rows_of(b):
    return list(csv.reader(io.StringIO(b.decode("utf-8"), newline="")))


def edit_data(d, fn):
    """Edit the data table (fn(header, rows)) and re-seal everything that hashes it: the provenance chain, the
    transfer control total and split.json dataset_hash, so only the rule under test breaks."""
    allrows = rows_of(d.files[DATA])
    body = allrows[1:]
    fn(allrows[0], body)
    d.files[DATA] = csv_bytes(allrows[0], body)
    new = sha(d.files[DATA])
    prov = d.docs["provenance.json"]
    for a in prov["activities"]:
        for g in a.get("generated", []):
            if isinstance(g, dict) and g.get("entity") == DATA:
                g["sha256"] = new
    prov["transfer"]["control_totals"]["after"] = list_hash([(DATA, new)])
    d.docs["evidence/split.json"]["dataset_hash"] = list_hash([(DATA, new)])


def edit_splits(d, fn):
    allrows = rows_of(d.files["evidence/splits.csv"])
    body = allrows[1:]
    fn(allrows[0], body)
    d.files["evidence/splits.csv"] = csv_bytes(allrows[0], body)
    new = sha(d.files["evidence/splits.csv"])
    for a in d.docs["provenance.json"]["activities"]:
        for part in ("generated", "used"):
            for g in a.get(part, []):
                if isinstance(g, dict) and g.get("entity") == "evidence/splits.csv":
                    g["sha256"] = new


def ids_in(d, split):
    return [r["batch_id"] for r in d.notes["rows"] if r["split"] == split]


def field(d, name):
    return next(f for f in d.desc["resources"][0]["schema"]["fields"] if f["name"] == name)


def critical(d):
    d.docs["evidence/intended_use.json"]["criticality"] = "critical"


# ---- one mutation per check --------------------------------------------------------------------------------------

def m_int01(d):
    d.docs["evidence/intended_use.json"]["sme_approver"] = "svc-split-01"  # a declared system account


def m_int02(d):
    d.docs["evidence/intended_use.json"]["approved_at"] = "2026-10-21T09:00:00+00:00"  # after the test use 10-20


def components(d, *comps):
    d.docs["evidence/intended_use.json"]["model_components"] = [
        {"model_family": f, "model_class": c, "role": r} for f, c, r in comps]


def m_int03(d):
    """Annex G.5 row 2: a generative decision component in a critical use; the QA scope pointer and declared human
    in the loop do not clear it (R6-25a, R6-25b)."""
    critical(d)
    components(d, ("generative_llm", "generative", "decision"))
    d.docs["evidence/intended_use.json"]["annex22_scope_ref"] = "ref-qa-scope-01"


def m_int04(d):
    """Annex G.5: non-critical, a generative assist component with no human in the loop (R6-25c)."""
    components(d, ("ml_classical", "static_deterministic", "decision"), ("generative_llm", "generative", "assist"))
    d.docs["evidence/intended_use.json"]["human_in_the_loop"]["declared"] = False


def m_int05(d):
    """Annex G.5: non-critical, a generative_llm family declared static_deterministic (R6-25d)."""
    components(d, ("generative_llm", "static_deterministic", "decision"))


def g_brr(d):
    """Annex G.5 batch record review, critical, with human in the loop: P3-INT-03, -04, -05 pass."""
    critical(d)
    components(d, ("rule_based", "static_deterministic", "decision"),
               ("ml_classical", "static_deterministic", "assist"), ("generative_llm", "generative", "assist"))


def g_supplier(d):
    """Annex G.5 supplier data (CoA review), critical, with human in the loop: P3-INT-03, -04, -05 pass."""
    critical(d)
    components(d, ("ml_classical", "static_deterministic", "decision"), ("generative_llm", "generative", "assist"))


def m_sub01(d):
    del field(d, "line_id")["lusmid:subgroup"]


def m_spl01(d):
    def fn(h, rows):
        rows.append(["FX-B-9999", "unused", "FX-B-9999", "", "listed but not in the package", L3.TABLE])
    edit_splits(d, fn)


def m_spl02(d):
    train, test = ids_in(d, "train")[0], ids_in(d, "test")[0]

    def fn(h, rows):
        i = h.index("physical_object_id")
        for r in rows:
            if r[0] in (train, test):
                r[i] = "FX-TABLET-LOT-01"  # one physical lot in train and in test
    edit_splits(d, fn)


def m_spl03(d):
    d.docs["evidence/split.json"]["split_at"] = "2026-10-12T10:00:00+00:00"  # after training started 10-12 09:00


def m_spl04(d):
    critical(d)
    d.docs["evidence/intended_use.json"]["subgroups"][0]["min_test_n"] = 9  # 8 test batches per product


def m_spl05(d):
    critical(d)
    rid = ids_in(d, "test")[0]

    def fn(h, rows):
        next(r for r in rows if r[0] == rid)[h.index("review_status")] = "entered"
    edit_data(d, fn)


def m_leak01(d):
    src, dst = ids_in(d, "train")[0], ids_in(d, "test")[0]

    def fn(h, rows):
        a = next(r for r in rows if r[0] == src)
        b = next(r for r in rows if r[0] == dst)
        for c in L3.FEATURES + ["granulation_temp_z"]:
            b[h.index(c)] = a[h.index(c)]
    edit_data(d, fn)


def m_lab01(d):
    critical(d)
    test_batch = d.docs["evidence/labels.json"]["labels"][0]["batches"][1]
    test_batch["verifiers"] = [L3.LABELLER]  # the verifier is one of the labellers


def m_syn01(d):
    for a in d.docs["provenance.json"]["activities"]:
        a.pop("synthetic", None)  # synthetic records, but no activity records the generator and justification


def m_syn03(d):
    rid = ids_in(d, "train")[0]

    def fn(h, rows):
        next(r for r in rows if r[0] == rid)[h.index("is_synthetic")] = ""
    edit_data(d, fn)


def m_pre01(d):
    d.docs["evidence/preprocessing.json"]["steps"][0]["code_hash"] = "0badc0de0badc0de"


def m_cov01(d):
    d.docs["quality.json"]["coverage"]["by_split"]["test"] = 15


def m_mon01(d):
    d.docs["evidence/monitoring_baseline.json"]["features"].pop()


def m_bnd01(d):
    allrows = rows_of(d.files["evidence/model_bindings.csv"])
    allrows[1][allrows[0].index("package_hash")] = "anchor:no_such_anchor"
    d.files["evidence/model_bindings.csv"] = csv_bytes(allrows[0], allrows[1:])


def m_hit01(d):
    rows = L3.hitl_rows()
    rows[2]["reviewer"] = ""
    d.files["evidence/hitl_log.parquet"] = L3.hitl_parquet(rows)


def a_dec01(b):
    """After the build: the QMS record of the intended-use master cites another file hash (R6-13 a)."""
    with open(b.qms_index, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        if r["ref_id"] == "ref-iu-master-01":
            r["bound_sha256"] = "0" * 64
    L3.write_qms(b.qms_index, rows)


def m_use01(d):
    allrows = rows_of(d.files["evidence/test_events.csv"])
    allrows.append(["2026-11-05T10:00:00+00:00", L3.MODEL_ID, "1.1.0", "acceptance_test"])
    d.files["evidence/test_events.csv"] = csv_bytes(allrows[0], allrows[1:])


def m_syn02(root, qms):
    """gmp_record base (the fictional example): drop the fictional-example exemption, so the synthetic rows in
    tables not named *_synthetic break R6-34a."""
    import make_examples
    from lusmid.build import build, write_descriptor
    make_examples.make_fictional(root, make_examples.OWNER_REVIEW)
    with open(os.path.join(root, "datapackage.json"), encoding="utf-8") as f:
        desc = json.load(f)
    desc["lusmid"]["synthetic_example"] = False
    write_descriptor(root, desc)
    build(root, strict=True)


# (check, base, broken, mutate, after, expected status of the check)
MUTATIONS = [
    ("P3-INT-01", "full", "the intended use is approved by a system account, not an individual", m_int01, None, "fail"),
    ("P3-INT-02", "full", "the intended use was approved after the first acceptance-test use", m_int02, None, "fail"),
    ("P3-INT-03", "full", "critical use with a generative decision component; a QA scope pointer and human in the "
     "loop are declared and do not clear it", m_int03, None, "fail"),
    ("P3-INT-04", "full", "a generative assist component with no human in the loop declared", m_int04, None, "fail"),
    ("P3-INT-05", "full", "a generative_llm component declared static_deterministic (not allowed by Table 6.13.1-A)",
     m_int05, None, "fail"),
    ("P3-SUB-01", "full", "the line subgroup has no column marked lusmid:subgroup", m_sub01, None, "fail"),
    ("P3-SPL-01", "full", "splits.csv lists a record that is not in the package", m_spl01, None, "fail"),
    ("P3-SPL-02", "full", "one physical object appears in train and in test", m_spl02, None, "fail"),
    ("P3-SPL-03", "full", "the split was made after training started", m_spl03, None, "fail"),
    ("P3-SPL-04", "full", "critical: a subgroup has 8 test records against min_test_n 9", m_spl04, None, "fail"),
    ("P3-SPL-05", "full", "critical: a test record's review status is not final", m_spl05, None, "fail"),
    ("P3-LEAK-01", "full", "a test record has the same normalised features as a train record", m_leak01, None,
     "warn"),
    ("P3-LAB-01", "full", "critical: the test label batch's only verifier is one of its labellers", m_lab01, None,
     "fail"),
    ("P3-SYN-01", "full", "synthetic records, but no provenance activity records the generator", m_syn01, None,
     "fail"),
    ("P3-SYN-02", "gmp", "gmp_record synthetic rows outside a _synthetic resource, no fictional-example declaration",
     None, None, "fail"),
    ("P3-SYN-03", "full", "an empty is_synthetic cell", m_syn03, None, "fail"),
    ("P3-PRE-01", "full", "the normalisation step's code hash differs from its provenance activity", m_pre01, None,
     "fail"),
    ("P3-COV-01", "full", "the coverage section says 15 test records; splits.csv has 16", m_cov01, None, "fail"),
    ("P3-MON-01", "full", "no baseline for one input feature", m_mon01, None, "fail"),
    ("P3-BND-01", "full", "a model binding names a lakehouse anchor that does not exist", m_bnd01, None, "fail"),
    ("P3-HIT-01", "full", "a human-in-the-loop row has no reviewer", m_hit01, None, "fail"),
    ("P3-DEC-01", "full", "the QMS record of the intended-use master cites another file hash", None, a_dec01, "fail"),
    ("P3-USE-01", "full", "two acceptance-test uses for two versions of the same model", m_use01, None, "warn"),
]

# Annex G.5 worked declarations that pass P3-INT-03, -04 and -05 (CODE01-B CC-20). Both are critical uses, so they
# need module C and never would-confirm Level 3 alone (R4-03): (fixture, declaration, mutate)
GOOD_G5 = [
    ("good_g5_batch_record_review", "Annex G.5 batch record review: critical; rule_based static decision, "
     "ml_classical static assist, generative_llm generative assist; human in the loop", g_brr),
    ("good_g5_supplier_data", "Annex G.5 supplier data: critical; ml_classical static decision, generative_llm "
     "generative assist; human in the loop", g_supplier),
]

# Co-failures the spec makes unavoidable: {check id: (other failing ids, other warning ids, reason)}. Keep this rare.
CO_FAILURES = {
    "P3-SUB-01": (["P3-COV-01"], ["P3-SPL-04"],
                  "R6-30 and R6-26a read the subgroup column: with no column marked, the coverage section cannot "
                  "match the data (P3-COV-01) and the subgroup's test count cannot be shown (P3-SPL-04, non-critical "
                  "so a warning)"),
}


# ---- build -------------------------------------------------------------------------------------------------------

def _move_qms(fx_root, name, out, qms_src, meta_src):
    qd = os.path.join(out, "qms")
    os.makedirs(qd, exist_ok=True)
    os.replace(qms_src, os.path.join(qd, name + "_qms_index.csv"))
    if meta_src and os.path.exists(meta_src):
        os.replace(meta_src, os.path.join(qd, name + "_qms_index.meta.json"))
    return "qms/" + name + "_qms_index.csv"


def _entry(fixture, check, broken, qms, status=None, warn=None, fail=None, would=True, extra=None):
    e = {"fixture": fixture, "check": check, "broken": broken, "options": {"qms_index": qms},
         "expect_fail": sorted(fail or []), "expect_warn": sorted(warn or []), "expect_status": status,
         "level_confirmed": 2, "level3_would_confirm": would}
    e.update(extra or {})
    return e


def make(out=OUT):
    if os.path.exists(out):
        shutil.rmtree(out)
    fx = os.path.join(out, "fixtures")
    os.makedirs(fx)
    noop = lambda d: None  # noqa: E731  (forces a fresh build, not the session cache)
    entries = []
    for role in ROLES:
        name = f"good_{role}"
        b = L3.make_l3(os.path.join(fx, name), role=role, mutate=noop)
        q = _move_qms(fx, name, out, b.qms_index, b.meta_path)
        entries.append(_entry(name, None, None, q))
    gmp = os.path.join(fx, "good_gmp")
    import make_examples
    make_examples.make_fictional(gmp, make_examples.OWNER_REVIEW)
    q = _move_qms(fx, "good_gmp", out, gmp + "_qms_index.csv", gmp + "_qms_index.meta.json")
    entries.append(_entry("good_gmp", None, None, q))
    for name, what, mutate in GOOD_G5:
        b = L3.make_l3(os.path.join(fx, name), mutate=mutate)
        q = _move_qms(fx, name, out, b.qms_index, b.meta_path)
        entries.append(_entry(name, None, None, q, would=False, extra={"declared": what}))
    for cid, base, what, mutate, after, status in MUTATIONS:
        dst = os.path.join(fx, cid)
        if base == "gmp":
            m_syn02(dst, None)
            q = _move_qms(fx, cid, out, dst + "_qms_index.csv", dst + "_qms_index.meta.json")
        else:
            b = L3.make_l3(dst, mutate=mutate or noop, after=after)
            q = _move_qms(fx, cid, out, b.qms_index, b.meta_path)
        co, co_w, why = CO_FAILURES.get(cid, ([], [], None))
        crit = cid in ("P3-INT-03", "P3-SPL-04", "P3-SPL-05", "P3-LAB-01")  # INT-03: critical, and it fails
        would = status in ("warn",) and not crit
        e = _entry(cid, cid, what, q, status=status, fail=([cid] if status == "fail" else []) + co,
                   warn=([cid] if status == "warn" else []) + co_w, would=would)
        if co or co_w:
            e["allowed_co_failures"] = {"fail": co, "warn": co_w, "reason": why}
        entries.append(e)
    expected = {
        "suite_version": SUITE_VERSION,
        "note": "FICTIONAL Level 3 fixtures (R4-17). Run each fixture with --qms-index (path relative to this file). "
                "Level 3 is provisional in LUSMID 0.1: level_confirmed stays 2 and the report's level3 block gives "
                "the advisory result. The good fixtures would confirm Level 3; each broken one fails (or warns on) "
                "exactly its check and no other check. The good_g5 fixtures are critical uses that pass every Level 3 "
                "check but need module C to would-confirm.",
        "fixtures": entries}
    with open(os.path.join(out, "expected.json"), "wb") as f:
        f.write((json.dumps(expected, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    return out


# ---- verify ------------------------------------------------------------------------------------------------------

def run(out, e):
    from lusmid.cli import validate
    from lusmid.tables import clear_cache
    clear_cache()
    rep, _ = validate(os.path.join(out, "fixtures", e["fixture"]), quiet=True,
                      qms_index=os.path.join(out, e["options"]["qms_index"]))
    return rep


def verify(out=OUT):
    with open(os.path.join(out, "expected.json"), encoding="utf-8") as f:
        exp = json.load(f)
    rows = []
    for e in exp["fixtures"]:
        rep = run(out, e)
        by = {c["id"]: c for c in rep["checks"]}
        fails = sorted(k for k, c in by.items() if c["status"] == "fail")
        warns = sorted(k for k, c in by.items() if c["status"] == "warn")
        status_ok = e["check"] is None or by[e["check"]]["status"] == e["expect_status"]
        would = (rep.get("level3") or {}).get("would_confirm")
        ok = (fails == e["expect_fail"] and warns == e["expect_warn"] and status_ok
              and rep["level_confirmed"] == e["level_confirmed"] and would == e["level3_would_confirm"])
        rows.append((e["fixture"], e["check"] or "-", fails, warns, would, ok))
    return rows


def tree(folder):
    out = {}
    for d, _, fs in os.walk(folder):
        for f in fs:
            p = os.path.join(d, f)
            with open(p, "rb") as fh:
                out[os.path.relpath(p, folder).replace(os.sep, "/")] = fh.read()
    return out


def main(argv):
    diff = []
    if "--check" in argv:
        tmp = tempfile.mkdtemp(prefix="lusmid-conformance-l3-")
        try:
            built = make(os.path.join(tmp, "level3"))
            rows = verify(built)
            got, want = tree(built), tree(OUT)
            diff = sorted(set(got) ^ set(want)) + sorted(k for k in set(got) & set(want) if got[k] != want[k])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    else:
        rows = verify(make(OUT))
    bad = [r for r in rows if not r[5]]
    for fixture, cid, fails, warns, would, ok in rows:
        print(f"{'ok  ' if ok else 'MISS'} {fixture:<16} expect {cid:<11} would_confirm {would} "
              f"fail: {', '.join(fails) or 'none'}" + (f" | warn: {', '.join(warns)}" if warns else ""))
    print(f"{len(rows) - len(bad)} of {len(rows)} fixture runs as expected")
    for k in diff:
        print(f"DIFF {k}")
    if "--check" in argv:
        print(f"byte-identical rebuild: {'yes' if not diff else f'no, {len(diff)} files differ'}")
    return 1 if bad or diff else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
