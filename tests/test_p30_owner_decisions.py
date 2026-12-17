"""P30: the owner's decisions on the five key spec questions (build/OWNER_DECISIONS.md, 9 Dec 2026), applied to the
code. FICTIONAL data only.

1b (K2)    a pointer found in the QMS index whose details or hashes differ is 'mismatch', not 'format-only'
2  (K3)    an empty or absent effective_to means the SOP is in force at retrieved_at (tests in test_p28_fix_catalogue)
3  (M3)    the QA release binds the canonical content hash of the pre-release report
4a (H3)    exclusions.csv names the table of each record (tests in test_p17_provenance)
5  (L2)    one definition of an individual ID: fully matches actor_id_pattern and is not a declared system ID
"""
import json
import os

from helpers_l2 import json_bytes, make_gmp, write_qms
from lusmid import level2
from lusmid.cli import validate
from lusmid.package import load
from lusmid.report import content_sha256

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SYSTEM_ACTOR = "S-HIST01"  # declared in the good gmp package as an alcoaMap constant with actor_kind = system


def by_id(rep):
    return {c["id"]: c for c in rep["checks"]}


def msgs(c):
    return " | ".join(f["message"] for f in c.get("findings", []))


def run(b, **kw):
    rep, _ = validate(b.root, quiet=True, qms_index=b.qms_index, **kw)
    return rep


def fails(c, *words):
    assert c["status"] == "fail", c
    for w in words:
        assert w in msgs(c), msgs(c)


def _qms_edit(ref_id, **cells):
    def after(b):
        rows = b.draft.qms
        row = next(r for r in rows if r["ref_id"] == ref_id)
        row.update(cells)
        write_qms(b.qms_index, rows)
    return after


# ---- 1b: pointer status 'mismatch' ----------------------------------------------------------------------------

def test_mismatch_is_reported_warned_and_caps_the_level(tmp_path):
    b = make_gmp(tmp_path / "g", after=_qms_edit("ref-val-lims-01", version="9"), release=False)
    rep = run(b)
    c = by_id(rep)["P1-REF-01"]
    assert c["status"] == "warn", c
    assert "'ref-val-lims-01' was checked against the QMS index and does not match" in msgs(c)
    assert {p["ref_id"]: p["status"] for p in rep["pointers"]}["ref-val-lims-01"] == "mismatch"
    notes = " | ".join(rep["level_notes"])
    assert "ref-val-lims-01 (validation_report, mismatch)" in notes
    assert "R15-10a" in notes and rep["level_confirmed"] <= 1


def test_pointer_not_in_the_index_stays_format_only(tmp_path):
    def after(b):
        write_qms(b.qms_index, [r for r in b.draft.qms if r["ref_id"] != "ref-val-lims-01"])
    rep = run(make_gmp(tmp_path / "g", after=after, release=False))
    assert {p["ref_id"]: p["status"] for p in rep["pointers"]}["ref-val-lims-01"] == "format-only"
    assert by_id(rep)["P1-REF-01"]["status"] == "pass"


def test_resolve_returns_mismatch_only_for_differing_details(tmp_path):
    b = make_gmp(tmp_path / "g", after=_qms_edit("ref-val-lims-01", status="superseded"), release=False)

    class O:
        qms_index, level = b.qms_index, 2
    p = level2.refs(load(b.root))[0]["ref-val-lims-01"]
    assert level2.resolve(O(), p)[0] == "resolved"                      # status is not a resolution condition
    assert level2.resolve(O(), p, require_active=True)[0] == "unresolved"  # not in force: not a mismatch
    assert level2.resolve(O(), dict(p, version="7"))[0] == "mismatch"


def test_mismatched_release_pointer_is_unanchored(tmp_path):
    b = make_gmp(tmp_path / "g", after=_qms_edit("ref-release-01", version="2"))
    rep = run(b, verify_release=True)
    assert any("P2-ANC-01: external anchor of the package hash: unanchored" in n and "does not match" in n
               for n in rep["level_notes"]), rep["level_notes"]
    fails(by_id(rep)["P2-ANC-01"], "unanchored")
    fails(by_id(rep)["P2-REL-01"], "release pointer does not resolve")


# ---- 2: the examples carry no placeholder end date ---------------------------------------------------------------

def test_examples_drop_the_placeholder_end_date():
    with open(os.path.join(ROOT, "examples", "fictional_tablet_plant", "evidence", "refs.json"), encoding="utf-8") as f:
        sops = [p for p in json.load(f)["refs"] if p["kind"] == "sop"]
    assert sops and all(p.get("effective_from") and not p.get("effective_to") for p in sops)


# ---- 3: the release binds the report's content hash -------------------------------------------------------------

def test_content_hash_leaves_out_run_time_and_validator_build():
    rep = {"run_at_utc": "2026-12-09T10:00:00Z", "validator": {"name": "lusmid-validate", "sha256": "a" * 64,
                                                               "dependencies": {"x": "1"}},
           "level_confirmed": 2, "report_sha256": "b" * 64}
    h = content_sha256(rep)
    same = dict(rep, run_at_utc="2027-01-01T00:00:00Z", report_sha256="c" * 64, report_content_sha256=h,
                validator={"name": "lusmid-validate", "sha256": "d" * 64, "dependencies": {"x": "2"}})
    assert content_sha256(same) == h
    assert content_sha256(dict(rep, level_confirmed=1)) != h
    assert content_sha256(dict(rep, validator={"name": "other", "sha256": "a" * 64})) != h


def test_two_runs_give_the_same_content_hash(tmp_path):
    b = make_gmp(tmp_path / "g", release=False)
    r1, r2 = run(b), run(b)
    assert r1["report_content_sha256"] == r2["report_content_sha256"] == content_sha256(r1)


def test_release_binds_the_content_hash(tmp_path):
    b = make_gmp(tmp_path / "g")
    with open(os.path.join(b.root, "release_ref.json"), encoding="utf-8") as f:
        rel = json.load(f)
    with open(os.path.join(b.root, "conformance_report.json"), encoding="utf-8") as f:
        rep = json.load(f)
    assert rel["report_content_sha256"] == rep["report_content_sha256"] == content_sha256(rep)
    c = by_id(run(b, verify_release=True))["P2-REL-01"]
    assert c["status"] == "pass" and not c.get("findings"), c


def _edit_report(fn, keep_own_hash=True):
    """Edit the bound pre-release report; the release record keeps citing the old content hash."""
    def after(b):
        p = os.path.join(b.root, "conformance_report.json")
        with open(p, encoding="utf-8") as f:
            rep = json.load(f)
        fn(rep)
        if not keep_own_hash:
            rep["report_content_sha256"] = content_sha256(rep)
        with open(p, "wb") as f:
            f.write(json_bytes(rep))
    return after


def test_rewritten_run_time_still_matches(tmp_path):
    b = make_gmp(tmp_path / "g", after=_edit_report(lambda r: r.update(run_at_utc="2027-01-01T00:00:00Z")))
    c = by_id(run(b, verify_release=True))["P2-REL-01"]
    assert c["status"] == "pass" and not c.get("findings"), c


def test_edited_report_content_fails(tmp_path):
    b = make_gmp(tmp_path / "g", after=_edit_report(lambda r: r["level_notes"].append("edited"), False))
    fails(by_id(run(b, verify_release=True))["P2-REL-01"],
          "report_content_sha256 does not match the content hash of the pre-release")


def test_report_own_content_hash_must_match(tmp_path):
    b = make_gmp(tmp_path / "g", after=_edit_report(lambda r: r.update(report_content_sha256="e" * 64)))
    fails(by_id(run(b, verify_release=True))["P2-REL-01"], "edited after it was written")


def test_release_ref_without_content_hash_fails(tmp_path):
    def after(b):
        p = os.path.join(b.root, "release_ref.json")
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        d.pop("report_content_sha256")
        with open(p, "wb") as f:
            f.write(json_bytes(d))
    fails(by_id(run(make_gmp(tmp_path / "g", after=after), verify_release=True))["P2-REL-01"],
          "report_content_sha256")


# ---- 5: one definition of an individual ID -------------------------------------------------------------------

def test_individual_id_definition(tmp_path):
    pkg = load(make_gmp(tmp_path / "g", release=False).root)
    assert level2.individual_id(pkg, "U-5KD20M") is None
    assert level2.individual_id(pkg, "U-5KD20M extra") == "pattern"   # full match, not a prefix match
    assert level2.individual_id(pkg, SYSTEM_ACTOR) == "system"        # alcoaMap system constant
    assert level2.individual_id(pkg, "S-ETL001") == "system"          # provenance agent of kind system
    assert level2.individual_id(pkg, "") == "empty"


def test_decided_by_may_not_be_a_system_actor_constant(tmp_path):
    def m(d):
        rows = d.files["exclusions.csv"].decode("utf-8").split("\r\n")
        rows[1] = rows[1].replace("U-3HX8TA", SYSTEM_ACTOR)
        d.files["exclusions.csv"] = "\r\n".join(rows).encode("utf-8")
    rep = run(make_gmp(tmp_path / "g", mutate=m, release=False))
    fails(by_id(rep)["P1-EXC-01"], f"decided_by {SYSTEM_ACTOR!r} is a system actor the package declares")


def test_gmp_attested_by_may_not_be_a_system_id(tmp_path):
    def m(d):
        d.docs["evidence/refs.json"]["refs"][0]["attested_by"] = SYSTEM_ACTOR
    rep = run(make_gmp(tmp_path / "g", mutate=m, release=False))
    fails(by_id(rep)["P1-REF-01"], f"attested_by {SYSTEM_ACTOR!r} is a system account", "owner decision 5")
