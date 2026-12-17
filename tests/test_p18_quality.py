"""P18: Level 2 quality checks P1-QUA-01 and P1-QUA-02 (spec 4.5, clause 10, R10-01, R10-02). FICTIONAL data only.
Each rule of each 4.5 row has a mutated copy that fails with a message naming the rule."""
import pytest

from helpers_l2 import make_gmp, make_public
from lusmid.cli import validate


def result(b, cid):
    rep, _ = validate(b.root, quiet=True, qms_index=b.qms_index)
    return {c["id"]: c for c in rep["checks"]}[cid]


def msgs(c):
    return [f["message"] for f in c.get("findings", [])]


def fails(b, cid, *needles):
    c = result(b, cid)
    assert c["status"] == "fail", c
    assert any(all(n in m for n in needles) for m in msgs(c)), msgs(c)
    return c


def passes(b, cid):
    c = result(b, cid)
    assert c["status"] == "pass" and not c.get("findings"), c
    return c


def claims(d):
    return d.docs["quality.json"]["claims"]


def claim(d, cid):
    return next(c for c in claims(d) if c["id"] == cid)


def field(d, table, name):
    r = next(r for r in d.desc["resources"] if r["name"] == table)
    return next(f for f in r["schema"]["fields"] if f["name"] == name)


def pub(tmp_path, fn=None, name="p"):
    return make_public(tmp_path / name, mutate=fn) if fn else make_public(tmp_path / name)


def gmp(tmp_path, fn=None, name="g"):
    return make_gmp(tmp_path / name, mutate=fn, release=False) if fn else make_gmp(tmp_path / name)


def set_claim(cid, **kw):
    def m(d):
        claim(d, cid).update(kw)
    return m


# ---- good packages ----------------------------------------------------------------------------------------

@pytest.mark.parametrize("maker", [pub, gmp])
def test_good_packages_pass(tmp_path, maker):
    b = maker(tmp_path)
    passes(b, "P1-QUA-01")
    passes(b, "P1-QUA-02")


# ---- P1-QUA-01 (R10-01) -----------------------------------------------------------------------------------

def test_qua01_missing_file(tmp_path):
    def m(d):
        del d.docs["quality.json"]
        d.desc["resources"] = [r for r in d.desc["resources"] if r.get("path") != "quality.json"]
    b = pub(tmp_path, m)
    fails(b, "P1-QUA-01", "quality.json not found", "R10-01")
    fails(b, "P1-QUA-02", "quality.json not found", "R10-02")


@pytest.mark.parametrize("key", ["id", "dimension", "scope", "measure", "method_ref", "result", "target",
                                 "evidence", "checked_at", "checked_by_role"])
def test_qua01_required_field_missing(tmp_path, key):
    fails(pub(tmp_path, lambda d: claim(d, "q-pub-01").pop(key)), "P1-QUA-01", key, "R10-01")


def test_qua01_dimension_not_dqf(tmp_path):
    fails(pub(tmp_path, set_claim("q-pub-01", dimension="validity")), "P1-QUA-01", "dimension", "R10-01")


def test_qua01_checked_at_without_offset(tmp_path):
    fails(pub(tmp_path, set_claim("q-pub-01", checked_at="2026-12-08 16:00")), "P1-QUA-01", "checked_at", "R10-01")


def test_qua01_recomputed_claim_needs_tolerance_and_tool(tmp_path):
    fails(pub(tmp_path, lambda d: claim(d, "q-pub-01").pop("tolerance"), "a"), "P1-QUA-01", "tolerance", "R10-01")
    fails(pub(tmp_path, lambda d: claim(d, "q-pub-01").pop("tool"), "b"), "P1-QUA-01", "tool", "R10-01")
    fails(pub(tmp_path, lambda d: claim(d, "q-pub-01").pop("tool_version"), "c"), "P1-QUA-01", "tool_version",
          "R10-01")


def test_qua01_duplicate_id(tmp_path):
    fails(pub(tmp_path, set_claim("q-pub-02", id="q-pub-01")), "P1-QUA-01", "not unique", "R10-01")


@pytest.mark.parametrize("k,v", [("result", None), ("target", ""), ("target", None)])
def test_qua01_empty_result_or_target(tmp_path, k, v):
    def m(d):
        c = claim(d, "q-pub-01")
        c[k] = v
        c["method_ref"] = "site-rule:QR-7"  # not recomputed, so the schema does not force a number
    fails(pub(tmp_path, m), "P1-QUA-01", f"{k} is empty", "R10-01")


def test_qua01_sub_dimension_under_wrong_dimension(tmp_path):
    fails(pub(tmp_path, set_claim("q-pub-02", dimension="reliability")), "P1-QUA-01",
          "'uniqueness' belongs to dimension 'coherence'", "R10-01")


def test_qua01_scope_table_unknown(tmp_path):
    fails(pub(tmp_path, set_claim("q-pub-01", scope={"table": "imports", "field": "row_id"})), "P1-QUA-01",
          "scope.table 'imports'", "R10-01")


def test_qua01_scope_field_unknown(tmp_path):
    fails(pub(tmp_path, set_claim("q-pub-01", scope={"table": "exports", "field": "weight"})), "P1-QUA-01",
          "scope.field 'weight'", "R10-01")


def test_qua01_scope_empty(tmp_path):
    fails(pub(tmp_path, set_claim("q-pub-01", scope={})), "P1-QUA-01", "scope", "R10-01")


def test_qua01_evidence_not_a_path_or_pointer(tmp_path):
    fails(pub(tmp_path, set_claim("q-pub-01", evidence="checked by hand last week")), "P1-QUA-01",
          "not a path or pointer", "R10-01")
    fails(pub(tmp_path, set_claim("q-pub-01", evidence="evidence/missing.json"), "b"), "P1-QUA-01",
          "not a path or pointer", "R10-01")


@pytest.mark.parametrize("ev", ["ref-pub-log-01", "provenance.json", "exclusions.csv#row-2",
                                "https://example.org/lusmid-tests/qc-log", "conformance_report.json"])
def test_qua01_evidence_forms_accepted(tmp_path, ev):
    passes(pub(tmp_path, set_claim("q-pub-01", evidence=ev)), "P1-QUA-01")


def test_qua01_other_method_claim_is_validated(tmp_path):
    def m(d):
        claims(d).append({"id": "q-pub-09", "dimension": "timeliness", "sub_dimension": "currency",
                          "scope": {"table": "exports"}, "measure": "months since the reference period",
                          "method_ref": "site-rule:TIMELY-1", "result": 9, "target": "<= 12",
                          "evidence": "provenance.json", "checked_at": "2026-12-08T16:00:00+00:00",
                          "checked_by_role": "data_engineer"})
    b = pub(tmp_path, m)
    passes(b, "P1-QUA-01")
    passes(b, "P1-QUA-02")


# ---- P1-QUA-02 (R10-02) -----------------------------------------------------------------------------------

@pytest.mark.parametrize("cid,measure", [("q-pub-01", "completeness"), ("q-pub-02", "uniqueness"),
                                         ("q-pub-03", "type_conformance"), ("q-pub-04", "code_validity")])
def test_qua02_declared_result_differs(tmp_path, cid, measure):
    fails(pub(tmp_path, set_claim(cid, result=0.9)), "P1-QUA-02", cid, measure, "recomputed 1.0000", "R10-02")


@pytest.mark.parametrize("cid", ["q-qc-01", "q-qc-02", "q-qc-03", "q-qc-04"])
def test_qua02_gmp_declared_result_differs(tmp_path, cid):
    fails(gmp(tmp_path, set_claim(cid, result=0.5)), "P1-QUA-02", cid, "recomputed 1.0000", "R10-02")


def test_qua02_sparse_completeness(tmp_path):
    fails(gmp(tmp_path, set_claim("q-qc-05", result=1.0)), "P1-QUA-02", "q-qc-05", "recomputed 0.1429", "R10-02")


def test_qua02_within_tolerance(tmp_path):
    passes(pub(tmp_path, set_claim("q-pub-01", result=0.9996)), "P1-QUA-02")
    fails(pub(tmp_path, set_claim("q-pub-01", result=0.9994), "b"), "P1-QUA-02", "tolerance 0.0005", "R10-02")
    passes(pub(tmp_path, set_claim("q-pub-01", result=0.9, tolerance=0.2), "c"), "P1-QUA-02")


def _edit_value(d, old, new):
    d.files["data/exports.csv"] = d.files["data/exports.csv"].replace(old, new, 1)


def test_qua02_recomputes_completeness_from_data(tmp_path):
    fails(pub(tmp_path, lambda d: _edit_value(d, b",1250.5,", b",,")), "P1-QUA-02", "q-pub-01",
          "recomputed 0.8333", "R10-02")


def test_qua02_recomputes_uniqueness_from_data(tmp_path):
    fails(pub(tmp_path, lambda d: _edit_value(d, b"EXP-0002", b"EXP-0001")), "P1-QUA-02", "q-pub-02",
          "recomputed 0.8333", "R10-02")


def test_qua02_recomputes_type_conformance_from_data(tmp_path):
    fails(pub(tmp_path, lambda d: _edit_value(d, b",830.0,", b",n/a,")), "P1-QUA-02", "q-pub-03",
          "recomputed 0.8333", "R10-02")
    fails(pub(tmp_path, lambda d: _edit_value(d, b",830.0,", b",\"830,0\","), "b"), "P1-QUA-02", "q-pub-03",
          "recomputed 0.8333", "R10-02")


def test_qua02_recomputes_code_validity_from_categories(tmp_path):
    fails(pub(tmp_path, lambda d: _edit_value(d, b",XB,", b",XC,")), "P1-QUA-02", "q-pub-04",
          "recomputed 0.8333", "R10-02")


def test_qua02_code_list_from_enum(tmp_path):
    def m(d):
        f = field(d, "exports", "destination_code")
        f.pop("categories")
        f["constraints"] = {"enum": ["XA"]}
        claim(d, "q-pub-04")["result"] = 0.5
    passes(pub(tmp_path, m), "P1-QUA-02")


def test_qua02_code_list_from_vocabulary_file(tmp_path):
    # qc_results.review_status: lusmid:vocabulary codelists/review_status.csv; a non-final code still counts
    def m(d):
        d.files["data/qc_results.csv"] = d.files["data/qc_results.csv"].replace(b",approved,", b",pending,", 1)
    fails(gmp(tmp_path, m), "P1-QUA-02", "q-qc-04", "recomputed 0.8571", "R10-02")


def test_qua02_code_list_from_foreign_key(tmp_path):
    def m(d):
        field(d, "qc_results", "review_status").pop("lusmid:vocabulary")
    passes(gmp(tmp_path, m), "P1-QUA-02")


def test_qua02_no_code_list(tmp_path):
    def m(d):
        field(d, "qc_results", "review_status").pop("lusmid:vocabulary")
        for r in d.desc["resources"]:
            if r["name"] == "qc_results":
                r["schema"].pop("foreignKeys")
    fails(gmp(tmp_path, m), "P1-QUA-02", "q-qc-04", "no code list", "R10-02")


def test_qua02_unknown_measure(tmp_path):
    fails(pub(tmp_path, set_claim("q-pub-01", method_ref="lusmid-validate:accuracy")), "P1-QUA-02",
          "names no recomputable measure", "R10-02")


def test_qua02_scope_not_recomputable(tmp_path):
    # P28F-5: a subgroup or split scope cannot be recomputed and fails; an unknown field fails
    fails(pub(tmp_path, set_claim("q-pub-01", scope={"table": "exports", "subgroup": "XA only"})), "P1-QUA-02",
          "cannot recompute", "subgroup", "R10-02")
    fails(pub(tmp_path, set_claim("q-pub-01", scope={"table": "exports", "field": "weight"}), "b"), "P1-QUA-02",
          "cannot recompute", "R10-02")


def test_qua02_result_not_a_number(tmp_path):
    fails(pub(tmp_path, set_claim("q-pub-01", result="high")), "P1-QUA-02", "not a number", "R10-02")


def test_qua02_nothing_to_recompute(tmp_path):
    def m(d):
        for c in claims(d):
            c.update(measure="share of records checked by a second person", sub_dimension="accuracy",
                     dimension="reliability", method_ref="site-rule:QR-" + c["id"][-2:])
    c = passes(pub(tmp_path, m), "P1-QUA-02")
    assert "nothing to check" in c.get("reason", "")


def test_qua02_scope_table_by_path(tmp_path):
    passes(pub(tmp_path, set_claim("q-pub-01", scope={"table": "data/exports.csv", "field": "value_eur_thousand"})),
           "P1-QUA-02")
