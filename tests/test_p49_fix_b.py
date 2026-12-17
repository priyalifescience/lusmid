"""P49 fixer B: regression tests for the review findings on P3C-LOG-01, TPL-01, TPL-02, PRD-01, DEV-01 (l3c_test.py)
and P3C-CHG-01, RET-01 (l3c_change.py). Decisions: build/spec_issues_P49_B.md (IDs P49-B1 ...).

FICTIONAL data only: every package set is built by tests/helpers_l3c.py (+ the P45/P46 extensions). Each variant is
checked by running the one check (registry.run_check) with the options of a 3+C run, as tests/test_p46_change.py does.
"""
import csv
import io
import json
import os

import pytest

from helpers_l2 import csv_bytes
from helpers_l3c import make_set
from helpers_l3c_p45 import (DEVIATION_REF, edit_csv_file, predictions, set_log, set_predictions, usage_row)
from helpers_l3c_p46 import PHYS_STORE_REF
from lusmid import level3c
from lusmid.cli import _load_checks
from lusmid.package import load
from lusmid.registry import REGISTRY, run_check

LOG01, TPL01, TPL02, PRD01, DEV01 = "P3C-LOG-01", "P3C-TPL-01", "P3C-TPL-02", "P3C-PRD-01", "P3C-DEV-01"
CHG, RET = "P3C-CHG-01", "P3C-RET-01"
PLAN, CT, RETENTION, REFS = (level3c.TEST_PLAN_REF, level3c.CHANGE_TRIGGERS, level3c.RETENTION,
                             "evidence/refs.json")
LOG = level3c.TEST_USAGE_LOG
DEFAULT = object()


# ---- helpers -----------------------------------------------------------------------------------------------------

class Opts:
    def __init__(self, qms_index, custody_env):
        self.level, self.level_claimed = 3, "3+C"
        self.qms_index, self.custody_env = qms_index, custody_env


def run(b, cid, custody=True, qms=DEFAULT):
    """CheckResult of one P3C check on the development package, as in a 3+C (custody) run."""
    _load_checks()
    opts = Opts(b.qms_index if qms is DEFAULT else qms, os.path.abspath(b.test_root) if custody else None)
    return run_check(REGISTRY[cid], load(b.dev_root), opts)


def msgs(res, sev=None):
    return [f.message for f in res.findings if sev is None or f.severity == sev]


def assert_fails(res, *parts):
    assert res.status == "fail", (res.status, res.reason, msgs(res))
    text = " | ".join(msgs(res, "E"))
    for p in parts:
        assert p in text, (p, text)


def variant(tmp_path, **kw):
    return make_set(tmp_path / "set", **kw)


def read(root, rel):
    with open(os.path.join(root, *rel.split("/")), encoding="utf-8") as f:
        return json.load(f)


def edit_doc(rel, fn):
    """A mutate_dev hook that edits a development-package JSON document (module C draft or file on disk)."""
    def m(s):
        doc = s.dev.docs[rel] if rel in s.dev.docs else read(s.dev.root, rel)
        new = fn(doc)
        s.dev.docs[rel] = doc if new is None else new
    return m


def qms_variant(b, tmp_path, edit):
    """A copy of the set's QMS index; edit(row) may change a row."""
    with open(b.qms_index, encoding="utf-8", newline="") as f:
        r = csv.DictReader(f)
        header, rows = r.fieldnames, list(r)
    for row in rows:
        edit(row)
    path = os.path.join(tmp_path, "qms_variant.csv")
    with open(path, "wb") as f:
        f.write(csv_bytes(header, [[row[h] for h in header] for row in rows]))
    return path


@pytest.fixture(scope="module")
def good(tmp_path_factory):
    return make_set(tmp_path_factory.mktemp("p49b") / "set")


# ---- R2-1 / R2-9: test_plan_ref.json that is not a JSON object (P49-B1, P49-B9) -----------------------------------

@pytest.mark.parametrize("value, shown", [(["not", "an", "object"], "holds a JSON array, not a JSON object"),
                                          (None, "holds JSON null, not a JSON object"),
                                          ("a string", "holds a JSON string, not a JSON object")])
def test_plan_not_an_object_is_an_error_not_a_crash(tmp_path, value, shown):
    def m(s):
        s.dev.docs[PLAN] = value
    b = variant(tmp_path, mutate_dev=m)
    for cid in (TPL01, TPL02):
        res = run(b, cid)
        assert_fails(res, shown, "R6-46")
        assert "not found" not in " ".join(msgs(res))


def test_plan_not_json_names_the_parse_problem(tmp_path):
    def m(s):
        s.dev.docs.pop(PLAN, None)
        s.dev.files[PLAN] = b"{\"test_plan_ref\": "
    res = run(variant(tmp_path, mutate_dev=m), TPL02)
    assert_fails(res, "is not valid UTF-8 JSON", "R6-46")


# ---- R2-2: a trigger category that is a list (P49-B2) ---------------------------------------------------------------

def test_chg_category_list_is_a_schema_error_not_a_crash(tmp_path):
    def m(d):
        d["triggers"][2]["category"] = ["equipment", "physical_input"]
    res = run(variant(tmp_path, mutate_dev=edit_doc(CT, m)), CHG)
    assert res.status == "fail" and "internal error" not in (res.reason or ""), (res.status, res.reason)
    assert any("category" in t or "equipment" in t for t in msgs(res, "E")), msgs(res)


# ---- R2-3: TPL-02 approval time from the QMS record (P49-B3) --------------------------------------------------------

def _late_pointer(s):
    doc = read(s.dev.root, REFS)
    for p in doc["refs"]:
        if p["ref_id"] == "ref-test-plan-01":
            p["approved_at"] = "2026-10-25T09:00:00+00:00"  # after the first use 2026-10-20
    s.dev.docs[REFS] = doc


def test_tpl02_pointer_approval_differs_and_is_after_first_use(tmp_path):
    res = run(variant(tmp_path, mutate_dev=_late_pointer), TPL02)
    assert_fails(res, "differs from the approval time 2026-10-25T09:00:00+00:00",
                 "the test-plan pointer 'ref-test-plan-01'", "the QMS index row of 'ref-test-plan-01'",
                 "approved at 2026-10-25T09:00:00+00:00", "not earlier than the first usage entry", "P49-B3")


def test_tpl02_pointer_approval_checked_without_qms_index(tmp_path):
    res = run(variant(tmp_path, mutate_dev=_late_pointer), TPL02, custody=False, qms=None)
    assert_fails(res, "the test-plan pointer 'ref-test-plan-01'", "not earlier than the first usage entry")


def test_tpl02_qms_row_approval_differs(good, tmp_path):
    def edit(row):
        if row["ref_id"] == "ref-test-plan-01":
            row["approved_at"] = "2026-10-21T09:00:00+00:00"
    res = run(good, TPL02, qms=qms_variant(good, tmp_path, edit))
    assert_fails(res, "the QMS index row of 'ref-test-plan-01' records", "not earlier than the first usage entry")
    assert not any("the test-plan pointer" in m for m in msgs(res, "E"))  # refs.json agrees with the plan


def test_tpl02_good_set_still_passes(good):
    assert run(good, TPL02).status == "pass"


# ---- R2-4: the sealed ai_test_evidence entry and its sets (P49-B4) -------------------------------------------------

def _physical_ids(member, split):
    with open(os.path.join(member.root, "evidence", "splits.csv"), encoding="utf-8", newline="") as f:
        r = csv.reader(f)
        header = next(r)
        body = list(r)
    i, j = header.index("physical_object_id"), header.index("split")
    for row in body:
        if row[j] == split:
            row[i] = f"PO-{row[0]}"
    member.files["evidence/splits.csv"] = csv_bytes(header, body)
    return [row[i] for row in body if row[i]]


def _sealed_retention(s, entry):
    s.test.docs[RETENTION] = {"$schema": "https://w3id.org/lusmid/schemas/0.1/retention.schema.json",
                              "entries": [entry]}
    s.test.resources.append({"name": "retention", "path": RETENTION, "lusmid:role": "evidence",
                             "mediatype": "application/json", "description": "Retention (R6-15; fictional)"})


def _entry(sets, **kw):
    e = {"retention_class": "ai_test_evidence", "product_type": "other", "basis": "LUSMID proposal (fictional)",
         "retain_until": "2036-12-31", "read_only": True, "location_class": "validated_custody_repository",
         "last_restore_test": "2026-11-30", "restore_test_interval_days": 365, "physical_test_object_sets": sets}
    e.update(kw)
    return e


def test_ret_sealed_entry_is_checked_and_kept_as_long_as_the_evidence(tmp_path):
    def mt(s):
        ids = _physical_ids(s.test, "test")
        _sealed_retention(s, _entry([{"location_ref": PHYS_STORE_REF, "ids": ids, "retain_until": "2027-01-31"}],
                                    retain_until="2027-01-31", read_only=False, last_restore_test="2001-01-01"))
    res = run(variant(tmp_path, mutate_test=mt), RET)
    assert_fails(res, "sealed test package: ai_test_evidence entry 0: read_only is False",
                 "sealed test package: ai_test_evidence entry 0: the last restore test was on 2001-01-01",
                 "sealed test package: ai_test_evidence entry 0: retain_until 2027-01-31 is earlier than the "
                 "development package's test evidence retain_until 2036-12-31",
                 "physical test-object set 0 of ai_test_evidence entry 0: retain_until 2027-01-31 is earlier than "
                 "the development package's test evidence")
    assert "PO-" not in " ".join(msgs(res))


def test_ret_good_sealed_entry_passes(tmp_path):
    def mt(s):
        ids = _physical_ids(s.test, "test")
        _sealed_retention(s, _entry([{"location_ref": PHYS_STORE_REF, "ids": ids, "retain_until": "2036-12-31"}]))
    res = run(variant(tmp_path, mutate_test=mt), RET)
    assert res.status == "pass", msgs(res)


# ---- R2-5: DEV-01 when failures cannot be seen (P49-B5) ------------------------------------------------------------

def _drop_columns(*cols):
    def m(s):
        for member in (s.test, s.dev):
            def fn(header, body):
                for col in cols:
                    i = header.index(col)
                    header.pop(i)
                    for r in body:
                        r.pop(i)
            edit_csv_file(member, LOG, fn)
    return m


def test_dev01_no_outcome_column_fails(tmp_path):
    res = run(variant(tmp_path, mutate_test=_drop_columns("deviation_ref", "outcome")), DEV01)
    assert_fails(res, "has no outcome column", "cannot be checked", "R6-48", "P49-B5")


def test_dev01_empty_outcome_fails(tmp_path):
    def m(s):
        set_log(s, [usage_row(outcome=""),
                    usage_row(used_at="2026-10-21T10:00:00+00:00", run_ref="FX-RUN-AT-0002", outcome="pass")])
    res = run(variant(tmp_path, mutate_test=m), DEV01)
    assert_fails(res, "usage log row(s) 2: outcome is empty", "P49-B5")


# ---- R2-6: model hash carried only by a pointer of another kind (P49-B6) -------------------------------------------

def test_chg_model_hash_of_a_test_plan_record_fails(tmp_path):
    def m(s):
        refs = {p["ref_id"]: p for p in read(s.dev.root, REFS)["refs"]}
        ct = s.dev.docs[CT]
        ct["configuration_hashes"]["model"]["sha256"] = refs["ref-test-plan-01"]["sha256"]
    res = run(variant(tmp_path, mutate_dev=m), CHG)
    assert_fails(res, "carried only by 'ref-test-plan-01' (kind 'test_plan')", "not the QMS record of a model "
                 "artefact", "P49-B6")


def test_chg_model_hash_of_a_verification_record_passes(good):
    assert run(good, CHG).status == "pass"


# ---- R2-7: usage-log user_id is a pseudonymous individual ID (P49-B7) ----------------------------------------------

@pytest.mark.parametrize("uid, part", [
    ("", "user_id is empty"),
    ("jane.doe@fictional-site.example", "user_id looks like an e-mail address"),
    ("Jane Doe", "user_id looks like a person's name"),
    ("Dr. Fictional", "user_id looks like a person's name"),
    ("jdoe", "user_id 'jdoe' does not match lusmid.actor_id_pattern")])
def test_log01_user_id_must_be_pseudonymous(tmp_path, uid, part):
    def m(s):
        set_log(s, [usage_row(user_id=uid)])
        s.dev.desc["lusmid"]["actor_id_pattern"] = "^(U|S)-[A-Z0-9]{6}$"  # the site's pattern (fictional)
    res = run(variant(tmp_path, mutate_test=m), LOG01)
    assert_fails(res, "row 2: " + part, "R6-45", "P49-B7")
    text = " ".join(msgs(res))
    assert "fictional-site.example" not in text and "Jane Doe" not in text  # never repeated in the report


def test_log01_good_user_id_passes(good):
    assert run(good, LOG01).status == "pass"


# ---- R2-8: huge restore interval (P49-B8) --------------------------------------------------------------------------

def test_ret_huge_restore_interval_is_an_error_not_a_crash(tmp_path):
    def m(d):
        d["entries"][0]["restore_test_interval_days"] = 3000000
    res = run(variant(tmp_path, mutate_dev=edit_doc(RETENTION, m)), RET)
    assert_fails(res, "restore_test_interval_days 3000000 puts the next restore test after 9999-12-31", "P49-B8")


# ---- P48-1: no test record ID in PRD-01 / DEV-01 findings (P49-B10) -------------------------------------------------

def _id_leaks(s):
    rows = predictions(s)
    rows.pop(0)                                              # a test record without prediction
    rows[0]["confidence"] = None
    rows[1]["attribution_ref"] = None
    rows[2].update(decision="unused", justification_ref=None)  # unused, no justification
    rows[3].update(decision="unused", justification_ref="ref-not-listed-08")
    rows[4]["deviation_ref"] = "ref-not-listed-09"
    rows.append(dict(rows[5]))                               # duplicate
    set_predictions(s, rows)


def test_prd01_and_dev01_name_no_test_record_id(tmp_path):
    b = variant(tmp_path, mutate_test=_id_leaks)
    test_ids = b.draft.notes["test_ids"]
    for cid in (PRD01, DEV01):
        res = run(b, cid)
        assert res.status == "fail", msgs(res)
        text = " | ".join(msgs(res))
        leaked = [t for t in test_ids if t in text]
        assert not leaked, (cid, leaked, text)
    prd = " | ".join(msgs(run(b, PRD01), "E"))
    assert "prediction row 1: confidence empty" in prd
    assert "1 of the 16 test records have no prediction row of model FX-DISS-RISK version 1.0.0" in prd
    assert "sealed test package's splits.csv rows" in prd
    assert "prediction rows 6 and 16 give the same test record" in prd
    dev = " | ".join(msgs(run(b, DEV01), "E"))
    assert "prediction row 3: the test record was left unused without a justification_ref" in dev
    assert "justification_ref of the unused test record in prediction row 4" in dev
    assert "deviation_ref of prediction row 5" in dev


# ---- P48-6: RET-01 without --custody-env (P49-B11) -----------------------------------------------------------------

def test_ret_without_custody_no_physical_objects_no_warning(good):
    res = run(good, RET, custody=False)
    assert res.status == "pass" and res.findings == [], msgs(res)


def test_ret_without_custody_declared_sets_not_run(tmp_path):
    """CODE01-B CC-27 (4.7 row P3C-RET-01): a missing input, not a warning."""
    def m(d):
        d["entries"][0]["physical_test_object_sets"] = [
            {"location_ref": PHYS_STORE_REF, "ids": ["PO-FICTIONAL-1"], "retain_until": "2036-12-31"}]
    res = run(variant(tmp_path, mutate_dev=edit_doc(RETENTION, m)), RET, custody=False)
    assert res.status == "not-run" and "--custody-env" in res.reason and "R6-15" in res.reason, msgs(res)


# ---- PRD-01 coverage per model version tested in an acceptance run (P49-B12) ---------------------------------------

def test_prd01_coverage_per_acceptance_tested_version(tmp_path):
    def m(s):
        set_log(s, [usage_row(),
                    usage_row(used_at="2026-10-21T10:00:00+00:00", run_ref="FX-RUN-AT-0002", model_version="1.1.0")])
        rows = predictions(s)
        extra = dict(rows[0])
        extra["model_version"] = "1.1.0"  # the second tested version predicts on one record only
        set_predictions(s, rows + [extra])
    res = run(variant(tmp_path, mutate_test=m), PRD01)
    assert_fails(res, "15 of the 16 test records have no prediction row of model FX-DISS-RISK version "
                      "1.1.0 (tested in an acceptance run)", "R6-47")
    assert not any("version 1.0.0" in t for t in msgs(res, "E"))


def test_prd01_unused_without_version_covers_every_version(tmp_path):
    def m(s):
        set_log(s, [usage_row(),
                    usage_row(used_at="2026-10-21T10:00:00+00:00", run_ref="FX-RUN-AT-0002", model_version="1.1.0")])
        rows = predictions(s)
        more = []
        for r in rows[1:]:
            x = dict(r)
            x["model_version"] = "1.1.0"
            more.append(x)
        first = dict(rows[0])
        first.update(decision="unused", justification_ref=DEVIATION_REF, model_version=None, prediction=None,
                     confidence=None, attribution_ref=None)
        set_predictions(s, [first] + rows[1:] + more)
    res = run(variant(tmp_path, mutate_test=m), PRD01)
    assert res.status == "pass", msgs(res)


# ---- int-typed record_id in Parquet (not-proven item, P49-B14) -----------------------------------------------------

def test_prd01_integer_record_id_never_matches_text_ids(tmp_path):
    import pyarrow as pa
    import pyarrow.parquet as pq

    def m(s):
        rows = predictions(s)
        cols = list(rows[0])
        types = {"prediction": pa.float64(), "confidence": pa.float64(), "threshold": pa.float64(),
                 "record_id": pa.int64()}
        data = {c: [(int(r[c].rsplit("-", 1)[1]) if c == "record_id" else r.get(c)) for r in rows] for c in cols}
        t = pa.table({c: pa.array(v, type=types.get(c, pa.string())) for c, v in data.items()})
        buf = io.BytesIO()
        pq.write_table(t, buf, compression="NONE")
        s.test.files[level3c.PREDICTIONS] = buf.getvalue()
    res = run(variant(tmp_path, mutate_test=m), PRD01)
    assert_fails(res, "record_id is stored as int, not text", "16 of the 16 test records have no prediction row")
