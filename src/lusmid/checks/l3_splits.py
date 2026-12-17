"""Level 3 checks P3-SPL-01 to P3-SPL-05, P3-LEAK-01, P3-LAB-01 (Stage 3, P33 + P34). See build/STAGE3_DESIGN.md.

Spec rows: clause 4.6 table; R6-27 to R6-33 (6.13.3-6.13.6), R6-06a, R4-16 (severity of SPL-04, SPL-05, LAB-01),
R4-18 (LEAK-01 in a development package), R5-13 (every *_ref the checks read is listed in evidence/refs.json).
Decisions taken where the spec or the design is silent: build/spec_issues_P33.md, build/spec_issues_P34.md and
build/spec_issues_P40_B.md (review fixes B1-B8).

Public helpers: normalise_value(value, numeric, field=None) and feature_hash(parts) define the normalised feature
hash of P3-LEAK-01 (also used by P3C-SEP-01 in the custody run). CODE01-B CC-21/CC-22 (P56b X3 b, AB5): a
development package carries no test manifest; P3-LEAK-01 there reports a not-run that does not block, and the
comparison with the test records runs in the custody run (P3C-SEP-01).
"""
import datetime as dt
import decimal
import hashlib
import json
import math
import re

from .. import level2, level3, tables, values
from ..registry import Finding, NotRunNonBlocking, check
from .l2_gmp_alcoa import REVIEW_ROLES, _codelist, _codelist_for_constant
from .l3_use import _marks
from .p1_tables import Capped, _fields, _is_missing, _missing_values

R27_COLUMNS = ("record_id", "split", "split_unit_id", "physical_object_id", "reason")
OVERLAP_KINDS = ("record_id", "split_unit_id", "physical_object_id")
# P3-SPL-03 (R6-29): a preprocessing step is an aggregate normalisation when parameters.fitted_on is present,
# parameters.aggregate is true, or its kind (or parameters.method / strategy) matches one of these patterns
# (spec_issues_P40_B.md P40-B4; replaces the substring-only rule of STAGE3_DESIGN).
AGGREGATE_KINDS = ("normalis", "normaliz", "standardis", "standardiz", "z-score", "zscore", "z_score", "z score",
                   "min-max", "minmax", "min_max", "min max", "scal", "whiten", "centring", "centering")
AGGREGATE_WORDS = re.compile(r"(?<![a-z])pca(?![a-z])")
IMPUTE_STATS = ("mean", "median")
BINNING_KINDS = ("binning", "bucketis", "bucketiz", "discretis", "discretiz", "quantil")
# P3-SPL-05 (R6-06a): column names that show a review workflow even when not mapped (as P2-ALC-04)
REVIEW_COLUMNS = REVIEW_ROLES + ("approval_status", "review_state")
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".gif", ".webp", ".dcm")
MAX_PAIRS = 20


# ---- shared helpers (this module only) ------------------------------------------------------------------------

def _refs_map(pkg):
    return level2.refs(pkg)[0]


def _unlisted(refs_map, ref_id, label, rule):
    """A problem string when `ref_id` is not listed in evidence/refs.json (R5-13), else None."""
    if not isinstance(ref_id, str) or not ref_id.strip():
        return f"{label}: no pointer given ({rule})"
    if ref_id not in refs_map:
        return f"{label} {ref_id!r} is not listed in evidence/refs.json ({rule}, R5-13)"
    return None


def _data_tables_by_name(pkg):
    return {str(r.get("name")): (r, s) for r, s in level2.data_tables(pkg)}


def _split_table_names(pkg):
    """(names of the split tables, names in split.json `tables` that are not data tables). Without a readable
    split.json `tables` list every data table is a split table."""
    sp, _ = level3.split(pkg)
    dts = _data_tables_by_name(pkg)
    names = sp.get("tables") if isinstance(sp, dict) else None
    if not isinstance(names, list):
        return list(dts), []
    names = [n for n in names if isinstance(n, str)]
    return [n for n in names if n in dts], [n for n in names if n not in dts]


def _default_table(pkg):
    names = list(_data_tables_by_name(pkg))
    return names[0] if len(names) == 1 else ""


def _row_table(row, header, default):
    t = str(row.get("table", "") or "").strip() if "table" in header else ""
    return t or default


def _show(table, rid, several):
    return f"{table}/{rid}" if several else rid


def _index(pkg, resource, schema):
    """(Table, {record id: row index}, problem) for a data table; ids from the record key column (R6-27). `problem`
    is '' when the ids could be read, else why not (unreadable table or no record key column; P40-B7)."""
    t = level2.rows(pkg, resource)
    key = level3.record_key_field(schema)
    if t.error:
        return t, {}, f"the table cannot be read ({t.error}), so its records cannot be located by record key"
    col = t.column(key)
    if col is None:
        return t, {}, (f"it has no readable record key column {key!r} (single-column primaryKey, else "
                       "lusmid_record_id), so its records cannot be located")
    idx = {}
    for i, v in enumerate(col):
        if v is not None:
            idx.setdefault(str(v), i)
    return t, idx, ""


def _field(schema, name):
    for f in _fields(schema):
        if f.get("name") == name:
            return f
    return None


def _cell(t, i, col):
    if col not in t.header or i >= len(t.rows):
        return None
    j = t.header.index(col)
    r = t.rows[i]
    return r[j] if j < len(r) else None


def _blank(raw, schema, field):
    mv = _missing_values(schema, field) if field is not None else [""]
    return _is_missing(raw, mv) or (isinstance(raw, str) and not raw.strip())


def _test_records_by_table(pkg):
    out = {}
    for table, rid in level3.records_in_split(pkg, "test"):
        out.setdefault(table, []).append(rid)
    return out


def _time(v):
    """An aware datetime from RFC 3339 text with offset or from a native (Parquet) timestamp; a naive timestamp is
    not readable (no offset), as in l3_model._hitl_time_ok (P40-B1)."""
    if isinstance(v, dt.datetime):
        return v if v.tzinfo is not None and v.tzinfo.utcoffset(v) is not None else None
    return level2.parse_datetime(str(v if v is not None else "").strip())


# ---- P3-SPL-01 ------------------------------------------------------------------------------------------------

@check("P3-SPL-01", "splits.csv lists only records present in the package and assigns each record of the split "
       "tables exactly once, or lists it as unused or excluded with a reason (R6-27)", level=3)
def spl_01(pkg, opts):
    rule, where = "R6-27", level3.SPLITS
    rows, header, problems = level3.splits_rows(pkg)
    if rows is None:
        return level3.findings_from(problems, rule, where)
    c = Capped()
    dts = _data_tables_by_name(pkg)
    several = len(dts) > 1
    need = list(R27_COLUMNS) + (["table"] if several else [])
    missing = [h for h in need if h not in header]
    if missing:
        extra = ("; the table column is required when the package has more than one data table (E.4)"
                 if "table" in missing else "")
        c.add("E", f"{where} lacks required columns {missing}{extra} ({rule})", where, "columns")
        if {"record_id", "split", "table"} & set(missing):
            return c.done()
    split_names, unknown = _split_table_names(pkg)
    for n in unknown:
        c.add("E", f"split.json tables names {n!r}, which is not a data table of the package ({rule})",
              level3.SPLIT, "tables")
    ids = level3.record_ids(pkg)
    for n in split_names:
        if n not in ids:
            key = level3.record_key_field(dts[n][1])
            c.add("E", f"the records of split table {n!r} cannot be listed: it has no readable record key column "
                       f"{key!r} ({rule})", where, "key")
    present = {(t, rid) for t, rs in ids.items() for rid in rs}
    excl_rows, _ = level2.exclusions(pkg)
    default = _default_table(pkg)
    seen = {}
    for i, r in enumerate(rows):
        n = i + 2
        table = _row_table(r, header, default)
        rid = str(r.get("record_id", "") or "").strip()
        split = str(r.get("split", "") or "").strip()
        if not rid:
            c.add("E", f"row {n}: record_id is empty ({rule})", where, "empty")
            continue
        shown = _show(table, rid, several)
        key = (table, rid)
        if key not in present:
            if table not in dts:
                c.add("E", f"row {n}: table {table!r} is not a data table of the package ({rule})", where, "table")
            else:
                c.add("E", f"row {n}: record {rid!r} is not in table {table!r}; splits.csv lists only records "
                           f"present in the package ({rule})", where, "absent")
        elif table not in split_names:
            c.add("E", f"row {n}: record {shown!r} belongs to table {table!r}, which split.json does not list in "
                       f"tables ({rule}, R6-28)", where, "not-split")
        if key in seen:
            c.add("E", f"record {shown!r} is listed more than once (rows {seen[key]} and {n}); each record is "
                       f"assigned exactly once ({rule})", where, "duplicate")
        else:
            seen[key] = n
        if split not in level3.SPLIT_VALUES:
            c.add("E", f"row {n}: split {split!r} is not one of {list(level3.SPLIT_VALUES)} ({rule})", where,
                  "value")
            continue
        if split in ("unused", "excluded") and not str(r.get("reason", "") or "").strip():
            c.add("E", f"row {n}: record {shown!r} is {split} without a reason ({rule})", where, "reason")
        if split == "excluded" and not _split_exclusion(excl_rows, table, rid, len(dts)):
            c.add("E", f"row {n}: record {shown!r} is excluded at split level, but exclusions.csv has no row for "
                       f"it with exclusion_scope = split ({rule})", where, "exclusion")
    for n in split_names:
        gone = [rid for rid in ids.get(n, []) if (n, rid) not in seen]
        if gone:
            first = ", ".join(repr(x) for x in gone[:5])
            c.add("E", f"{len(gone)} records of table {n!r} are not in splits.csv (first: {first}); every record of "
                       f"a split table is assigned exactly once ({rule})", where, "missing")
    _role_splits(c, pkg, rows, header, default, several, where)
    return c.done()


def _role_splits(c, pkg, rows, header, default, several, where):
    """R4-18 (P40-B2): a development package holds train and tune only (a test row: E, it would also switch off the
    test checks); a test package holds the test split (train or tune rows: W, nothing is hidden by them)."""
    role = level3.dataset_role(pkg)
    if role == "development":
        sev, bad, what = "E", ("test",), "test"
        why = "lusmid.dataset_role is development, which holds train and tune only"
    elif role == "test":
        sev, bad, what = "W", ("train", "tune"), "train or tune"
        why = "lusmid.dataset_role is test, which holds the test split"
    else:
        return
    hit = []
    for r in rows:
        if str(r.get("split", "") or "").strip() in bad:
            rid = str(r.get("record_id", "") or "").strip()
            hit.append(_show(_row_table(r, header, default), rid, several))
    if hit:
        first = ", ".join(repr(x) for x in hit[:5])
        c.add(sev, f"{len(hit)} records are assigned to {what} (first: {first}); {why} (R4-18, R6-27)", where, "role")


def _split_exclusion(excl_rows, table, rid, n_tables):
    for e in excl_rows or []:
        if str(e.get("record_id", "") or "").strip() != rid:
            continue
        if str(e.get("exclusion_scope", "") or "").strip() != "split":
            continue
        et = str(e.get("table", "") or "").strip()
        if et == table or (not et and n_tables == 1):
            return True
    return False


# ---- P3-SPL-02 ------------------------------------------------------------------------------------------------

@check("P3-SPL-02", "No record_id, split_unit_id or physical_object_id is in more than one of train, tune and test "
       "unless split.json declares a justified overlap (R6-28)", level=3)
def spl_02(pkg, opts):
    rule, where = "R6-28", level3.SPLITS
    rows, header, problems = level3.splits_rows(pkg)
    if rows is None:
        return level3.findings_from(problems, rule, where)
    c = Capped()
    lacking = [k for k in ("split",) + OVERLAP_KINDS if k not in header]
    if lacking:
        c.add("E", f"{where} lacks columns {lacking}: overlaps across train, tune and test cannot be checked for "
                   f"them ({rule}, R6-27)", where, "columns")
        if "split" in lacking:
            return c.done()
    sp, _ = level3.split(pkg)
    justified = {}
    for o in level3.as_list(sp.get("overlaps") if isinstance(sp, dict) else None):
        if isinstance(o, dict) and isinstance(o.get("kind"), str) and isinstance(o.get("id"), str):
            justified[(o["kind"], o["id"])] = o.get("justification_ref")
    refs_map = _refs_map(pkg)
    default = _default_table(pkg)
    several = len(_data_tables_by_name(pkg)) > 1
    found = {k: {} for k in OVERLAP_KINDS}  # kind -> {(display, raw id): {split}}
    for i, r in enumerate(rows):
        split = str(r.get("split", "") or "").strip()
        if split not in level3.SPLIT_NAMES:
            continue
        table = _row_table(r, header, default)
        for kind in OVERLAP_KINDS:
            if kind not in header:
                continue
            v = str(r.get(kind, "") or "").strip()
            if not v:
                if kind == "split_unit_id":
                    c.add("E", f"row {i + 2}: split_unit_id is empty for a {split} record; overlap of split units "
                               f"cannot be checked ({rule})", where, "empty-unit")
                continue
            key = (_show(table, v, several), v) if kind == "record_id" else (v, v)
            found[kind].setdefault(key, set()).add(split)
    for kind in OVERLAP_KINDS:
        for (shown, raw), splits in found[kind].items():
            if len(splits) < 2:
                continue
            names = [s for s in level3.SPLIT_NAMES if s in splits]
            if (kind, raw) in justified:
                p = _unlisted(refs_map, justified[(kind, raw)], f"justification of the declared {kind} overlap "
                                                                 f"{raw!r}", rule)
                if p:
                    c.add("E", p, level3.SPLIT, "justification")
                continue
            c.add("E", f"{kind} {shown!r} is in {' and '.join(names)}; no justified overlap is declared in "
                       f"split.json ({rule})", where, kind)
    _dataset_hash(c, pkg, sp, rule)
    return c.done()


def _dataset_hash(c, pkg, sp, rule):
    """P53-B1: split.json dataset_hash is recomputed (SPEC_CORRECTIONS R3: sha256 of the sorted '<sha256>  <path>'
    lines over the split tables). Only where the split tables are the ones split: in a development or sealed test
    package they were filtered by `lusmid seal`, and the set run checks them against the hashes recorded in set.json
    (P3C-SEP-01)."""
    if not isinstance(sp, dict) or level3.dataset_role(pkg) in ("development", "test"):
        return
    want = sp.get("dataset_hash")
    if not isinstance(want, str):
        return  # schema problem, reported by the split.json readers
    files = level3.split_table_files(pkg)
    if not files or any(h is None for _p, h in files):
        return  # a missing table file is reported by the Level 1 checks
    got = level3.list_hash(files)
    if want.lower() != got:
        c.add("E", f"split.json dataset_hash {want[:12]}... does not match the split tables: the sha256 of the sorted "
                   f"'<sha256>  <path>' lines over {len(files)} split table file(s) is {got[:12]}...; the data "
                   f"changed after the split was recorded, or the hash was never taken over them ({rule})",
              level3.SPLIT, "dataset-hash")


# ---- P3-SPL-03 ------------------------------------------------------------------------------------------------

@check("P3-SPL-03", "split_before_training: the split precedes training and every aggregate normalisation; "
       "captured_after_training: every test record was created after the bound model's training ended "
       "(R6-28, R6-29)", level=3)
def spl_03(pkg, opts):
    sp, problems = level3.split(pkg)
    if sp is None or problems:
        return level3.findings_from(problems, "R6-28", level3.SPLIT)
    method = sp.get("method")
    if method == "split_before_training":
        return _before_training(pkg, sp)
    return _after_training(pkg, sp)


def _bindings(pkg, rule):
    rows, _, problems = level3.model_bindings(pkg)
    if rows is None:
        return None, [Finding("E", f"{p}: the split order cannot be shown ({rule})", level3.MODEL_BINDINGS)
                      for p in problems]
    return rows, []


def _before_training(pkg, sp):
    out = []
    split_at = _time(sp.get("split_at"))
    if split_at is None:
        return [Finding("E", f"split.json split_at {sp.get('split_at')!r} is not a real RFC 3339 time (R6-28)",
                        level3.SPLIT)]
    rows, f = _bindings(pkg, "R6-28")
    out += f
    starts = [(t, r) for r in rows or [] for t in [_time(r.get("training_started_at"))] if t is not None]
    if starts:
        first, r = min(starts, key=lambda x: x[0])
        if not split_at < first:
            out.append(Finding("E", f"split_at {sp.get('split_at')} is not earlier than the earliest "
                                    f"training_started_at {r.get('training_started_at')} (model "
                                    f"{r.get('model_id')} {r.get('model_version')}); the split precedes training "
                                    "(R6-28)", level3.SPLIT))
    pre, pprobs = level2.preprocessing(pkg)
    if pre is None:
        out += [Finding("E", f"{p}: the split cannot be shown to precede aggregate normalisation (R6-29)",
                        level2.PREPROCESSING) for p in pprobs]
        return out
    prov, _ = level2.provenance(pkg)
    acts = {a.get("id"): a for a in level3.as_list(prov.get("activities") if isinstance(prov, dict) else None)
            if isinstance(a, dict)}
    stepped = set()
    for step in level3.as_list(pre.get("steps") if isinstance(pre, dict) else None):
        if not isinstance(step, dict) or not _is_aggregate(step):
            continue
        sid, aid = step.get("id"), step.get("activity")
        if isinstance(aid, str):
            stepped.add(aid)
        act = acts.get(aid)
        started = _time(act.get("started_at")) if isinstance(act, dict) else None
        if started is None:
            why = "names no provenance activity" if act is None else "has an activity without a readable started_at"
            out.append(Finding("E", f"aggregate normalisation step {sid!r} {why} ({aid!r}): the split cannot be "
                                    "shown to precede it (R6-29)", level2.PREPROCESSING))
        elif not split_at <= started:
            out.append(Finding("E", f"aggregate normalisation step {sid!r} (activity {aid!r}) started at "
                                    f"{act.get('started_at')}, before split_at {sp.get('split_at')}; the split "
                                    "precedes any aggregate normalisation (R6-29)", level2.PREPROCESSING))
    # P53-B2: P3-SPL-03 covers "every aggregate normalisation step in provenance", not only the steps that
    # preprocessing.json lists: an aggregate activity on the lineage of the split tables must also start at or
    # after split_at.
    for aid, act in _lineage_activities(pkg, acts):
        if aid in stepped or not _is_aggregate(_activity_as_step(act)):
            continue
        started = _time(act.get("started_at"))
        if started is None:
            out.append(Finding("E", f"provenance activity {aid!r} is an aggregate normalisation on the lineage of the "
                                    f"split tables without a readable started_at: the split cannot be shown to "
                                    f"precede it (R6-29)", level2.PROVENANCE))
        elif not split_at <= started:
            out.append(Finding("E", f"provenance activity {aid!r} is an aggregate normalisation on the lineage of the "
                                    f"split tables and started at {act.get('started_at')}, before split_at "
                                    f"{sp.get('split_at')}; the split precedes any aggregate normalisation "
                                    f"(R6-29)", level2.PROVENANCE))
    return out


def _activity_as_step(act):
    """A provenance activity seen as a preprocessing step for _is_aggregate: its activity_type stands for the kind."""
    return {"kind": act.get("activity_type"), "parameters": act.get("parameters")}


def _entities(items):
    return {str(e.get("entity")) for e in level3.as_list(items) if isinstance(e, dict) and e.get("entity")}


def _lineage_activities(pkg, acts):
    """[(activity id, activity)] of the provenance activities on the lineage of the split tables (P53-B2): those
    that generated a split table's file, and, transitively, those that generated an entity such an activity used."""
    names, _ = _split_table_names(pkg)
    dts = _data_tables_by_name(pkg)
    wanted = set()
    for n in names:
        p = dts[n][0].get("path")
        wanted.update(str(x) for x in (p if isinstance(p, list) else [p]) if isinstance(x, str))
    found = {}
    grew = True
    while grew:
        grew = False
        for aid, act in acts.items():
            if aid in found or not isinstance(act, dict):
                continue
            if _entities(act.get("generated")) & wanted:
                found[aid] = act
                wanted |= _entities(act.get("used"))
                grew = True
    return [(aid, act) for aid, act in acts.items() if aid in found]


def _is_aggregate(step):
    """True when a preprocessing step is an aggregate normalisation (fitted on the data) for R6-29 (P40-B4):
    parameters.fitted_on present, parameters.aggregate true, or the kind / parameters.method / parameters.strategy
    names a data-fitted transform (normalisation, standardisation, z-score, min-max, scaling, PCA, whitening,
    centring, mean or median imputation, binning or discretisation without fixed edges). parameters.aggregate false
    does not override a matching kind (a declaration cannot switch the check off)."""
    params = step.get("parameters") if isinstance(step.get("parameters"), dict) else {}
    if params.get("aggregate") is True or params.get("fitted_on") not in (None, ""):
        return True
    text = " ".join(str(x).lower() for x in (step.get("kind"), params.get("method"), params.get("strategy"))
                    if isinstance(x, str))
    if any(k in text for k in AGGREGATE_KINDS) or AGGREGATE_WORDS.search(text):
        return True
    if "imput" in text and any(s in text for s in IMPUTE_STATS):
        return True
    if any(k in text for k in BINNING_KINDS):
        fixed = any(isinstance(params.get(k), list) for k in ("edges", "bins", "bin_edges", "thresholds"))
        return not fixed
    return False


def _created_col(schema):
    amap = schema.get("lusmid:alcoaMap")
    v = amap.get("recorded_at") if isinstance(amap, dict) else None
    if isinstance(v, str) and v:
        return v
    for f in _fields(schema):
        if f.get("lusmid:alcoa") == "recorded_at" and isinstance(f.get("name"), str):
            return f["name"]
    return None


def _after_training(pkg, sp):
    c = Capped()
    rule = "R6-28"
    mid, mver = sp.get("model_id"), sp.get("model_version")
    if not mid:
        return [Finding("E", "split.json method captured_after_training names no model_id: the bound model version "
                             f"is unknown, so test records cannot be shown to postdate its training ({rule})",
                        level3.SPLIT)]
    rows, f = _bindings(pkg, rule)
    if f:
        return f
    ends = []
    for r in rows:
        if str(r.get("model_id", "")).strip() != mid:
            continue
        if mver and str(r.get("model_version", "")).strip() != mver:
            continue
        t = _time(r.get("training_ended_at"))
        if t is not None:
            ends.append((t, r))
    shown_model = f"{mid} {mver}" if mver else mid
    if not ends:
        return [Finding("E", f"model_bindings.csv has no readable training_ended_at for model {shown_model}: test "
                             f"records cannot be shown to postdate its training ({rule})", level3.MODEL_BINDINGS)]
    last, lr = max(ends, key=lambda x: x[0])
    dts = _data_tables_by_name(pkg)
    for table, rids in _test_records_by_table(pkg).items():
        if table not in dts:
            continue
        res, schema = dts[table]
        where = str(res.get("path"))
        col = _created_col(schema)
        if col is None:
            c.add("E", f"table {table!r} has no creation-time field (alcoaMap recorded_at or a field with "
                       f"lusmid:alcoa = recorded_at): its {len(rids)} test records cannot be shown to be captured "
                       f"after training ({rule})", where, "no-field")
            continue
        t, idx, kp = _index(pkg, res, schema)
        if kp:
            c.add("E", f"table {table!r}: {kp}; its {len(rids)} test records cannot be shown to be captured after "
                       f"training ({rule}, R6-27)", where, "key")
            continue
        for rid in rids:
            i = idx.get(rid)
            if i is None:
                continue  # P3-SPL-01 reports records not in the table
            created = _time(_cell(t, i, col))
            if created is None:
                c.add("E", f"test record {rid!r} has no readable creation time in {col!r}: it cannot be shown to be "
                           f"captured after training ({rule})", where, "no-time")
            elif not created > last:
                c.add("E", f"test record {rid!r} was created at {_cell(t, i, col)}, not after the latest "
                           f"training_ended_at {lr.get('training_ended_at')} of model {shown_model} ({rule})",
                      where, "early")
    return c.done()


# ---- P3-SPL-04 ------------------------------------------------------------------------------------------------

@check("P3-SPL-04", "Every declared subgroup value has at least min_test_n test records unless an SME justification "
       "is recorded (R6-31; W when non_critical, R4-16)", level=3)
def spl_04(pkg, opts):
    rule = "R6-31"
    iu, iprobs = level3.intended_use(pkg)
    if iu is None:
        return level3.findings_from(iprobs, rule, level3.INTENDED_USE)
    rows, _, sprobs = level3.splits_rows(pkg)
    if rows is None:
        return level3.findings_from(sprobs, rule, level3.SPLITS)
    sev = level3.crit_sev(pkg)
    refs_map = _refs_map(pkg)
    members = [pkg]
    whole = level3.dataset_role(pkg) == "development"
    if whole:
        # P53-B4: in the development package of a set (scoping.SET_WHOLE_CHECKS) the check runs on the whole set:
        # subgroup values from both members, test records from the sealed test package (custody run only)
        from .. import level3c
        sealed = level3c.sealed_package(opts)
        srows, _, ssprobs = level3.splits_rows(sealed)
        if srows is None:
            return level3.findings_from([f"sealed test package: {p}" for p in ssprobs], rule, level3.SPLITS)
        members.append(sealed)
    out = []
    for sg in level3.subgroups(pkg):
        gid = sg["id"]
        just = sg.get("justification_ref")
        if just is not None:
            p = _unlisted(refs_map, just, f"subgroup {gid!r} justification_ref", rule)
            if p:
                out.append(Finding("E", p, level3.INTENDED_USE))
            continue  # a recorded SME justification covers the subgroup
        n_min = sg.get("min_test_n")
        if not isinstance(n_min, int) or isinstance(n_min, bool):
            out.append(Finding(sev, f"subgroup {gid!r} has no integer min_test_n ({rule})", level3.INTENDED_USE))
            continue
        counts, marked = {}, False
        for m in members:
            got = _subgroup_test_counts(m, gid, sev, rule, out, "sealed test package: " if m is not pkg else "")
            if got is not None:
                marked = True
                for v, n in got.items():
                    counts[v] = counts.get(v, 0) + n
        if not marked:
            out.append(Finding(sev, f"subgroup {gid!r}: no column of the split tables is marked lusmid:subgroup = "
                                    f"{gid!r}, so its test records cannot be counted ({rule}, R6-26)",
                               level3.INTENDED_USE))
            continue
        scope = " in the package set (development and sealed test package)" if whole else ""
        for v in sorted(counts):
            n = counts[v]
            if n == 0:
                out.append(Finding(sev, f"subgroup {gid} value {v} has no test records{scope} (empty subgroup; "
                                        f"min_test_n {n_min}) and no SME justification is recorded ({rule})",
                                   level3.SPLITS))
            elif n < n_min:
                out.append(Finding(sev, f"subgroup {gid} value {v} has {n} test records{scope}, below min_test_n "
                                        f"{n_min}, and no SME justification is recorded ({rule})", level3.SPLITS))
    return out


def _subgroup_test_counts(pkg, gid, sev, rule, out, label=""):
    """{subgroup value: number of test records} over the split tables of `pkg` (every value that occurs in any
    record, so a value without test records counts 0), or None when no split-table column is marked for `gid`.
    Each record is counted once, by the first column marked for the subgroup, as P3-COV-01 does (P53-B8; a second
    marked column would count every record twice). Unreadable tables are reported into `out`."""
    split_of = level3.split_of(pkg)
    dts = _data_tables_by_name(pkg)
    names, _ = _split_table_names(pkg)
    counts, marked = {}, False
    for name in names:
        res, schema = dts[name]
        cols = [f for f in _fields(schema) if gid in _marks(f) and isinstance(f.get("name"), str)]  # P40-B3
        if not cols:
            continue
        marked = True
        f = cols[0]  # P53-B8: one column per record, the first marked (as P3-COV-01; P3-SUB-01 warns on more)
        t, idx, kp = _index(pkg, res, schema)
        if kp:
            out.append(Finding(sev, f"{label}subgroup {gid!r}: table {name!r}: {kp}; its test records cannot be "
                                    f"counted ({rule}, R6-27)", str(res.get("path"))))
            continue
        for rid, i in idx.items():
            raw = _cell(t, i, f["name"])
            if _blank(raw, schema, f):
                continue
            v = str(raw).strip()
            counts.setdefault(v, 0)
            if split_of.get((name, rid)) == "test":
                counts[v] += 1
    return counts if marked else None


# ---- P3-SPL-05 ------------------------------------------------------------------------------------------------

def _review_workflow(schema):
    """True when a table declares a review workflow (R6-06a): a review role in lusmid:alcoaMap or as a field's
    lusmid:alcoa, lusmid:reviewState, or a column named after a review role (as P2-ALC-04)."""
    amap = schema.get("lusmid:alcoaMap")
    if isinstance(amap, dict) and any(k in amap for k in REVIEW_ROLES):
        return True
    if "lusmid:reviewState" in schema:
        return True
    for f in _fields(schema):
        if f.get("lusmid:alcoa") in REVIEW_ROLES or f.get("name") in REVIEW_COLUMNS:
            return True
    return False


def _spl05_applies(pkg):
    """P40-B5: R6-06a is MUST "where the source has a review workflow"; with no review role declared in any split
    table there is nothing to check."""
    names, _ = _split_table_names(pkg)
    dts = _data_tables_by_name(pkg)
    if any(_review_workflow(dts[n][1]) for n in names if isinstance(dts[n][1], dict)):
        return True, ""
    return False, ("no review workflow declared (R6-06a): no split table maps a review role, declares "
                   "lusmid:reviewState or has a review-status column")


@check("P3-SPL-05", "Test records have a final review status, or a recorded SME justification covers them "
       "(R6-06a; W when non_critical, R4-16)", level=3, applies=_spl05_applies)
def spl_05(pkg, opts):
    rule = "R6-06a"
    rows, _, sprobs = level3.splits_rows(pkg)
    if rows is None:
        return level3.findings_from(sprobs, rule, level3.SPLITS)
    sev = level3.crit_sev(pkg)
    sp, _ = level3.split(pkg)
    just = sp.get("review_justification_ref") if isinstance(sp, dict) else None
    out = []
    covered = False
    if just is not None:
        p = _unlisted(_refs_map(pkg), just, "split.json review_justification_ref", rule)
        if p:
            out.append(Finding("E", p, level3.SPLIT))
        else:
            covered = True
    dts = _data_tables_by_name(pkg)
    for table, rids in sorted(_test_records_by_table(pkg).items()):
        if table not in dts:
            continue
        res, schema = dts[table]
        if not _review_workflow(schema):
            continue  # P40-B5: this table declares no review workflow
        where = str(res.get("path"))
        not_final, problem = _not_final(pkg, res, schema, rids)
        if problem:
            out.append(Finding(sev, f"table {table!r}: {problem}", where))
            continue
        if not_final and not covered:
            first = ", ".join(f"{rid!r} ({'empty' if v is None else repr(v)})" for rid, v in not_final[:5])
            out.append(Finding(sev, f"{len(not_final)} test records of table {table!r} have no final review status "
                                    f"(first: {first}) and no recorded SME justification covers them "
                                    f"(split.json review_justification_ref) ({rule})", where))
    return out


def _not_final(pkg, res, schema, rids):
    """([(record id, value)] of test records whose review status is not final, problem or '')."""
    amap = schema.get("lusmid:alcoaMap")
    mapped = amap.get("review_status") if isinstance(amap, dict) else None
    if isinstance(mapped, dict) and "constant" in mapped:
        final, problem = _codelist_for_constant(pkg, mapped)
        if final is None:
            return [], problem
        val = str(mapped["constant"])
        return ([] if final.get(val, False) else [(rid, val) for rid in rids]), ""
    col = mapped if isinstance(mapped, str) and mapped else None
    f = _field(schema, col) if col else _field(schema, "review_status")
    if f is None:
        if schema.get("lusmid:reviewState") == "all_final":
            return [], ""
        return [], ("no review-status field (alcoaMap review_status or a field named review_status) and the table "
                    "does not declare lusmid:reviewState = all_final: the review status of its test records cannot "
                    "be shown (R6-06a)")
    final, problem = _codelist(pkg, schema, f)
    if final is None:
        return [], problem
    t, idx, kp = _index(pkg, res, schema)
    if kp:
        return [], f"{kp}; the review status of its {len(rids)} test records cannot be shown (R6-06a, R6-27)"
    out = []
    for rid in rids:
        i = idx.get(rid)
        if i is None:
            continue
        raw = _cell(t, i, f["name"])
        val = None if _blank(raw, schema, f) else str(raw).strip()
        if val is None or not final.get(val, False):
            out.append((rid, val))
    return out, ""


# ---- P3-LEAK-01 -----------------------------------------------------------------------------------------------

def normalise_value(value, numeric, field=None):
    """One feature value for the normalised feature hash (P3-LEAK-01, STAGE3_DESIGN 6; P40-B6), the same for a CSV
    cell and a native Parquet value:
    - text is first parsed with the Table Schema `field` when given (CSV: the field type, incl. trueValues /
      falseValues); a cell that does not parse stays text;
    - missing: ''; booleans: 'true' / 'false';
    - date-times: aware as UTC ISO 8601 with 'Z' (2026-10-01T10:00:00Z); naive left as ISO text; dates: ISO;
    - numbers (int, float, decimal; text when `numeric`): rounded to 6 significant digits, then repr(float), so
      1 == 1.0 -> '1.0' and -0.0 -> '0.0';
    - other values: text trimmed and case-folded."""
    if value is None:
        return ""
    if isinstance(value, str) and isinstance(field, dict) and field.get("type") not in (None, "any", "string"):
        try:
            ok, typed, _ = values.parse(field, value.strip())
        except Exception:  # noqa: BLE001 - a malformed field definition leaves the value as text
            ok = False
        if ok and typed is not None and not isinstance(typed, str):
            value = typed
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, dt.datetime):
        if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
            return value.isoformat()
        return value.astimezone(dt.timezone.utc).replace(tzinfo=None).isoformat() + "Z"
    if isinstance(value, dt.date):
        return value.isoformat()
    if numeric or isinstance(value, (int, float, decimal.Decimal)):
        try:
            x = float(str(value).strip()) if isinstance(value, str) else float(value)
        except (TypeError, ValueError, OverflowError):
            x = None
        if x is not None and math.isfinite(x):
            x = float(f"{x:.6g}")
            return repr(0.0 if x == 0 else x)
    return str(value).strip().casefold()


def feature_hash(parts):
    """sha256 (hex) of the normalised values in the declared input_features order, serialised as a compact JSON
    array of strings in UTF-8 (spec_issues_P34.md P34-1)."""
    text = json.dumps([str(p) for p in parts], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def record_hashes(pkg, features):
    """({(table, record_id): hash}, [tables that hold none of the features])."""
    out, skipped, _ = _record_hashes(pkg, features)
    return out, skipped


def _record_hashes(pkg, features):
    """record_hashes plus [(table, problem)] for split tables whose records cannot be located (P40-B7)."""
    out, skipped, problems = {}, [], []
    names, _ = _split_table_names(pkg)
    dts = _data_tables_by_name(pkg)
    for name in names:
        res, schema = dts[name]
        t, idx, kp = _index(pkg, res, schema)
        if t.error:
            problems.append((name, kp))
            continue
        cols = [(f, _field(schema, f)) for f in features]
        if not any(f in t.header for f, _ in cols):
            skipped.append(name)
            continue
        if kp:
            problems.append((name, kp))
            continue
        for rid, i in idx.items():
            parts = []
            for f, fd in cols:
                raw = _cell(t, i, f)
                if fd is not None and _is_missing(raw, _missing_values(schema, fd)):
                    raw = None
                numeric = fd is not None and fd.get("type") in ("number", "integer")
                parts.append(normalise_value(raw, numeric, fd))
            out[(name, rid)] = feature_hash(parts)
    return out, skipped, problems


def _image_resources(pkg):
    out = []
    for r in pkg.resources:
        if not isinstance(r, dict):
            continue
        if str(r.get("mediatype", "")).lower().startswith("image/"):
            out.append(str(r.get("path") or r.get("name")))
        elif r.get("lusmid:role") == "fileset-index":
            t = tables.read(pkg, r)
            if t.error:
                continue
            paths = [str(v).lower() for v in t.column("path") or [] if v is not None]
            types = [str(v).lower() for v in t.column("mediatype") or [] if v is not None]
            if any(p.endswith(IMAGE_EXT) for p in paths) or any(m.startswith("image/") for m in types):
                out.append(str(r.get("path") or r.get("name")))
    return out


@check("P3-LEAK-01", "Leakage heuristics: near-duplicate rows across train/tune and test by normalised feature hash; "
       "perceptual-hash duplicate images (R6-32, warnings)", level=3)
def leak_01(pkg, opts):
    rule = "R6-32"
    if level3.dataset_role(pkg) == "development":  # CC-21, CC-22 (R4-18, 6.13.5, 6.14.1)
        raise NotRunNonBlocking("development package: it carries no test data and no test manifest, so the near-"
                                "duplicate comparison with the test records runs in the custody run of the package set "
                                "(P3C-SEP-01); this not-run does not block the level (R4-18, R6-32)")
    out = []
    images = _image_resources(pkg)
    if images:
        out.append(Finding("W", f"perceptual-hash comparison not run: no imaging library (R6-32); image resources: "
                                f"{', '.join(images[:5])}", images[0]))
    rows, _, sprobs = level3.splits_rows(pkg)
    if rows is None:
        out += [Finding("W", f"{p}: the near-duplicate row comparison was not run ({rule})", level3.SPLITS)
                for p in sprobs]
        return out
    features = level3.input_features(pkg)
    if not features:
        out.append(Finding("W", "intended_use.json lists no input_features: the near-duplicate row comparison was "
                                f"not run ({rule})", level3.INTENDED_USE))
        return out
    hashes, skipped, kprobs = _record_hashes(pkg, features)
    dts = _data_tables_by_name(pkg)
    for name, kp in kprobs:
        out.append(Finding("W", f"table {name!r}: {kp}; its records were left out of the near-duplicate row "
                                f"comparison ({rule}, R6-27)", str(dts[name][0].get("path"))))
    if not hashes:
        if not kprobs:
            out.append(Finding("W", "no split table has a column named after an input feature: the near-duplicate "
                                    f"row comparison was not run ({rule})", level3.SPLITS))
        return out
    split_of = level3.split_of(pkg)
    several = len(dts) > 1
    dev = {}
    for k, h in hashes.items():
        if split_of.get(k) in ("train", "tune"):
            dev.setdefault(h, []).append(k)
    n_test = sum(1 for k in hashes if split_of.get(k) == "test")
    # P40-B8: a full package needs both sides. A test package holds the test split only (R4-18): its comparison with
    # train/tune runs in the custody run (P3C-SEP-01), so it warns only with no test records.
    test_role = level3.dataset_role(pkg) == "test"
    if not n_test or (not dev and not test_role):
        lacking = " and ".join(x for x, n in (("train/tune", len(dev) or test_role), ("test", n_test)) if not n)
        out.append(Finding("W", f"nothing to compare: the split tables hold no {lacking} records with input "
                                f"features, so the near-duplicate row comparison across train/tune and test found "
                                f"no pairs to compare ({rule})", level3.SPLITS))
    pairs = []
    for k, h in sorted(hashes.items()):
        if split_of.get(k) != "test":
            continue
        for d in dev.get(h, []):
            pairs.append(f"test {_show(*k, several)} ~ {split_of[d]} {_show(*d, several)}")
    if pairs:
        listed = "; ".join(pairs[:MAX_PAIRS]) + (f"; and {len(pairs) - MAX_PAIRS} more" if len(pairs) > MAX_PAIRS
                                                 else "")
        out.append(Finding("W", f"{len(pairs)} near-duplicate record pairs across train/tune and test by normalised "
                                f"feature hash: {listed}. Only the split design can establish independence ({rule})",
                           level3.SPLITS))
    return out


# ---- P3-LAB-01 ------------------------------------------------------------------------------------------------

@check("P3-LAB-01", "Every test label has a verification method, a label batch with at least one verifier who is "
       "not a labeller, and an agreement statistic where several experts labelled (R6-33; W when non_critical, "
       "R4-16)", level=3)
def lab_01(pkg, opts):
    rule, where = "R6-33", level3.LABELS
    lab, problems = level3.labels(pkg)
    if lab is None:
        return level3.findings_from(problems, rule, where)
    sev = level3.crit_sev(pkg)
    c = Capped()
    for p in problems:
        c.add(sev, f"{p} ({rule})", where, "schema")
    if not isinstance(lab, dict):
        return c.done()
    refs_map = _refs_map(pkg)
    for key in ("procedure_ref", "labeller_qualification_ref"):
        if key in lab:
            p = _unlisted(refs_map, lab.get(key), f"labels.json {key}", rule)
            if p:
                c.add("E", p, where, "ref")
    dts = _data_tables_by_name(pkg)
    tests = _test_records_by_table(pkg)
    for n, entry in enumerate(level3.as_list(lab.get("labels"))):
        if not isinstance(entry, dict):
            continue
        label = entry.get("field")
        name = f"label {label!r}"
        cols = {}
        for k in ("field", "batch_field", "synthetic_field"):
            v = entry.get(k)
            if v is None and k == "synthetic_field":
                continue
            tab, _, col = str(v or "").partition(".")
            if tab not in dts:
                c.add(sev, f"{name}: {k} {v!r} names no data table of the package ({rule})", where, "field")
                continue
            if _field(dts[tab][1], col) is None:
                c.add(sev, f"{name}: {k} {v!r} names no field of table {tab!r} ({rule})", where, "field")
                continue
            cols[k] = (tab, col)
        method = entry.get("verification_method")
        if not method:
            c.add(sev, f"{name} has no verification_method ({rule})", where, "method")
        elif method == "other_justified":
            p = _unlisted(refs_map, entry.get("justification_ref"),
                          f"{name}: verification_method other_justified justification_ref", rule)
            if p:
                c.add("E" if entry.get("justification_ref") else sev, p, where, "justification")
        if "field" not in cols or "batch_field" not in cols:
            continue
        tab, bcol = cols["batch_field"]
        if cols["field"][0] != tab:
            c.add(sev, f"{name}: field and batch_field are in different tables ({rule})", where, "field")
            continue
        batches = {b.get("id"): b for b in level3.as_list(entry.get("batches")) if isinstance(b, dict)}
        res, schema = dts[tab]
        t, idx, kp = _index(pkg, res, schema)
        if kp and tests.get(tab):
            c.add(sev, f"{name}: table {tab!r}: {kp}; the label batches of its {len(tests[tab])} test records cannot "
                       f"be checked ({rule}, R6-27)", str(res.get("path")), "key")
            continue
        bfield = _field(schema, bcol)
        used = {}
        for rid in tests.get(tab, []):
            i = idx.get(rid)
            if i is None:
                continue
            raw = _cell(t, i, bcol)
            if _blank(raw, schema, bfield):
                c.add(sev, f"{name}: test record {rid!r} has no label verification batch ID in {bcol!r} ({rule})",
                      str(res.get("path")), "no-batch")
                continue
            bid = str(raw).strip()
            if bid not in batches:
                c.add(sev, f"{name}: test record {rid!r} names label batch {bid!r}, which labels.json does not list "
                           f"for this label ({rule})", where, "unknown-batch")
                continue
            used[bid] = used.get(bid, 0) + 1
        for bid in sorted(used):
            b = batches[bid]
            labellers = {str(x).strip() for x in level3.as_list(b.get("labellers")) if isinstance(x, str)}
            verifiers = {str(x).strip() for x in level3.as_list(b.get("verifiers")) if isinstance(x, str)}
            if not verifiers - labellers:
                c.add(sev, f"{name}: label batch {bid!r} ({used[bid]} test records) has no verifier who is not a "
                           f"labeller ({rule})", where, "verifier")
            if len(labellers) >= 2 and not isinstance(b.get("agreement"), dict):
                c.add(sev, f"{name}: label batch {bid!r} was labelled by {len(labellers)} experts but reports no "
                           f"agreement statistic ({rule})", where, "agreement")
            refs = [("equipment_ref", b.get("equipment_ref"))] if b.get("equipment_ref") is not None else []
            refs += [("adjudication_refs", r) for r in level3.as_list(b.get("adjudication_refs"))]
            for k, r in refs:
                p = _unlisted(refs_map, r, f"{name}: label batch {bid!r} {k}", rule)
                if p:
                    c.add("E", p, where, "ref")
    return c.done()

