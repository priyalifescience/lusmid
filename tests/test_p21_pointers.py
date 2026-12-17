"""P21: pointer checks P1-REF-01, P1-REF-02, P1-REF-03, lakehouse anchors P1-SNAP-01, external anchor P2-ANC-01,
and the R15-10a level cap. FICTIONAL data only."""
import json
import os

import pytest

from helpers_l2 import QA, RETRIEVED, csv_bytes, json_bytes, make_gmp, make_public, write_qms
from lusmid import registry
from lusmid.cli import validate
from lusmid.package import load

UUID = "5f1c2a3b-0d4e-4f60-8a7b-9c0d1e2f3a4b"


def by_id(rep):
    return {c["id"]: c for c in rep["checks"]}


def run(b, cid, qms=True, **kw):
    rep, _ = validate(b.root, quiet=True, qms_index=(b.qms_index if qms else None), **kw)
    return by_id(rep)[cid], rep


def msgs(c):
    return " | ".join(f["message"] for f in c.get("findings", []))


def assert_fails(c, rule):
    assert c["status"] == "fail", c
    assert rule in msgs(c), msgs(c)


def refs_list(d):
    return d.docs["evidence/refs.json"]["refs"]


def ref(d, rid):
    return next(p for p in refs_list(d) if p["ref_id"] == rid)


def qrow(d, rid):
    return next(r for r in d.qms if r["ref_id"] == rid)


def res(d, name):
    return next(r for r in d.desc["resources"] if r["name"] == name)


class Opts:
    def __init__(self, qms):
        self.qms_index, self.level, self.level_notes, self.level_cap = qms, 2, [], None
        self.verify_release = False


@pytest.fixture
def gmp(tmp_path):
    return make_gmp(tmp_path / "gmp")


@pytest.fixture
def pub(tmp_path):
    return make_public(tmp_path / "pub")


# ---- good packages ---------------------------------------------------------------------------------------

P21 = ("P1-REF-01", "P1-REF-02", "P1-REF-03", "P1-SNAP-01", "P2-ANC-01")


@pytest.mark.parametrize("verify", [False, True])
def test_good_gmp_passes_every_p21_check(gmp, verify):
    rep, _ = validate(gmp.root, quiet=True, qms_index=gmp.qms_index, verify_release=verify)
    for cid in P21:
        c = by_id(rep)[cid]
        assert c["status"] == "pass" and not c.get("findings"), c
    assert by_id(rep)["P1-SNAP-01"]["reason"].startswith("nothing to check")
    assert not any("R15-10a" in n for n in rep["level_notes"])
    assert all(p["status"] == "resolved" for p in rep["pointers"]), rep["pointers"]
    assert any("anchored (resolved)" in n for n in rep["level_notes"])


def test_good_public_passes_and_out_of_scope_checks_do_not_run(pub):
    rep, _ = validate(pub.root, quiet=True)
    c = by_id(rep)
    for cid in ("P1-REF-01", "P2-ANC-01"):
        assert c[cid]["status"] == "pass" and not c[cid].get("findings"), c[cid]
    for cid in ("P1-REF-02", "P1-REF-03", "P1-SNAP-01"):
        assert c[cid]["status"] == "not-run" and "public_reference" in c[cid]["reason"]
    assert [(p["ref_id"], p["status"]) for p in rep["pointers"]] == [("ref-pub-log-01", "format-only")]
    assert any("not resolved" in n and "ref-pub-log-01" in n for n in rep["level_notes"])
    assert any("anchored (format-only)" in n and "10.0000/" in n for n in rep["level_notes"])
    assert not any("R15-10a" in n for n in rep["level_notes"])


# ---- P1-REF-01 -------------------------------------------------------------------------------------------

def test_ref01_refs_json_missing(tmp_path):
    def m(d):
        del d.docs["evidence/refs.json"]
        d.desc["resources"] = [r for r in d.desc["resources"] if r["name"] != "refs"]
    c, _ = run(make_public(tmp_path / "p", mutate=m), "P1-REF-01")
    assert_fails(c, "R5-13")


@pytest.mark.parametrize("breaker, rule", [
    (lambda d: ref(d, "ref-cc-etl-01").pop("version"), "5.7"),
    (lambda d: ref(d, "ref-cc-etl-01").__setitem__("kind", "memo"), "5.7"),
    (lambda d: refs_list(d).append(dict(ref(d, "ref-cc-etl-01"))), "unique"),
    (lambda d: ref(d, "ref-sop-extract-01").pop("effective_from"), "5.7"),
    (lambda d: ref(d, "ref-cc-etl-01").__setitem__("attested_by", "QA lead"), "5.7"),
    (lambda d: ref(d, "ref-sop-extract-01").__setitem__("effective_to", "2025-01-01"), "5.7"),
])
def test_ref01_malformed_pointer_fails(tmp_path, breaker, rule):
    c, _ = run(make_gmp(tmp_path / "g", mutate=breaker, release=False), "P1-REF-01")
    assert_fails(c, rule)


@pytest.mark.parametrize("breaker", [
    lambda d: d.docs["provenance.json"]["transfer"].__setitem__("audit_trail_ref", "ref-xfer-at-99"),
    lambda d: d.docs["provenance.json"]["activities"][0]["sop_refs"].append("ref-sop-missing-01"),
    lambda d: d.docs["evidence/audit_trail_refs.json"]["systems"][0]["electronic_copy"].__setitem__("ref", "ref-x"),
    lambda d: res(d, "qc_results")["schema"].__setitem__("lusmid:systemOfRecord", {"ref_id": "ref-val-lims-99"}),
])
def test_ref01_unlisted_pointer_fails(tmp_path, breaker):
    c, _ = run(make_gmp(tmp_path / "g", mutate=breaker, release=False), "P1-REF-01")
    assert_fails(c, "R5-13")
    assert "not listed" in msgs(c)


def test_ref01_inline_hash_must_match_refs(tmp_path):
    def m(d):
        d.desc["lusmid"]["governance"]["data_risk"]["pointer"]["sha256"] = "0" * 64
    c, _ = run(make_gmp(tmp_path / "g", mutate=m, release=False), "P1-REF-01")
    assert_fails(c, "R5-13")
    assert "sha256" in msgs(c)


def test_ref01_public_attested_pointer_status(tmp_path):
    def m(d):
        refs_list(d)[0]["attested"] = True
    rep = validate(make_public(tmp_path / "p", mutate=m).root, quiet=True)[0]
    assert by_id(rep)["P1-REF-01"]["status"] == "pass"
    assert rep["pointers"][0]["status"] == "attested, not resolvable offline"


def _extra_test_plan(d):
    p = {"ref_id": "ref-tp-extra-01", "kind": "test_plan", "system": "eqms:QMS-01", "document_id": "TP-0099",
         "version": "1", "retrieved_at": RETRIEVED, "attested_by": QA}
    refs_list(d).append(p)  # listed, but no row in the QMS index: format-only


def test_ref01_unresolved_qms_evidence_caps_level(tmp_path):
    b = make_gmp(tmp_path / "g", mutate=_extra_test_plan, release=False)
    c, rep = run(b, "P1-REF-01")
    assert c["status"] == "pass" and not c.get("findings")  # not malformed: listed and reported (R15-10)
    notes = " | ".join(rep["level_notes"])
    assert "Level 2 (QMS evidence not resolved)" in notes and "R15-10a" in notes and "ref-tp-extra-01" in notes
    assert rep["level_confirmed"] <= 1
    assert {p["ref_id"]: p["status"] for p in rep["pointers"]}["ref-tp-extra-01"] == "format-only"
    o = Opts(b.qms_index)  # the cap itself, without the rest of the run
    assert registry.REGISTRY["P1-REF-01"].func(load(b.root), o) == []
    assert o.level_cap == 1 and any("R15-10a" in n for n in o.level_notes)


def test_ref01_cap_needs_cap_kind(tmp_path):
    def m(d):
        _extra_test_plan(d)
        refs_list(d)[-1]["kind"] = "verification_record"  # not in the R15-10a list: listed, not capped
    b = make_gmp(tmp_path / "g", mutate=m, release=False)
    o = Opts(b.qms_index)
    assert registry.REGISTRY["P1-REF-01"].func(load(b.root), o) == []
    assert o.level_cap is None and any("ref-tp-extra-01" in n for n in o.level_notes)


def test_ref01_without_index_caps_gmp(gmp):
    c, rep = run(gmp, "P1-REF-01", qms=False)
    assert c["status"] == "pass"
    assert any("R15-10a" in n and "no QMS index" in n for n in rep["level_notes"])
    assert rep["level_confirmed"] <= 1


def test_ref01_good_gmp_does_not_cap(gmp):
    o = Opts(gmp.qms_index)
    assert registry.REGISTRY["P1-REF-01"].func(load(gmp.root), o) == []
    assert o.level_cap is None and o.level_notes == []


# ---- P1-REF-02 -------------------------------------------------------------------------------------------

def test_ref02_not_run_without_index(gmp):
    c, _ = run(gmp, "P1-REF-02", qms=False)
    assert c["status"] == "not-run" and "--qms-index" in c["reason"]


def test_ref02_meta_missing(tmp_path):
    b = make_gmp(tmp_path / "g", mutate=lambda d: setattr(d, "meta", None), release=False)
    c, _ = run(b, "P1-REF-02")
    assert_fails(c, "R13-10a")


@pytest.mark.parametrize("breaker", [
    lambda d: d.meta.pop("exported_by"),
    lambda d: d.meta.pop("exported_at"),
    lambda d: d.meta.pop("source_system"),
    lambda d: d.meta.pop("export_interface_ref"),
    lambda d: d.meta["export_interface_ref"].__setitem__("kind", "sop"),
    lambda d: d.meta.__setitem__("exported_by", "qa.person"),
    lambda d: d.meta.__setitem__("exported_by", "S-ETL001"),  # the extraction service account (provenance)
])
def test_ref02_meta_incomplete_fails(tmp_path, breaker):
    c, _ = run(make_gmp(tmp_path / "g", mutate=breaker, release=False), "P1-REF-02")
    assert_fails(c, "R13-10a")


def test_ref02_bad_index_fails(gmp):
    with open(gmp.qms_index, "wb") as f:
        f.write(csv_bytes(["ref_id", "system"], [["ref-scope-01", "eqms:QMS-01"]]))
    c, _ = run(gmp, "P1-REF-02")
    assert_fails(c, "R13-10")


def test_ref02_unresolved_export_interface_caps(tmp_path):
    def m(d):
        d.qms = [r for r in d.qms if r["ref_id"] != "ref-qms-export-if-01"]
    c, rep = run(make_gmp(tmp_path / "g", mutate=m, release=False), "P1-REF-02")
    assert c["status"] == "pass"
    assert any("R15-10a" in n and "ref-qms-export-if-01" in n for n in rep["level_notes"])
    assert rep["level_confirmed"] <= 1


# ---- P1-REF-03 -------------------------------------------------------------------------------------------

def test_ref03_not_run_without_index(gmp):
    c, _ = run(gmp, "P1-REF-03", qms=False)
    assert c["status"] == "not-run" and "--qms-index" in c["reason"]


@pytest.mark.parametrize("breaker", [
    lambda d: ref(d, "ref-sop-extract-01").__setitem__("effective_from", "2026-12-09"),  # pointer period
    lambda d: ref(d, "ref-sop-extract-01").__setitem__("effective_to", "2026-06-30"),
    lambda d: qrow(d, "ref-sop-extract-01").update(effective_from="2026-12-09"),  # index period
    lambda d: qrow(d, "ref-sop-extract-01").update(status="superseded", effective_to="2026-06-30"),
    lambda d: qrow(d, "ref-sop-extract-01").update(status="obsolete", effective_to=""),
    lambda d: qrow(d, "ref-sop-extract-01").update(status="draft"),
    lambda d: qrow(d, "ref-sop-extract-01").update(version="1"),
    lambda d: setattr(d, "qms", [r for r in d.qms if r["ref_id"] != "ref-sop-extract-01"]),
    lambda d: d.docs["provenance.json"]["activities"][1].__setitem__("sop_refs", ["ref-cc-etl-01"]),
    lambda d: d.docs["provenance.json"]["activities"][1].__setitem__("sop_refs", ["ref-sop-none-01"]),
])
def test_ref03_rule_fails(tmp_path, breaker):
    c, _ = run(make_gmp(tmp_path / "g", mutate=breaker, release=False), "P1-REF-03")
    assert c["status"] == "fail", c
    assert "P1-REF-03" in msgs(c) or "R5-13" in msgs(c) or "R13-10" in msgs(c), msgs(c)


def test_ref03_superseded_later_still_passes(tmp_path):
    def m(d):  # in force when the activities started, superseded afterwards
        qrow(d, "ref-sop-extract-01").update(status="superseded", effective_to="2026-12-08")
    c, _ = run(make_gmp(tmp_path / "g", mutate=m, release=False), "P1-REF-03")
    assert c["status"] == "pass" and not c.get("findings"), c


def test_ref03_nothing_to_check_without_cited_documents(tmp_path):
    def m(d):
        for a in d.docs["provenance.json"]["activities"]:
            a.pop("sop_refs", None)
    # P28: the other documents an activity cites (change_control_ref, validated_state_ref) are still checked
    c, _ = run(make_gmp(tmp_path / "g", mutate=m, release=False), "P1-REF-03")
    assert c["status"] == "pass" and not c.get("findings") and "nothing to check" not in (c.get("reason") or "")

    def strip(x):  # every pointer key (*_ref, *_refs, ref_id objects) anywhere in the activities
        if isinstance(x, dict):
            for k in [k for k in x if k.endswith(("_ref", "_refs")) or k in ("ref", "refs", "ref_id")]:
                x.pop(k)
            for v in x.values():
                strip(v)
        elif isinstance(x, list):
            for v in x:
                strip(v)

    def m2(d):
        m(d)
        strip(d.docs["provenance.json"]["activities"])
    c, _ = run(make_gmp(tmp_path / "h", mutate=m2, release=False), "P1-REF-03")
    assert c["status"] == "pass" and "nothing to check" in c["reason"]


# ---- P1-SNAP-01 ------------------------------------------------------------------------------------------

def _iceberg(d, snap="7340001", anchor_snap="7340001", sampling=None, with_meta=True, **anchor):
    a = {"resource": "process_timeseries", "format": "iceberg", "table_uuid": UUID, "snapshot_id": anchor_snap,
         "catalog": "fictional-glue:plant_data", "retrieved_at": "2026-12-08T08:15:00+00:00"}
    a.update(anchor)
    if sampling is not None:
        a["sampling"] = sampling
    d.desc["lusmid"]["lakehouse_anchors"] = [a]
    if with_meta:
        rel = "lakehouse/process_timeseries/metadata/00003.metadata.json"
        d.files[rel] = json_bytes({"format-version": 2, "table-uuid": UUID, "current-snapshot-id": int(snap),
                                   "snapshots": [{"snapshot-id": int(snap), "timestamp-ms": 1796716800000}]})
        d.desc["resources"].append({"name": "ts_iceberg_metadata", "path": rel, "lusmid:role": "evidence",
                                    "mediatype": "application/json",
                                    "description": "Iceberg table metadata of the fictional historian table"})


def test_snap01_iceberg_anchor_resolves_locally(tmp_path):
    c, rep = run(make_gmp(tmp_path / "g", mutate=_iceberg, release=False), "P1-SNAP-01")
    assert c["status"] == "pass" and not c.get("findings"), c
    assert rep["options"]["sampling"] == {"method": "none", "fraction": 1.0}


def test_snap01_declared_sampling_is_reported(tmp_path):
    m = lambda d: _iceberg(d, sampling={"method": "bernoulli", "fraction": 0.1})  # noqa: E731
    c, rep = run(make_gmp(tmp_path / "g", mutate=m, release=False), "P1-SNAP-01")
    assert c["status"] == "pass", c
    assert rep["options"]["sampling"] == {"resource": "process_timeseries", "method": "bernoulli", "fraction": 0.1}


def test_snap01_delta_anchor_resolves_locally(tmp_path):
    def m(d):
        d.desc["lusmid"]["lakehouse_anchors"] = [
            {"resource": "process_timeseries", "format": "delta", "table_uuid": UUID, "version": "1",
             "catalog": "fictional-unity:plant.hist", "retrieved_at": "2026-12-08T08:15:00+00:00"}]
        for v, lines in ((0, [{"protocol": {"minReaderVersion": 1}}, {"metaData": {"id": UUID}}]),
                         (1, [{"add": {"path": "part-0001.parquet"}}])):
            rel = f"lakehouse/hist/_delta_log/{v:020d}.json"
            d.files[rel] = "".join(json.dumps(x) + "\n" for x in lines).encode()
            d.desc["resources"].append({"name": f"delta_log_{v}", "path": rel, "lusmid:role": "evidence",
                                        "mediatype": "application/json", "description": "Delta log (fictional)"})
    b = make_gmp(tmp_path / "g", mutate=m, release=False)
    c, _ = run(b, "P1-SNAP-01")
    assert c["status"] == "pass", c


@pytest.mark.parametrize("mut, rule", [
    (lambda d: _iceberg(d, anchor_snap="9999"), "R5-35"),                         # snapshot not in the table
    (lambda d: _iceberg(d, resource="no_such_table"), "R5-35"),
    (lambda d: _iceberg(d, format="hudi"), "R5-35"),
    (lambda d: _iceberg(d, catalog="https://svc:secret@lake.example.org/cat"), "R5-35"),
    (lambda d: _iceberg(d, retrieved_at="2026-12-08T08:15:00"), "R5-35"),
    (lambda d: _iceberg(d, anchor_snap=""), "R5-35"),
    (lambda d: _iceberg(d, sampling={"method": "bernoulli"}), "R5-36"),            # no fraction
    (lambda d: _iceberg(d, sampling={"fraction": 0.2}), "R5-36"),                  # no method
    (lambda d: _iceberg(d, sampling={"method": "bernoulli", "fraction": 1.5}), "R5-36"),
])
def test_snap01_rule_fails(tmp_path, mut, rule):
    c, _ = run(make_gmp(tmp_path / "g", mutate=mut, release=False), "P1-SNAP-01")
    assert_fails(c, rule)


def test_snap01_not_run_when_anchor_cannot_be_resolved_offline(tmp_path):
    m = lambda d: _iceberg(d, with_meta=False)  # noqa: E731
    c, _ = run(make_gmp(tmp_path / "g", mutate=m, release=False), "P1-SNAP-01")
    assert c["status"] == "not-run" and "offline" in c["reason"]


# ---- P2-ANC-01 -------------------------------------------------------------------------------------------

def test_anc01_gmp_without_index_is_format_only(gmp):
    c, rep = run(gmp, "P2-ANC-01", qms=False, verify_release=True)
    assert c["status"] == "pass"
    assert any("anchored (format-only)" in n for n in rep["level_notes"])


def test_anc01_unreleased_gmp(tmp_path):
    b = make_gmp(tmp_path / "g", release=False)
    c, rep = run(b, "P2-ANC-01")
    assert c["status"] == "advisory" and "R5-38" in msgs(c)
    assert any("unanchored" in n for n in rep["level_notes"])
    c, _ = run(b, "P2-ANC-01", verify_release=True)
    assert_fails(c, "R5-38")


def _edit_release(field, value):
    def after(b):
        p = os.path.join(b.root, "release_ref.json")
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        d["pointer"][field] = value
        with open(p, "wb") as f:
            f.write(json_bytes(d))
    return after


@pytest.mark.parametrize("after", [_edit_release("bound_sha256", "0" * 64), _edit_release("kind", "approval")])
def test_anc01_release_pointer_not_bound_fails_in_release_run(tmp_path, after):
    b = make_gmp(tmp_path / "g", after=after)
    c, _ = run(b, "P2-ANC-01", verify_release=True)
    assert_fails(c, "R5-38")


def test_anc01_unresolved_release_pointer_is_format_only(tmp_path):
    def after(b):
        rows = [r for r in b.draft.qms if r["ref_id"] != "ref-release-01"]
        write_qms(b.qms_index, rows)
    c, rep = run(make_gmp(tmp_path / "g", after=after), "P2-ANC-01", verify_release=True)
    assert c["status"] == "pass"
    assert any("anchored (format-only)" in n and "not resolved" in n for n in rep["level_notes"])


def test_anc01_gmp_detached_signature(tmp_path):
    def m(d):
        d.desc["lusmid"]["external_anchor"] = {"kind": "detached_signature", "signature_path": "package.sig"}

    def after(b):
        with open(os.path.join(b.root, "package.sig"), "wb") as f:
            f.write(b"fictional detached signature\n")
    c, rep = run(make_gmp(tmp_path / "g", mutate=m, after=after, release=False), "P2-ANC-01", verify_release=True)
    assert c["status"] == "pass"
    assert any("detached signature" in n for n in rep["level_notes"])


def test_anc01_public_unanchored_is_advisory(tmp_path):
    b = make_public(tmp_path / "p", mutate=lambda d: d.desc["lusmid"].pop("external_anchor"))
    c, _ = run(b, "P2-ANC-01")
    assert c["status"] == "advisory" and "R5-38" in msgs(c)
    c, _ = run(b, "P2-ANC-01", verify_release=True)
    assert c["status"] == "advisory"


def test_anc01_live_copy_has_nothing_to_check(tmp_path):
    b = make_public(tmp_path / "p", mutate=lambda d: d.desc["lusmid"].__setitem__("frozen", False))
    c, _ = run(b, "P2-ANC-01")
    assert c["status"] == "pass" and "not frozen" in c["reason"]
