"""P44 test helpers for P3C-SEP-01, P3C-CUS-01 and P3C-IND-01 (module C custody and separation). FICTIONAL data only.

This module defines no extend_full / extend_l3c hook on purpose: the good set of helpers_l3c stays as it is for the
other builders. The extra pointers a test needs (overlap pairing record, QA justification, re-bound ID-list
exports) are added to the development package's refs.json by the test's own mutate_dev, under new ref_ids, so the
sealed test package (and the sealed hash that set.json binds) is never touched.
"""
import csv
import io
import json
import os

from helpers_l2 import csv_bytes, sha, write_qms
from helpers_l3c import _ptr
from lusmid import level3c

P44 = ("P3C-SEP-01", "P3C-CUS-01", "P3C-IND-01")
DATA = "data/batch_features.csv"
SPLITS = "evidence/splits.csv"
REFS = "evidence/refs.json"
PAIRING = "ref-overlap-pairing-01"
JUSTIFICATION = "ref-overlap-justif-01"


def overlap_refs(justification_kind="approval"):
    """A fictional four-eyes pairing record and a QA-approved justification that independence was impossible."""
    j = (_ptr(JUSTIFICATION, "approval", "FX-CUST-OVERLAP-QA-01", approved_at="2026-10-13T09:00:00+00:00",
              sha256=sha(b"fictional QA justification FX-CUST-OVERLAP-QA-01"))
         if justification_kind == "approval" else _ptr(JUSTIFICATION, justification_kind, "FX-CUST-OVERLAP-QA-01"))
    return [_ptr(PAIRING, "verification_record", "FX-CUST-PAIRING-01"), j]


# ---- editing a member before it is written ------------------------------------------------------------------

def _doc(m, rel):
    if rel not in m.docs:
        with open(os.path.join(m.root, *rel.split("/")), encoding="utf-8") as f:
            m.docs[rel] = json.load(f)
    return m.docs[rel]


def dev_refs(s):
    """The development package's refs.json (dict, edited in place; written by make_set)."""
    return _doc(s.dev, REFS)


def add_dev_refs(s, pointers):
    dev_refs(s)["refs"].extend(pointers)


def custody(s):
    return s.dev.docs[level3c.CUSTODY]


def rebind(s, key, ids, ref_id):
    """Set custody.json `key` to `ids`, bound by a new fictional access_log pointer `ref_id` with the list's sha256."""
    add_dev_refs(s, [_ptr(ref_id, "access_log", f"FX-EXPORT-{ref_id.upper()}", sha256=level3c.id_list_sha256(ids))])
    custody(s)[key] = {"ids": list(ids), "export_ref": ref_id}


def read_csv(m, rel):
    """(header, rows) of a member's CSV as it will be written (draft bytes first, else the file on disk)."""
    if rel in m.files:
        text = m.files[rel].decode("utf-8")
    else:
        with open(os.path.join(m.root, *rel.split("/")), encoding="utf-8", newline="") as f:
            text = f.read()
    rows = list(csv.reader(io.StringIO(text)))
    return rows[0], rows[1:]


def write_csv(m, rel, header, rows):
    m.files[rel] = csv_bytes(header, rows)


def row_of(m, rel, record_id, key="batch_id"):
    header, rows = read_csv(m, rel)
    return next(r for r in rows if r[header.index(key)] == record_id)


def sealed_ids(s):
    return list(s.notes["test_ids"])


def dev_ids(s, split="train"):
    return [r["batch_id"] for r in s.notes["rows"] if r["split"] == split]


# ---- QMS index edits (after hooks) -----------------------------------------------------------------------------

def drop_qms(ref_id):
    def after(b):
        write_qms(b.qms_index, [r for r in b.draft.qms if r["ref_id"] != ref_id])
    return after


def change_qms(ref_id, **kw):
    def after(b):
        rows = [dict(r, **kw) if r["ref_id"] == ref_id else r for r in b.draft.qms]
        write_qms(b.qms_index, rows)
    return after


# ---- running one check -----------------------------------------------------------------------------------------

class Opts:
    pass


def run(b, cid, custody=True, qms=True, claim="3+C"):
    """(CheckResult, opts) of one registered check on the development package, with the options a custody run of
    `lusmid validate` sets (lusmid.cli.validate). Faster than a full validate; the full run is tested separately."""
    from lusmid.cli import _load_checks
    from lusmid.package import load
    from lusmid.registry import REGISTRY, run_check
    from lusmid.tables import clear_cache
    _load_checks()
    clear_cache()
    o = Opts()
    o.level_claimed, o.level, o.strict, o.level_notes, o.level_cap = claim, 3, False, [], None
    o.qms_index = os.path.abspath(b.qms_index) if qms else None
    o.custody_env = os.path.abspath(b.test_root) if custody else None
    o.sealed_report, o.verify_release, o.previous = None, False, None
    return run_check(REGISTRY[cid], load(b.dev_root), o), o
