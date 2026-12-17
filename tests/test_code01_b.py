"""CODE01-B: the validator matches the 0.1 draft text for Level 3 and module C (items CC-17 to CC-29, CC-36, CC-37).
One section per item; the item ID is in each section title. FICTIONAL data only: every package is built by
tests/helpers_l3.py, every package set by tests/helpers_l3c.py."""
import io
import json
import os

import pytest

from helpers_l2 import csv_bytes
from helpers_l3 import MODEL_ID, MODEL_VERSION, hitl_parquet, hitl_rows, make_l3
from helpers_l3c import DEV_IDS, TEST_ACCESS_IDS, make_set
from helpers_l3c_p44 import DATA, SPLITS, custody, dev_ids, dev_refs, read_csv, rebind, row_of
from helpers_l3c_p44 import run as run_c
from helpers_l3c_p44 import sealed_ids, write_csv
from helpers_l3c_p45 import edit_csv_file, plan, predictions, set_log, set_plan, set_predictions, usage_row
from lusmid import cli, level3, level3c
from lusmid.cli import validate
from lusmid.package import load
from lusmid.report import LEVEL3_NO_C, LEVEL3_SET_MEMBER, LEVEL_CHECKS
from lusmid.scoping import ROLE_SCOPE

IU = "evidence/intended_use.json"
RULES = ("P3-INT-03", "P3-INT-04", "P3-INT-05")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ---- helpers ------------------------------------------------------------------------------------------------------

def checks(b, **kw):
    rep, _ = validate(b.root, quiet=True, qms_index=b.qms_index, **kw)
    return rep, {c["id"]: c for c in rep["checks"]}


def msgs(c):
    """Finding messages of a report check (dict) or a CheckResult."""
    if isinstance(c, dict):
        return [f["message"] for f in c.get("findings", [])]
    return [f.message for f in c.findings]


def comp(family, cls, role="decision"):
    c = {"model_family": family, "model_class": cls}
    return c if role is None else dict(c, role=role)


def iu_set(**kw):
    return lambda d: d.docs[IU].update(kw)


def hitl_off(d):
    d.docs[IU]["human_in_the_loop"]["declared"] = False


def use(tmp_path, comps, criticality="non_critical", hitl=True, extra=None):
    """{check id: status} and the checks of a package whose intended use declares `comps`."""
    def mut(d):
        d.docs[IU]["model_components"] = [dict(c) if isinstance(c, dict) else c for c in comps]
        if not hitl:
            hitl_off(d)
        if extra:
            extra(d)
    _, by = checks(make_l3(tmp_path / "pkg", criticality=criticality, mutate=mut))
    return by


@pytest.fixture(scope="module")
def good(tmp_path_factory):
    return make_set(tmp_path_factory.mktemp("code01b") / "set")


@pytest.fixture(scope="module")
def custody_run(good):
    return good.validate()


@pytest.fixture
def variant(tmp_path):
    n = [0]

    def make(**kw):
        n[0] += 1
        return make_set(tmp_path / f"set{n[0]}", **kw)
    return make


# ---- CC-17: P3-INT-01 is never n/a (R4-11, R4-16) -------------------------------------------------------------------

@pytest.mark.parametrize("criticality", ["critical", "non_critical"])
def test_cc17_int01_is_never_not_applicable(tmp_path, criticality):
    na = {"item": "P3-INT-01", "justification": "fictional", "decided_by": "U-6RB31N",
          "decided_at": "2026-12-08T09:00:00+00:00"}
    _, by = checks(make_l3(tmp_path / "pkg", criticality=criticality,
                           mutate=lambda d: d.desc["lusmid"].update(not_applicable=[na])))
    assert by["P3-INT-01"]["status"] == "fail" and "R4-11" in msgs(by["P3-INT-01"])[0]


# ---- CC-18: content of hitl_log.parquet and predictions.parquet (R6-38, R6-47) --------------------------------------

def _parquet(cols):
    import pyarrow as pa
    import pyarrow.parquet as pq
    buf = io.BytesIO()
    pq.write_table(pa.table({k: pa.array(v, type=t) for k, (v, t) in cols.items()}), buf, compression="NONE")
    return buf.getvalue()


def _hitl_cols(**change):
    import pyarrow as pa
    rows = hitl_rows()
    cols = {k: ([r[k] for r in rows], pa.string()) for k in rows[0]}
    cols.update(change)
    return {k: v for k, v in cols.items() if v is not None}


def _hit01(tmp_path, data):
    _, by = checks(make_l3(tmp_path / "pkg", mutate=lambda d: d.files.__setitem__("evidence/hitl_log.parquet", data)))
    return by["P3-HIT-01"]


def test_cc18_empty_hitl_log_fails(tmp_path):
    c = _hit01(tmp_path, hitl_parquet([]))
    assert c["status"] == "fail" and any("has no rows" in m and "R6-38" in m for m in msgs(c)), msgs(c)


def test_cc18_hitl_log_missing_column_and_wrong_types_fail(tmp_path):
    import pyarrow as pa
    c = _hit01(tmp_path / "a", _parquet(_hitl_cols(reviewer=None)))
    assert c["status"] == "fail" and any("reviewer" in m for m in msgs(c)), msgs(c)
    c = _hit01(tmp_path / "b", _parquet(_hitl_cols(reviewer=([1] * 6, pa.int64()))))
    assert any("column reviewer is int64, not text" in m for m in msgs(c)), msgs(c)
    import datetime as dt
    naive = [dt.datetime(2026, 11, i + 1) for i in range(6)]
    c = _hit01(tmp_path / "c", _parquet(_hitl_cols(decided_at=(naive, pa.timestamp("us")))))
    assert any("without a time zone" in m for m in msgs(c)), msgs(c)


def test_cc18_hitl_log_typed_timestamps_and_no_change_pass(tmp_path):
    import datetime as dt

    import pyarrow as pa
    aware = [dt.datetime(2026, 11, i + 1, tzinfo=dt.timezone.utc) for i in range(6)]
    c = _hit01(tmp_path, _parquet(_hitl_cols(decided_at=(aware, pa.timestamp("us", tz="UTC")),
                                             human_change=([None] * 6, pa.null()))))
    assert c["status"] == "pass", msgs(c)


def test_cc18_predictions_empty_or_wrong_type_fail(variant):
    res, _ = run_c(variant(mutate_test=lambda s: set_predictions(s, [])), "P3C-PRD-01")
    assert res.status == "fail" and any("has no rows" in m and "R6-47" in m for m in msgs(res)), msgs(res)

    def text_confidence(s):
        import pyarrow as pa
        rows = predictions(s)
        cols = {k: ([r[k] for r in rows], pa.float64() if isinstance(rows[0][k], float) else pa.string())
                for k in rows[0]}
        cols["confidence"] = ([str(v) for v in cols["confidence"][0]], pa.string())
        s.test.files[level3c.PREDICTIONS] = _parquet(cols)
    res, _ = run_c(variant(mutate_test=text_confidence), "P3C-PRD-01")
    assert res.status == "fail" and any("column confidence is string, not a number" in m for m in msgs(res)), msgs(res)


# ---- CC-19: the Croissant view declares the splits (R5-20c) ----------------------------------------------------------

def _croissant(root):
    with open(os.path.join(root, "croissant.json"), encoding="utf-8") as f:
        return json.load(f)


def test_cc19_the_view_declares_the_splits(tmp_path):
    b = make_l3(tmp_path / "pkg")
    d = _croissant(b.root)
    assert [x["contentUrl"] for x in d["distribution"]].count("evidence/splits.csv") == 1
    rs = {x["@id"]: x for x in d["recordSet"]}
    assert rs["splits"]["dataType"] == "cr:Split"
    assert {x["splits/name"]: x["splits/url"] for x in rs["splits"]["data"]} == {
        "train": "cr:TrainingSplit", "tune": "cr:ValidationSplit", "test": "cr:TestSplit"}
    fields = {f["name"]: f for f in rs["split_assignment"]["field"]}
    assert {"record_id", "split"} <= set(fields)
    assert fields["split"]["references"] == {"field": {"@id": "splits/name"}}
    _, by = checks(b)
    assert by["P1-CRS-01"]["status"] == "pass" and by["P1-VIEW-01"]["status"] == "pass"


@pytest.mark.parametrize("drop,text", [("splits", "no 'splits' RecordSet"),
                                       ("split_assignment", "no 'split_assignment' RecordSet")])
def test_cc19_a_view_without_the_splits_fails_at_level_3_only(tmp_path, drop, text):
    b = make_l3(tmp_path / "pkg")
    d = _croissant(b.root)
    d["recordSet"] = [x for x in d["recordSet"] if x["@id"] != drop]
    with open(os.path.join(b.root, "croissant.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(d, f, indent=2)
    _, by = checks(b)
    assert by["P1-CRS-01"]["status"] == "fail"
    assert any(text in m and "R5-20c" in m for m in msgs(by["P1-CRS-01"])), msgs(by["P1-CRS-01"])
    _, by = checks(b, level="2")
    assert not any("R5-20c" in m for m in msgs(by["P1-CRS-01"]))


# ---- CC-20: model rules (R6-25 to R6-25e, R6-37a, Annex G) -----------------------------------------------------------

STATIC = comp("ml_classical", "static_deterministic")
LLM_ASSIST = comp("generative_llm", "generative", "assist")
BRR = [comp("rule_based", "static_deterministic"), comp("ml_classical", "static_deterministic", "assist"), LLM_ASSIST]


def _scope_ref(d):
    d.docs[IU]["annex22_scope_ref"] = "ref-qa-scope-01"


# every row of Annex G.5: (components, criticality, HITL, extra, statuses of P3-INT-03, -04, -05)
G5 = {
    "vision_static": ([comp("deep_learning_vision", "static_deterministic")], "critical", True, None,
                      ("pass", "pass", "pass")),
    "generative_decision_with_pointer": ([comp("generative_llm", "generative")], "critical", True, _scope_ref,
                                         ("fail", "pass", "pass")),
    "generative_no_role": ([comp("generative_llm", "generative", None)], "critical", True, None,
                           ("fail", "pass", "fail")),
    "batch_record_review": (BRR, "critical", True, None, ("pass", "pass", "pass")),
    "batch_record_review_no_hitl": (BRR, "critical", False, None, ("fail", "fail", "pass")),
    "supplier_data": ([STATIC, LLM_ASSIST], "critical", True, None, ("pass", "pass", "pass")),
    "generative_assist_no_hitl": ([LLM_ASSIST], "non_critical", False, None, ("pass", "fail", "pass")),
    "generative_llm_declared_static": ([comp("generative_llm", "static_deterministic")], "non_critical", True, None,
                                       ("pass", "pass", "fail")),
    "online_learning_no_hitl": ([comp("online_learning", "dynamic")], "non_critical", False, None,
                                ("pass", "warn", "pass")),
}


@pytest.mark.parametrize("row", list(G5))
def test_cc20_annex_g5_rows(tmp_path, row):
    comps, crit, hitl, extra, want = G5[row]
    by = use(tmp_path, comps, crit, hitl, extra)
    assert tuple(by[c]["status"] for c in RULES) == want, {c: msgs(by[c]) for c in RULES}


def test_cc20_annex_g5_missing_criticality_is_critical(tmp_path):
    by = use(tmp_path, [comp("probabilistic_bayesian", "probabilistic")], extra=lambda d: d.docs[IU].pop("criticality"))
    assert by["P3-INT-01"]["status"] == "fail" and by["P3-INT-03"]["status"] == "fail"
    assert "cannot be read" in msgs(by["P3-INT-03"])[0] and "R6-25b" in msgs(by["P3-INT-03"])[0]


def test_cc20_dynamic_assist_in_a_critical_use_needs_hitl(tmp_path):
    """Annex E.6 item 25: E, not W, for a dynamic assist component in a critical use."""
    comps = [STATIC, comp("online_learning", "dynamic", "assist")]
    by = use(tmp_path / "with", comps, "critical")
    assert [by[c]["status"] for c in RULES] == ["pass"] * 3
    by = use(tmp_path / "without", comps, "critical", hitl=False)
    assert by["P3-INT-03"]["status"] == by["P3-INT-04"]["status"] == "fail"


def test_cc20_int03_fail_safe_defaults(tmp_path):
    """R6-25b: an invalid class or role is read the strict way; a missing file or empty list is one non-static
    decision component of a critical use."""
    cases = {
        "class": [comp("ml_classical", "frozen")], "no_class": [{"model_family": "ml_classical", "role": "decision"}],
        "role": [comp("ml_classical", "dynamic", "helper")], "not_object": ["ml_classical"], "empty": []}
    for name, comps in cases.items():
        by = use(tmp_path / name, comps, "critical")
        assert by["P3-INT-03"]["status"] == "fail", name
        assert by["P3-INT-05"]["status"] == "fail", name
    _, by = checks(make_l3(tmp_path / "missing", mutate=lambda d: d.docs.pop(IU)))
    assert by["P3-INT-03"]["status"] == "fail" and by["P3-INT-05"]["status"] == "fail"
    by = use(tmp_path / "empty_non_critical", [], "non_critical")
    assert by["P3-INT-01"]["status"] == by["P3-INT-03"]["status"] == by["P3-INT-05"]["status"] == "fail"


def test_cc20_int03_names_component_baseline_and_draft(tmp_path):
    by = use(tmp_path, [STATIC, comp("deep_learning_vision", "probabilistic")], "critical")
    m = msgs(by["P3-INT-03"])
    assert len(m) == 1 and "component 2 {deep_learning_vision, probabilistic, decision}" in m[0]
    assert "xw-2026.12-a22draft2025-07" in m[0] and "should not be used in critical GMP applications" in m[0]


@pytest.mark.parametrize("change,text", [
    (lambda h: h.update(description=" "), "description is empty"),
    (lambda h: h.pop("operator_monitoring_ref"), "operator_monitoring_ref is empty"),
    (lambda h: h.update(operator_monitoring_ref="ref-none-99"), "not a pointer listed"),
])
def test_cc20_int04_needs_description_and_listed_pointer(tmp_path, change, text):
    by = use(tmp_path, [LLM_ASSIST], extra=lambda d: change(d.docs[IU]["human_in_the_loop"]))
    assert by["P3-INT-04"]["status"] == "fail" and text in msgs(by["P3-INT-04"])[0]


TABLE_6_13_1_A = {
    "rule_based": {"static_deterministic"},
    "statistical_classical": {"static_deterministic", "dynamic"},
    "ml_classical": {"static_deterministic", "dynamic"},
    "deep_learning_vision": {"static_deterministic", "dynamic", "probabilistic"},
    "deep_learning_sequence": {"static_deterministic", "dynamic", "probabilistic"},
    "probabilistic_bayesian": {"static_deterministic", "dynamic", "probabilistic"},
    "online_learning": {"dynamic"},
    "generative_llm": {"generative"},
    "generative_media": {"generative"},
}


def test_cc20_table_6_13_1_a_is_pinned():
    data = level3.model_families_data()
    rules = data["baselines"][data["default_baseline"]]
    assert {f: set(c) for f, c in rules["families"].items()} == TABLE_6_13_1_A
    assert set(rules["classes"]) == {"static_deterministic", "dynamic", "probabilistic", "generative"}


def test_cc20_int05_every_family_class_pair(tmp_path):
    """All 36 pairs in one package: exactly the pairs outside Table 6.13.1-A fail."""
    classes = ["static_deterministic", "dynamic", "probabilistic", "generative"]
    comps = [comp(f, c) for f in TABLE_6_13_1_A for c in classes]
    by = use(tmp_path, comps)
    bad = [f"component {i} " for i, c in enumerate(comps, 1)
           if c["model_class"] not in TABLE_6_13_1_A[c["model_family"]]]
    got = msgs(by["P3-INT-05"])
    assert len(got) == len(bad) == 36 - 17 and all(m.startswith(p) for m, p in zip(got, bad)), got


@pytest.mark.parametrize("key,value", [("model_class", "static_deterministic"), ("model_family", "ml_classical")])
def test_cc20_int05_top_level_class_or_family_fails(tmp_path, key, value):
    _, by = checks(make_l3(tmp_path / "pkg", mutate=iu_set(**{key: value})))
    assert by["P3-INT-05"]["status"] == "fail" and f"top-level {key}" in msgs(by["P3-INT-05"])[0]


def test_cc20_int05_unknown_family_and_role(tmp_path):
    by = use(tmp_path, [comp("other", "static_deterministic", "advise")])
    m = msgs(by["P3-INT-05"])
    assert any("not a family of Table 6.13.1-A" in x for x in m) and any("role 'advise'" in x for x in m)
    assert by["P3-INT-01"]["status"] == "pass", msgs(by["P3-INT-01"])  # P3-INT-05 owns the component's content


@pytest.mark.parametrize("family,status", [("ml_classical", "pass"), ("", "pass"), ("rule_based", "fail"),
                                           ("other", "fail")])
def test_cc20_bindings_model_family(tmp_path, family, status):
    """R6-37a: the optional model_family column of model_bindings.csv names a component's family."""
    def mut(d):
        import csv
        rows = list(csv.reader(io.StringIO(d.files["evidence/model_bindings.csv"].decode("utf-8"))))
        d.files["evidence/model_bindings.csv"] = csv_bytes(rows[0] + ["model_family"], [r + [family] for r in rows[1:]])
    _, by = checks(make_l3(tmp_path / "pkg", mutate=mut))
    assert by["P3-INT-05"]["status"] == status, msgs(by["P3-INT-05"])
    if status == "fail":
        assert "R6-37a" in msgs(by["P3-INT-05"])[0]


def test_cc20_registration_and_baseline_fallback(tmp_path):
    assert {"P3-INT-04", "P3-INT-05"} <= set(LEVEL_CHECKS[3])
    assert ROLE_SCOPE["P3-INT-03"] == ROLE_SCOPE["P3-INT-04"] == ROLE_SCOPE["P3-INT-05"]
    b = make_l3(tmp_path / "pkg", mutate=lambda d: d.desc["lusmid"].update(regulatory_baseline="xw-2099.01-none"))
    base, rules, note = level3.model_rules(load(b.root))
    assert base == "xw-2026.12-a22draft2025-07" and "xw-2099.01-none" in note and "R6-25e" in note


# ---- CC-21: no test manifest in the development package (R6-43) --------------------------------------------------------

def test_cc21_the_seal_writes_no_manifest_and_the_custody_run_compares(good, custody_run, variant):
    dev = load(good.dev_root)
    assert not dev.exists(level3c.TEST_MANIFEST)
    assert level3c.TEST_MANIFEST not in {r["path"] for r in dev.resources}
    assert {c["id"]: c["status"] for c in custody_run[0]["checks"]}["P3C-SEP-01"] == "pass"

    def test_features_under_a_new_id(s):
        h, rows = read_csv(s.dev, DATA)
        src = list(row_of(s.test, DATA, sealed_ids(s)[0]))
        for r in rows:
            if r[h.index("batch_id")] == dev_ids(s)[0]:
                for f in ("granulation_temp", "dryer_inlet_temp", "tablet_hardness", "api_moisture"):
                    r[h.index(f)] = src[h.index(f)]
        write_csv(s.dev, DATA, h, rows)
    res, _ = run_c(variant(mutate_dev=test_features_under_a_new_id), "P3C-SEP-01")
    assert res.status == "fail" and any("same normalised feature values" in m for m in msgs(res)), msgs(res)


# ---- CC-22: P3-LEAK-01 in a development package (R4-18, R15-05) ----------------------------------------------------------

def test_cc22_leak01_not_run_does_not_block(tmp_path):
    rep, by = checks(make_l3(tmp_path / "pkg", role="development"))
    c = by["P3-LEAK-01"]
    assert c["status"] == "not-run" and c["reason"].startswith("development package")
    assert rep["level3"]["checks_pass"] is True and rep["level3"]["would_confirm"] is True


def test_cc22_other_not_run_checks_still_block(good):
    rep, code = good.validate(custody=False)
    by = {c["id"]: c for c in rep["checks"]}
    assert by["P3C-SEP-01"]["status"] == "not-run" and rep["level3"]["would_confirm"] is False and code == 1


# ---- CC-23: a FileSet index carries record metadata (R5-37) ----------------------------------------------------------

def _index_resource(fields):
    return {"name": "images-index", "path": "data/images-index.parquet", "type": "table", "format": "parquet",
            "mediatype": "application/vnd.apache.parquet", "lusmid:role": "fileset-index",
            "description": "Fictional image index",
            "schema": {"fields": [{"name": n, "type": "string", "description": n} for n in fields]}}


@pytest.mark.parametrize("column,ok", [("batch_id", True), ("record_id", True), ("lusmid_record_id", True),
                                       ("image_no", False)])
def test_cc23_fileset_index_record_metadata(variant, column, ok):
    import pyarrow as pa

    def mut(s):
        rid = dev_ids(s)[0]
        s.dev.files["data/images-index.parquet"] = _parquet({
            "path": ([f"images/{rid}.png"], pa.string()), column: ([rid], pa.string())})
        s.dev.files[f"images/{rid}.png"] = b"\x89PNG fictional"
        s.dev.resources.append(_index_resource(["path", column]))
    b = variant(mutate_dev=mut)
    res, _ = run_c(b, "P3C-SEP-01")
    hit = [m for m in msgs(res) if "R5-37" in m]
    assert bool(hit) is not ok, msgs(res)
    if not ok:
        assert res.status == "fail" and "carries no record metadata" in hit[0]


# ---- CC-24: custody-run findings never show a test record ID (R15-07a) ---------------------------------------------------

def test_cc24_no_custody_report_shows_a_test_record_id(variant):
    """Test rows, test IDs in splits.csv, an evidence file and a file name of the development package, and gaps in
    the sealed outputs: every report message gives counts and row numbers only."""
    def dev(s):
        t = sealed_ids(s)
        h, rows = read_csv(s.dev, DATA)
        write_csv(s.dev, DATA, h, rows + [list(row_of(s.test, DATA, t[0]))])
        h, rows = read_csv(s.dev, SPLITS)
        row = dict.fromkeys(h, "")
        row.update(record_id=t[1], split="test", split_unit_id=t[1])
        write_csv(s.dev, SPLITS, h, rows + [[row[c] for c in h]])
        custody(s)["no_copies_attestation"]["statement"] = f"Batch {t[2]} was re-tested (fictional)"
        s.dev.files[f"evidence/{t[3]}.txt"] = b"fictional note"
        s.dev.resources.append({"name": "note", "path": f"evidence/{t[3]}.txt", "lusmid:role": "evidence",
                                "mediatype": "text/plain", "description": "Fictional note"})

    def test(s):
        rows = predictions(s)
        rows[1]["confidence"] = None
        rows[2]["decision"] = ""
        set_predictions(s, rows[:-2] + [dict(rows[0])])
    b = variant(mutate_dev=dev, mutate_test=test)
    rep, _ = b.validate()
    by = {c["id"]: c for c in rep["checks"]}
    assert by["P3C-SEP-01"]["status"] == by["P3C-PRD-01"]["status"] == "fail"
    p3c = [m for cid, c in by.items() if cid.startswith("P3C-") for m in msgs(c)]
    assert len(p3c) >= 6
    shown = [(t, m) for t in b.draft.notes["test_ids"] for m in p3c if t in m]
    assert shown == []


# ---- CC-25: a model is the pair (model_id, model_version) (R6-45, R6-47) -------------------------------------------------

def test_cc25_the_same_version_of_another_model_is_another_model(variant):
    """The log names FX-OTHER 1.0.0; the predictions and the plan are of FX-DISS-RISK 1.0.0."""
    res, _ = run_c(variant(mutate_dev=lambda s: set_log(s, [usage_row(model_id="FX-OTHER")])), "P3C-LOG-01")
    assert res.status == "fail"
    assert any("has predictions of" in m and MODEL_ID in m and MODEL_VERSION in m for m in msgs(res)), msgs(res)
    assert any("models_under_test" in m for m in msgs(res)), msgs(res)


def test_cc25_the_plan_names_the_models_under_test(variant):
    def mut(s):
        p = plan(s)
        p["models_under_test"].append({"model_id": MODEL_ID, "model_version": "2.0.0"})
        set_plan(s, p)
    res, _ = run_c(variant(mutate_dev=mut), "P3C-LOG-01")
    assert res.status == "fail" and any("models_under_test" in m and "2.0.0" in m for m in msgs(res)), msgs(res)


def test_cc25_a_binding_that_is_not_under_test_needs_no_log_row(variant):
    """R6-45: only the models with predictions or named by the plan must be in the log."""
    def bind(h, rows):
        row = list(rows[0])
        row[h.index("model_version")] = "0.9.0"
        rows.append(row)
    both = variant(mutate_dev=lambda s: edit_csv_file(s.dev, "evidence/model_bindings.csv", bind))
    res, _ = run_c(both, "P3C-LOG-01")
    assert res.status == "pass", msgs(res)

    def no_plan_models(s):
        edit_csv_file(s.dev, "evidence/model_bindings.csv", bind)
        p = plan(s)
        del p["models_under_test"]
        set_plan(s, p)
    res, _ = run_c(variant(mutate_dev=no_plan_models), "P3C-LOG-01")  # the plan names none: the bindings count
    assert res.status == "fail" and any("binds" in m and "0.9.0" in m for m in msgs(res)), msgs(res)


def test_cc25_predictions_carry_model_id(variant):
    def drop(s):
        set_predictions(s, [{k: v for k, v in r.items() if k != "model_id"} for r in predictions(s)],
                        [c for c in predictions(s)[0] if c != "model_id"])
    res, _ = run_c(variant(mutate_test=drop), "P3C-PRD-01")
    assert res.status == "fail" and any("model_id" in m for m in msgs(res)), msgs(res)

    def blank(s):
        rows = predictions(s)
        rows[0]["model_id"] = ""
        set_predictions(s, rows)
    res, _ = run_c(variant(mutate_test=blank), "P3C-PRD-01")
    assert res.status == "fail" and any("model_id" in m for m in msgs(res)), msgs(res)


# ---- CC-26: the kinds of the custody pointers (R6-44) ---------------------------------------------------------------------

@pytest.mark.parametrize("ref_id,key", [("ref-custody-acl-01", "acl"), ("ref-custody-access-log-01", "access_log"),
                                        ("ref-custody-change-log-01", "change_log")])
def test_cc26_a_custody_pointer_of_another_kind_fails(variant, ref_id, key):
    def mut(s):
        next(r for r in dev_refs(s)["refs"] if r["ref_id"] == ref_id)["kind"] = "sop"
    res, _ = run_c(variant(mutate_dev=mut), "P3C-CUS-01")
    assert res.status == "fail" and any(ref_id in m and "sop" in m for m in msgs(res)), msgs(res)


def test_cc26_kinds_in_the_schema_and_accepted(good, variant):
    with open(os.path.join(ROOT, "src", "lusmid", "data", "schemas", "refs.schema.json"), encoding="utf-8") as f:
        assert '"access_control_list"' in f.read()
    assert run_c(good, "P3C-CUS-01")[0].status == "pass"

    def change_control(s):
        r = next(r for r in dev_refs(s)["refs"] if r["ref_id"] == "ref-custody-change-log-01")
        src = next(x for x in dev_refs(s)["refs"] if x["ref_id"] == "ref-change-control-01")
        r.update(kind="change_control", approved_at=src["approved_at"], sha256=src["sha256"])
    res, _ = run_c(variant(mutate_dev=change_control), "P3C-CUS-01")
    assert res.status == "pass", msgs(res)


# ---- CC-27: P3C-RET-01 without a custody run (R6-15, 4.7) ------------------------------------------------------------------

def test_cc27_ret01_not_run_when_physical_sets_are_declared(good, variant):
    assert run_c(good, "P3C-RET-01", custody=False)[0].status == "pass"

    def mut(s):
        s.dev.docs[level3c.RETENTION]["entries"][0]["physical_test_object_sets"] = [
            {"location_ref": "ref-phys-store-01", "ids": ["PO-FICTIONAL-1"], "retain_until": "2036-12-31"}]
    res, _ = run_c(variant(mutate_dev=mut), "P3C-RET-01", custody=False)
    assert res.status == "not-run" and "--custody-env" in res.reason and "R6-15" in res.reason


# ---- CC-28: the statement of a package set member (R4-06a) ------------------------------------------------------------------

def test_cc28_member_statement(good, custody_run, tmp_path):
    assert LEVEL3_SET_MEMBER in custody_run[0]["statements"] and LEVEL3_NO_C not in custody_run[0]["statements"]
    sealed, _ = validate(good.test_root, quiet=True, qms_index=good.qms_index)
    assert LEVEL3_SET_MEMBER in sealed["statements"] and LEVEL3_NO_C not in sealed["statements"]
    plain, _ = checks(make_l3(tmp_path / "pkg"))
    assert LEVEL3_NO_C in plain["statements"] and LEVEL3_SET_MEMBER not in plain["statements"]
    assert LEVEL3_SET_MEMBER.startswith("This package is one member of a package set; ")


# ---- CC-29: a release-verification run writes no report into the frozen package (R5-03, R6-14 c) -----------------------------

def test_cc29_release_run_refuses_a_report_folder_inside_the_package(tmp_path, capsys):
    b = make_l3(tmp_path / "pkg")
    before = sorted(os.listdir(b.root))
    for out in (b.root, os.path.join(b.root, "reports"), os.path.join(b.root, "..", "pkg", "evidence")):
        assert cli.release_out_problem(b.root, out, True) == cli.RELEASE_OUT_REFUSED
        with pytest.raises(ValueError):
            validate(b.root, quiet=True, qms_index=b.qms_index, verify_release=True, out=out)
    assert cli.main(["validate", str(b.root), "--verify-release", "--out", str(b.root)]) != 0
    assert sorted(os.listdir(b.root)) == before
    assert cli.release_out_problem(b.root, str(tmp_path / "reports"), True) is None
    assert cli.release_out_problem(b.root, b.root, False) is None


# ---- CC-36: first_acceptance_test_at in place of used_at (R6-45a) -------------------------------------------------------------

EVENTS = level3.TEST_EVENTS


def _rename(new):
    def fn(h, rows):
        h[h.index("used_at")] = new
    return fn


def test_cc36_alias_passes_log01_and_tpl02(variant):
    b = variant(mutate_dev=lambda s: edit_csv_file(s.dev, EVENTS, _rename("first_acceptance_test_at")))
    for cid in ("P3C-LOG-01", "P3C-TPL-02"):
        res, _ = run_c(b, cid)
        assert res.status == "pass", (cid, msgs(res))
    rows, header, problems = level3.test_events(load(b.dev_root))
    assert problems == [] and "used_at" not in header and rows[0]["used_at"] == rows[0]["first_acceptance_test_at"]


def test_cc36_alias_is_read_as_the_first_use(variant):
    """The alias time is compared: an event before the plan approval fails P3C-TPL-02 as used_at does."""
    def mut(s):
        def early(h, rows):
            rows[0][h.index("used_at")] = "2026-10-01T10:00:00+00:00"
            h[h.index("used_at")] = "first_acceptance_test_at"
        edit_csv_file(s.dev, EVENTS, early)
    res, _ = run_c(variant(mutate_dev=mut), "P3C-TPL-02")
    assert res.status == "fail" and any("not earlier than" in m for m in msgs(res)), msgs(res)


def test_cc36_one_of_the_two_columns_is_required(tmp_path):
    def mut(d):
        import csv
        rows = list(csv.reader(io.StringIO(d.files[EVENTS].decode("utf-8"))))
        rows[0][rows[0].index("used_at")] = "when"
        d.files[EVENTS] = csv_bytes(rows[0], rows[1:])
    b = make_l3(tmp_path / "pkg", mutate=mut)
    assert any("used_at or first_acceptance_test_at" in p for p in level3.test_events(load(b.root))[2])
    _, by = checks(b)
    assert by["P3-INT-02"]["status"] in ("fail", "not-run"), by["P3-INT-02"]  # never a pass


def test_cc36_outcome_column_described():
    from lusmid import schemas
    assert schemas.csv_columns()[level3c.TEST_USAGE_LOG]["values"]["outcome"].startswith(
        "required; checked by P3C-DEV-01")


# ---- CC-37: the custody lists hold individual IDs (R6-44) ----------------------------------------------------------------------

@pytest.mark.parametrize("key,ids,extra", [
    ("test_access_ids", TEST_ACCESS_IDS, "svc-split-01"), ("development_ids", DEV_IDS, "svc-split-01"),
    ("test_access_ids", TEST_ACCESS_IDS, "QA-TEAM")])
def test_cc37_system_account_or_role_name_fails_with_counts_only(variant, key, ids, extra):
    def mut(s):
        s.dev.desc["lusmid"]["actor_id_pattern"] = "^(U-[A-Z0-9]{6}|svc-[a-z0-9-]+)$"  # role names do not match it
        rebind(s, key, list(ids) + [extra], "ref-cc37-01")
    res, _ = run_c(variant(mutate_dev=mut), "P3C-IND-01")
    assert res.status == "fail", msgs(res)
    hits = [m for m in msgs(res) if "1 ID that is" in m]
    assert hits and "R6-44" in hits[0]
    assert not any(i in m for m in msgs(res) for i in list(ids) + [extra])


def test_cc37_individual_ids_pass(good):
    assert run_c(good, "P3C-IND-01")[0].status == "pass"


# ---- fixtures of the conformance suite -----------------------------------------------------------------------------------------

def test_new_conformance_fixtures_exist():
    with open(os.path.join(ROOT, "conformance", "level3", "expected.json"), encoding="utf-8") as f:
        by = {e["fixture"]: e for e in json.load(f)["fixtures"]}
    for cid in RULES:
        assert by[cid]["expect_fail"] == [cid] and by[cid]["expect_status"] == "fail"
    assert by["good_g5_batch_record_review"]["expect_fail"] == by["good_g5_supplier_data"]["expect_fail"] == []
