"""P45 extension of the good module C set (tests/helpers_l3c.py). FICTIONAL data only: no real company, site, person,
product or model.

extend_full(d) adds three pointers to evidence/refs.json of the full package before sealing (additive, part of the
cached stage), so that P3C-TPL-01 and P3C-DEV-01 tests can record a change control, a deviation and a justification
of an unused test record. The good set does not use them: its run passes and leaves nothing unused.

Editing helpers for mutate_dev / mutate_test (s = helpers_l3c.SetDraft):
  usage_rows(...)             fictional usage-log rows (dicts in USAGE_HEADER order)
  set_log(s, rows, dev=True)  write the authoritative log in the sealed test package and, when dev, the same bytes
                              as the development package's copy
  set_predictions(s, rows, columns=None)
  edit_csv_file(m, rel, fn)   edit a CSV of a Member (draft bytes or the sealed file on disk)
  plan(s) / set_plan(s, doc)  read and replace the development package's test_plan_ref.json draft
"""
import copy
import csv
import io
import os

from helpers_l2 import csv_bytes, sha
from helpers_l3 import ENGINEER, MODEL_ID, MODEL_VERSION, QMS_SYSTEM, RETRIEVED
from helpers_l3c import FIRST_USE, TESTER, USAGE_HEADER, predictions_parquet
from lusmid import level3c

DEVIATION_REF = "ref-deviation-01"
CHANGE_CONTROL_REF = "ref-change-control-01"
UNUSED_JUSTIFICATION_REF = "ref-unused-just-01"


def _ptr(rid, kind, doc, **kw):
    p = {"ref_id": rid, "kind": kind, "system": QMS_SYSTEM, "document_id": doc, "version": "1",
         "retrieved_at": RETRIEVED, "attested_by": ENGINEER}
    p.update(kw)
    return p


def p45_refs():
    return [
        _ptr(DEVIATION_REF, "deviation", "FX-DEV-2026-0101"),
        _ptr(CHANGE_CONTROL_REF, "change_control", "FX-CC-2026-0042", approved_at="2026-11-02T09:00:00+00:00",
             sha256=sha(b"fictional change control FX-CC-2026-0042 v1")),
        _ptr(UNUSED_JUSTIFICATION_REF, "approval", "FX-JUST-UNUSED-01", approved_at="2026-10-19T09:00:00+00:00",
             sha256=sha(b"fictional QA justification for an unused test record FX-JUST-UNUSED-01")),
    ]


def extend_full(d):
    d.docs["evidence/refs.json"]["refs"].extend(p45_refs())


# ---- editing helpers -------------------------------------------------------------------------------------------

def usage_row(used_at=FIRST_USE, purpose="acceptance_test", run_ref="FX-RUN-AT-0001", outcome="pass",
              deviation_ref="", model_id=MODEL_ID, model_version=MODEL_VERSION, user_id=TESTER):
    return {"used_at": used_at, "purpose": purpose, "model_id": model_id, "model_version": model_version,
            "user_id": user_id, "run_ref": run_ref, "outcome": outcome, "deviation_ref": deviation_ref}


def usage_bytes(rows):
    return csv_bytes(USAGE_HEADER, [[r.get(h, "") for h in USAGE_HEADER] for r in rows])


def set_log(s, rows, dev=True):
    b = usage_bytes(rows)
    s.test.files[level3c.TEST_USAGE_LOG] = b
    if dev:
        s.dev.files[level3c.TEST_USAGE_LOG] = b


def predictions(s):
    return copy.deepcopy(s.notes["prediction_rows"])


def set_predictions(s, rows, columns=None):
    s.test.files[level3c.PREDICTIONS] = predictions_parquet(rows, columns)


def drop_output(m, rel):
    """Do not write a test-run output (or other draft file) and do not list it."""
    m.files.pop(rel, None)
    m.resources[:] = [r for r in m.resources if r.get("path") != rel]


def edit_csv_file(m, rel, fn):
    """fn(header, body) edits a CSV of Member m in place (lists of strings); the result is written as draft bytes."""
    if rel in m.files:
        text = m.files[rel].decode("utf-8")
    else:
        with open(os.path.join(m.root, *rel.split("/")), encoding="utf-8", newline="") as f:
            text = f.read()
    rows = list(csv.reader(io.StringIO(text)))
    header, body = rows[0], rows[1:]
    fn(header, body)
    m.files[rel] = csv_bytes(header, body)


def plan(s):
    return copy.deepcopy(s.dev.docs[level3c.TEST_PLAN_REF])


def set_plan(s, doc):
    s.dev.docs[level3c.TEST_PLAN_REF] = doc


def change_test_data(s):
    """Change one value of a sealed test row (fictional): the sealed hash no longer equals the bound one (R6-18)."""
    rel = "data/batch_features.csv"
    with open(os.path.join(s.test.root, *rel.split("/")), "rb") as f:
        data = f.read()
    s.test.files[rel] = data.replace(b"FX-P1", b"FX-P2", 1)
