"""P16: the Stage 2 frame. Level runner and level gate, profile scoping, Level 2 schemas, shared readers and
pointer resolution, CLI options, and the good Level 2 test packages. FICTIONAL data only."""
import copy
import csv
import json
import os
import sys
import types

import pytest

from helpers import write_package
from helpers_l2 import list_hash, make_gmp, make_public, sha, write_qms
from lusmid import level2, registry, report, schemas, scoping
from lusmid.cli import main, validate
from lusmid.package import load
from lusmid.registry import CheckResult, check
from lusmid.report import content_sha256


def by_id(rep):
    return {c["id"]: c for c in rep["checks"]}


class Opts:
    def __init__(self, qms=None):
        self.qms_index = qms


@pytest.fixture
def pub(tmp_path):
    return make_public(tmp_path / "pub")


@pytest.fixture
def gmp(tmp_path):
    return make_gmp(tmp_path / "gmp")


# ---- schemas ----------------------------------------------------------------------------------------------

def test_level2_schemas_compile():
    for rel, iri in schemas.LEVEL2_SCHEMAS.items():
        assert schemas.errors(iri, {}) is not None, rel  # compiles and runs
    cols = schemas.csv_columns()
    assert cols["exclusions.csv"]["columns"][0] == "record_id"
    assert "bound_sha256" in cols["qms_index.csv"]["columns"]


def test_good_packages_files_match_their_schemas(pub, gmp):
    for b, names in ((pub, ("provenance", "quality", "refs")),
                     (gmp, ("provenance", "quality", "refs", "audit_trail_refs", "retention", "preprocessing",
                            "release_ref"))):
        pkg = load(b.root)
        for n in names:
            assert getattr(level2, n)(pkg)[-1] == [], (b.root, n)
        assert level2.exclusions(pkg)[1] == []
    assert level2.retention_inputs(load(gmp.root))[1] == []
    assert level2.qms_index_meta(Opts(gmp.qms_index))[1] == []


BAD = [
    (schemas.PROVENANCE_IRI, lambda d: d.pop("activities")),
    (schemas.PROVENANCE_IRI, lambda d: d["activities"][0]["used"][0].pop("extraction_method")),  # source entity
    (schemas.PROVENANCE_IRI, lambda d: d["activities"][0].__setitem__("code", {"change_control_ref": "x"})),
    (schemas.PROVENANCE_IRI, lambda d: d["transfer"].pop("audit_trail_ref")),
    (schemas.PROVENANCE_IRI, lambda d: d["source_verification"].pop("verifier")),
    (schemas.QUALITY_IRI, lambda d: d["claims"][0].pop("tolerance")),  # lusmid-validate claim needs a tolerance
    (schemas.QUALITY_IRI, lambda d: d["claims"][0].__setitem__("result", "high")),
    (schemas.QUALITY_IRI, lambda d: d["claims"][0].pop("checked_by_role")),
    (schemas.AUDIT_TRAIL_IRI, lambda d: d["systems"][0]["electronic_copy"].__setitem__("obtainable", False)),
    (schemas.AUDIT_TRAIL_IRI, lambda d: d["systems"][0]["extraction_review"].pop("reviewer")),
    (schemas.RETENTION_IRI, lambda d: d["entries"][0].__setitem__("retention_class", "batch_record_special")),
    (schemas.RETENTION_IRI, lambda d: d["entries"][0].pop("last_restore_test")),
    (schemas.RELEASE_REF_IRI, lambda d: d["pointer"].__setitem__("kind", "approval")),
    (schemas.RELEASE_REF_IRI, lambda d: d["pointer"].pop("bound_sha256")),
    (schemas.PREPROCESSING_IRI, lambda d: d["steps"][0].pop("code_hash")),
]
FILES = {schemas.PROVENANCE_IRI: "provenance.json", schemas.QUALITY_IRI: "quality.json",
         schemas.AUDIT_TRAIL_IRI: "evidence/audit_trail_refs.json", schemas.RETENTION_IRI: "evidence/retention.json",
         schemas.RELEASE_REF_IRI: "release_ref.json", schemas.PREPROCESSING_IRI: "evidence/preprocessing.json"}


@pytest.mark.parametrize("iri,breaker", BAD)
def test_schemas_reject_bad_files(gmp, iri, breaker):
    with open(os.path.join(gmp.root, *FILES[iri].split("/")), encoding="utf-8") as f:
        good = json.load(f)
    assert schemas.errors(iri, good) == []
    bad = copy.deepcopy(good)
    breaker(bad)
    assert schemas.errors(iri, bad)


def test_qms_meta_schema_rejects_missing_exporter(gmp):
    with open(gmp.meta_path, encoding="utf-8") as f:
        meta = json.load(f)
    meta.pop("exported_by")
    assert schemas.errors(schemas.QMS_META_IRI, meta)


@pytest.mark.parametrize("where,value", [
    (("lusmid:alcoaMap",), {"operator_name": "analyst"}),           # not an ALCOA+ role
    (("lusmid:alcoaMap", "actor"), {"actor_kind": "system"}),         # constant without a value
    (("lusmid:reviewState",), "partly"),
    (("lusmid:profileTable",), "lab"),
])
def test_profile_rejects_bad_table_keys(gmp, where, value):
    desc = copy.deepcopy(gmp.desc)
    s = desc["resources"][0]["schema"]
    for k in where[:-1]:
        s = s[k]
    s[where[-1]] = value
    assert schemas.errors(schemas.PROFILE_IRI, desc)


def test_profile_rejects_time_series_without_historian(gmp):
    desc = copy.deepcopy(gmp.desc)
    ts = next(r for r in desc["resources"] if r["name"] == "process_timeseries")
    ts["schema"]["lusmid:timeSeries"].pop("historian_id")
    assert schemas.errors(schemas.PROFILE_IRI, desc)


# ---- good packages: Level 1, chain integrity --------------------------------------------------------------

@pytest.mark.parametrize("maker", [make_public, make_gmp])
def test_good_level2_packages_pass_level1_without_findings(tmp_path, maker):
    b = maker(tmp_path / "p")
    rep, code = validate(b.root, level="1", quiet=True, qms_index=b.qms_index)
    assert code == 0 and rep["level_confirmed"] == 1
    assert [(c["id"], f) for c in rep["checks"] for f in c.get("findings", [])] == []


def test_gmp_package_is_coherent(gmp):
    pkg = load(gmp.root)
    res = level2.resource_by_path(pkg)
    prov, _ = level2.provenance(pkg)
    generated = {g["entity"]: g["sha256"] for a in prov["activities"] for g in a["generated"] if isinstance(g, dict)}
    used = {u["entity"]: u["sha256"] for a in prov["activities"] for u in a["used"] if "sha256" in u}
    for r in pkg.resources:  # every data and code-list resource is generated, with the descriptor's hash
        if r.get("lusmid:role") in ("data", "codelist"):
            assert generated[r["path"]] == level2.declared_sha256(r)
    for ent, h in used.items():  # every internal input is an earlier output (hash chain, R9-03)
        assert generated[ent] == h
    data = [r for r in pkg.resources if r.get("lusmid:role") == "data"]
    count = sum(level2.row_count(pkg, r) for r in data)
    excl, _ = level2.exclusions(pkg)
    t = prov["transfer"]
    assert t["package_count"] == count
    assert t["source_count"] == count + sum(1 for e in excl if e["exclusion_scope"] == "package")
    assert t["control_totals"]["after"] == list_hash([(r["path"], level2.declared_sha256(r)) for r in data])
    rel, _ = level2.release_ref(pkg)
    assert rel["pointer"]["bound_sha256"] == pkg.lusmid["package_hash"]
    with open(os.path.join(gmp.root, "conformance_report.json"), encoding="utf-8") as f:
        rep = json.load(f)
    assert rel["report_content_sha256"] == rep["report_content_sha256"] == content_sha256(rep)  # decision 3
    rows, _ = level2.retention_inputs(pkg)
    latest = max(max(f"{int(r['expiry_date'][:4]) + 1}{r['expiry_date'][4:]}",
                     f"{int(r['qp_certification_date'][:4]) + 5}{r['qp_certification_date'][4:]}") for r in rows)
    assert level2.retention(pkg)[0]["entries"][0]["retain_until"] == latest
    assert pkg.exists("dictionary.csv")


def test_public_package_is_coherent(pub):
    pkg = load(pub.root)
    prov, _ = level2.provenance(pkg)
    data = res = level2.resource_by_path(pkg)["data/exports.csv"]
    assert prov["activities"][-1]["generated"][0]["sha256"] == level2.declared_sha256(res)
    assert prov["transfer"]["source_count"] == level2.row_count(pkg, data) + 1
    assert pkg.lusmid["external_anchor"]["doi"].startswith("10.0000/")  # clearly fictional DOI
    assert not pkg.exists("release_ref.json")


def test_mutate_after_and_extension_hooks(tmp_path):
    seen = []
    ext = types.ModuleType("helpers_l2_p29")
    ext.extend_public = lambda d: seen.append("ext") or d.desc["lusmid"].__setitem__("dataset_version", "1.0.1")
    sys.modules["helpers_l2_p29"] = ext
    try:
        b = make_public(tmp_path / "p", mutate=lambda d: seen.append("mutate"),
                        after=lambda built: seen.append(os.path.isdir(built.root)))
    finally:
        del sys.modules["helpers_l2_p29"]
    assert seen == ["ext", "mutate", True]
    assert b.desc["lusmid"]["dataset_version"] == "1.0.1"


def test_cached_copies_are_independent(tmp_path):
    a, b = make_gmp(tmp_path / "a"), make_gmp(tmp_path / "b")
    assert a.root != b.root and a.qms_index != b.qms_index and os.path.isfile(b.meta_path)
    os.remove(os.path.join(a.root, "quality.json"))
    assert os.path.isfile(os.path.join(b.root, "quality.json"))


def test_level1_package_gets_no_dictionary(tmp_path):
    write_package(str(tmp_path))
    assert not os.path.exists(tmp_path / "dictionary.csv")


# ---- level gate ---------------------------------------------------------------------------------------------

def test_claim_2_on_level1_package_confirms_1(tmp_path):
    write_package(str(tmp_path), lambda d, f: d["lusmid"].__setitem__("level_claimed", "2"))
    rep, code = validate(str(tmp_path), quiet=True)
    assert rep["level_claimed"] == "2" and rep["level_confirmed"] == 1 and code == 1
    assert any(c["level"] == 2 and c["status"] == "fail" for c in rep["checks"])  # all 34 L2 checks built: a L1-only package fails them


def _results(ids, status="pass", **kw):
    return [CheckResult(i, status, i, 2, **kw) for i in ids]


L1 = [CheckResult(i, "pass", "x", 1) for i in sorted(report.LEVEL_CHECKS[1])]  # CC-39: every Level 1 check


def test_level2_needs_every_level2_check():
    allc = sorted(report.LEVEL_CHECKS[2])
    assert len(allc) == 34  # spec 4.5 table (the Stage 2 plan's "33" is a miscount, spec_issues_P16)
    assert report.confirmed_level(L1 + _results(allc), 2, False) == 2
    assert report.confirmed_level(L1 + _results(allc[1:]), 2, False) == 1
    assert report.missing_checks(L1 + _results(allc[1:]), 2) == allc[:1]
    assert report.confirmed_level(L1[1:] + _results(allc), 2, False) == 0  # CC-39: a missing Level 1 check blocks


def test_out_of_scope_not_run_never_blocks():
    allc = sorted(report.LEVEL_CHECKS[2])
    oos = _results(allc[:1], "not-run", reason="not in scope", out_of_scope=True)
    assert report.confirmed_level(L1 + oos + _results(allc[1:]), 2, False) == 2
    blocked = _results(allc[:1], "not-run", reason="no QMS index given")
    assert report.confirmed_level(L1 + blocked + _results(allc[1:]), 2, False) == 1


@pytest.fixture
def fake_level2(monkeypatch):
    """Pretend Level 2 is one check, P2-ZZZ-99, so the gate, the cap and scoping can be tested end to end."""
    state = {"cap": False}

    @check("P2-ZZZ-99", "frame test check", level=2)
    def _zzz(pkg, opts):
        if state["cap"]:
            opts.level_cap = 1
            opts.level_notes.append("R15-10a: unresolved QMS evidence caps the confirmed level at 1")
        return []
    monkeypatch.setattr(report, "LEVEL_CHECKS", {2: frozenset({"P2-ZZZ-99"})})
    yield state
    registry.REGISTRY.pop("P2-ZZZ-99", None)


def test_gmp_package_reaches_level2_and_cap_lowers_it(gmp, fake_level2):
    rep, code = validate(gmp.root, quiet=True, qms_index=gmp.qms_index)
    assert (rep["level_confirmed"], code) == (2, 0), [(c["id"], c["status"]) for c in rep["checks"]
                                                       if c["status"] != "pass"]
    assert by_id(rep)["P2-ZZZ-99"]["status"] == "pass"
    fake_level2["cap"] = True
    rep, code = validate(gmp.root, quiet=True, qms_index=gmp.qms_index)
    assert (rep["level_confirmed"], code) == (1, 1)
    assert any("R15-10a" in n for n in rep["level_notes"])


def test_public_package_scopes_out_gmp_check(pub, fake_level2):
    rep, code = validate(pub.root, quiet=True)
    c = by_id(rep)["P2-ZZZ-99"]
    assert c["status"] == "not-run" and "public_reference" in c["reason"]
    assert (rep["level_confirmed"], code) == (2, 0)


def test_level3_claim_is_capped_with_note(tmp_path, fake_level2):
    # CC-38 (R4-18): a Level 3 claim needs lusmid.dataset_role, or P1-DP-01 fails
    gmp = make_gmp(tmp_path / "gmp3", mutate=lambda d: d.desc["lusmid"].__setitem__("dataset_role", "full"))
    rep, code = validate(gmp.root, level="3", quiet=True, qms_index=gmp.qms_index)
    assert rep["level_confirmed"] == 2 and code == 1
    # Stage 3 (P31): a Level 3 claim gets the advisory level3 block (R4-17); this Level 2 package has no Level 3
    # evidence, so Level 3 would not confirm (while P3 checks are missing, a note says they are not implemented)
    assert rep["level3"]["would_confirm"] is False and rep["level3"]["status"] == "advisory"


# ---- scoping table -------------------------------------------------------------------------------------------

def P(rc, access="public", profiles=(), decision=None):
    gov = {"gmp_scope_decision": {"decision": decision}} if decision else {}
    return types.SimpleNamespace(record_class=rc, access=access, profiles=list(profiles),
                                 lusmid={"governance": gov})


GMP_ALL = ("lusmid:gmp-record/0.1", "lusmid:qc-results/0.1", "lusmid:batch-process/0.1")


@pytest.mark.parametrize("cid,pkg,ok", [
    ("P2-ALC-01", P("gmp_record", "restricted", GMP_ALL[:1]), True),
    ("P2-ALC-01", P("public_reference"), False),
    ("P2-ANC-01", P("public_reference"), True),
    ("P1-QUA-02", P("public_reference"), True),
    ("P1-ODCS-01", P("public_reference"), False),        # not in the public_reference list (4.3)
    ("P1-CAT-01", P("public_reference"), True),
    ("P1-CAT-01", P("research", "restricted"), False),   # access public only
    ("P1-ODCS-02", P("research", "internal"), True),
    ("P1-ODCS-02", P("research", "public"), False),
    ("P2-GOV-01", P("research"), False),                  # P2 checks apply to gmp_record (R4-05)
    ("P1-LIN-02", P("research"), False),
    ("P1-LIN-02", P("gmp_record", "restricted", GMP_ALL[:1]), True),
    ("P1-REF-02", P(None), False),
    ("P2-REL-01", P("gmp_record", "restricted", GMP_ALL[:1], "in_gmp"), True),
    ("P2-REL-01", P("gmp_record", "restricted", GMP_ALL[:1], "outside_gmp"), False),
    ("P4-QC-01", P("gmp_record", "restricted", GMP_ALL[:1]), False),
    ("P4-QC-01", P("gmp_record", "restricted", GMP_ALL[:2]), True),
    ("P4-BAT-01", P("gmp_record", "restricted", GMP_ALL[:2]), False),
    ("P4-BAT-01", P("gmp_record", "restricted", GMP_ALL), True),
    ("P1-VER-01", P("research"), True),
])
def test_scoping_table(cid, pkg, ok):
    got, why = scoping.in_scope(cid, 2, pkg)
    assert got is ok and (ok or why)


def test_level1_checks_are_never_scoped():
    assert scoping.in_scope("P1-DP-01", 1, P("public_reference")) == (True, "")


# ---- CLI options -----------------------------------------------------------------------------------------------

def test_cli_options_reach_the_report(gmp, tmp_path):
    prev = make_public(tmp_path / "older")
    rep, _ = validate(gmp.root, quiet=True, qms_index=gmp.qms_index, verify_release=True, previous=prev.root)
    assert rep["options"]["verify_release"] is True and rep["options"]["previous"] == "older"
    out = tmp_path / "out"
    code = main(["validate", gmp.root, "--qms-index", gmp.qms_index, "--verify-release", "--previous", prev.root,
                 "--out", str(out), "--quiet"])
    with open(out / "conformance_report.json", encoding="utf-8") as f:
        assert json.load(f)["options"]["verify_release"] is True
    assert code in (0, 1)


def test_cli_previous_must_be_a_folder(gmp, tmp_path):
    assert main(["validate", gmp.root, "--previous", str(tmp_path / "nope"), "--no-report", "--quiet"]) == 3


def test_cli_diff(tmp_path, monkeypatch, capsys):
    from lusmid import versions
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir()
    b.mkdir()
    assert main(["diff", str(a), str(tmp_path / "missing")]) == 3
    monkeypatch.setattr(versions, "diff", lambda o, n: {"old": os.path.basename(o), "new": os.path.basename(n)})
    assert main(["diff", str(a), str(b)]) == 0
    assert json.loads(capsys.readouterr().out) == {"old": "a", "new": "b"}

    def bad(o, n):
        raise ValueError("not a LUSMID package")
    monkeypatch.setattr(versions, "diff", bad)
    assert main(["diff", str(a), str(b)]) == 3


# ---- pointer resolution -----------------------------------------------------------------------------------------

def _rows(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_resolve_good_pointers(gmp):
    pkg, o = load(gmp.root), Opts(gmp.qms_index)
    assert level2.resolve_ref_id(pkg, o, "ref-scope-01", expect_kind="approval") == ("resolved", [])
    assert level2.resolve_ref_id(pkg, o, "ref-sop-extract-01", at="2026-12-08T08:00:00+00:00") == ("resolved", [])
    assert o.resolved_pointers["ref-scope-01"] == "resolved"


def test_resolve_failures(gmp):
    pkg = load(gmp.root)
    refs, _ = level2.refs(pkg)
    o = Opts(gmp.qms_index)
    assert level2.resolve_ref_id(pkg, o, "ref-scope-01", expect_kind="sop")[0] == "unresolved"
    assert level2.resolve_ref_id(pkg, o, "ref-none")[0] == "unresolved"
    p = dict(refs["ref-scope-01"], sha256="0" * 64)
    assert level2.resolve(o, p)[0] == "mismatch"  # found, details differ (owner decision 1b)
    p = dict(refs["ref-scope-01"], bound_sha256="1" * 64)
    assert level2.resolve(o, p)[0] == "mismatch"
    assert level2.resolve(o, refs["ref-sop-extract-01"], at="2025-06-01")[0] == "unresolved"
    assert level2.resolve(Opts(None), refs["ref-scope-01"])[0] == "no-index"
    rows = _rows(gmp.qms_index)
    for r in rows:
        if r["ref_id"] == "ref-scope-01":
            r["status"] = "superseded"
    write_qms(gmp.qms_index, rows)
    # P28F-11: R15-10 resolves on found + matching identity and hash; the status rule is only for checks that ask
    assert level2.resolve(Opts(gmp.qms_index), refs["ref-scope-01"]) == ("resolved", [])
    assert level2.qms_status(Opts(gmp.qms_index), "ref-scope-01") == "superseded"
    st, probs = level2.resolve(Opts(gmp.qms_index), refs["ref-scope-01"], require_active=True)
    assert st == "unresolved" and "superseded" in probs[0]


def test_release_pointer_resolves_with_bound_hash(gmp):
    pkg, o = load(gmp.root), Opts(gmp.qms_index)
    rel, _ = level2.release_ref(pkg)
    assert level2.resolve(o, rel["pointer"], expect_kind="package_release") == ("resolved", [])


def test_pre_release_not_run_does_not_block_and_is_stated():
    allc = sorted(report.LEVEL_CHECKS[2])
    rel = [CheckResult("P2-REL-01", "not-run", "x", 2, reason="pre-release: no --verify-release")]
    others = _results([c for c in allc if c != "P2-REL-01"])
    assert report.confirmed_level(L1 + rel + others, 2, False) == 2
    assert report.is_pre_release(rel[0])
    other_reason = [CheckResult("P2-REL-01", "not-run", "x", 2, reason="no QMS index given")]
    assert report.confirmed_level(L1 + other_reason + others, 2, False) == 1
    elsewhere = [CheckResult("P2-AUD-01", "not-run", "x", 2, reason="pre-release")]
    assert not report.is_pre_release(elsewhere[0])


def test_pre_release_note_in_report(gmp, monkeypatch):
    from lusmid.registry import Check, NotRun

    def _rel(pkg, opts):
        raise NotRun("pre-release: run with --verify-release after QA release")
    # setitem restores the real P2-REL-01 (P23) afterwards, or removes the stand-in
    monkeypatch.setitem(registry.REGISTRY, "P2-REL-01", Check("P2-REL-01", "frame test stand-in", 2, _rel))
    monkeypatch.setattr(report, "LEVEL_CHECKS", {2: frozenset({"P2-REL-01"})})
    rep, code = validate(gmp.root, quiet=True, qms_index=gmp.qms_index)
    assert (rep["level_confirmed"], code) == (2, 0)
    assert report.NOT_RELEASED in rep["level_notes"]
