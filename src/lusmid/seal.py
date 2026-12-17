"""`lusmid seal` (module C, R6-43, R4-19): split a full Level 3 package into a development package and a sealed test
package, both bound to the same evidence/split.json hash. Build decisions: build/spec_issues_P42.md (P43 rows),
build/STAGE4_DESIGN.md section 3.

    seal_set(package, dev_out, test_out, code_ref=None) -> dict

What moves where (records are assigned by evidence/splits.csv; every split-table record must be listed there):
- **Split data tables** (split.json `tables`, else every data table): the development package keeps the rows of
  train, tune, unused and excluded records; the sealed test package keeps the test rows. CSV rows are copied byte for
  byte (header and line ends kept); Parquet tables are filtered with pyarrow. Other data tables, code lists and every
  file not named below are copied unchanged to both members (P3C-SEP-01 hashes every development data table, so a
  non-split table holding test rows fails the set).
- **FileSet indexes** (R5-37): the development package drops the index rows that name a test record (a record
  column, or the record ID in the file path: level3c.fileset_row_keys) and does not receive their files; the sealed
  test package keeps the whole FileSet (P49-A1).
- **evidence/hitl_log.parquet** and **evidence/retention_inputs.csv**: the development package drops the rows that
  name a test record (retention_inputs: or a test split unit / physical object); the sealed test package keeps all
  rows (P49-A4, P47-2). What was withheld is logged in the seal activity's parameters
  (`withheld_from_development`) and returned in the summary.
- **--code-ref** (code_ref): a listed change_control or validation_report pointer written into the seal activity's
  code reference (P1-LIN-02; P47-5). Output folders may not lie inside the package or inside each other.
- **evidence/splits.csv**: each member keeps the rows of its own records (no test IDs in the development package).
- **quality.json**: coverage entries of the other member's splits are dropped (the counts of a split do not change,
  since a split goes whole to one member); recomputable quality claims (P1-QUA-02) are recomputed on the member's
  rows and their `result` updated when it differs by more than the tolerance.
- **provenance.json**: a `lusmid seal` activity is added that used the full package's files (by sha256) and generated
  the member's files; earlier `generated` items naming a file the seal changed are renamed
  '<full package name>:<path>' so the hash chain reaches the descriptor (R9-03); the transfer counts and control
  totals are recomputed for the member over transfer.resources, else over every data table as P1-XFR-01 counts
  them (P47-4; the full package's transfer block is kept in the activity's parameters).
- **exclusions.csv**: the development package drops rows that name a test record.
- **evidence/retention.json**: the development package drops `physical_test_object_sets` (their IDs are test IDs).
- **evidence/predictions.parquet** (test record IDs): sealed test package only. **evidence/test_usage_log.csv**:
  both. A test manifest or set.json in the input is not copied.
- **Decision files** (intended_use.json, labels.json, split.json) and every other evidence file are copied unchanged,
  so their QMS binding (R6-13) and the shared split.json hash hold.
- **Descriptor**: name '<name>-development' / '<name>-sealed-test', title suffix, dataset_role development / test,
  level_claimed 3+C (the card's lusmid_level_claimed line follows); dataset_version is kept (one dataset version,
  two members; model_bindings.csv `self` rows stay valid).
- The development package gets no test manifest (CODE01-B CC-21, P56b X3 b: a list of the test rows' feature hashes
  allows membership inference; every development-vs-test comparison runs in the custody run, P3C-SEP-01). It gets
  evidence/set.json (sealed test package name and sealed hash, split.json sha256, number of test records, and `split_tables`: the split table hashes of the full package
  and of each member, P53-B1). The sealed test package's seal activity records the development split table hashes
  in its parameters (`development_split_tables`), so the sealed hash binds them.
- Both members are rebuilt with lusmid.build (views, sizes, hashes); the sealed test package first, since set.json
  carries its hash. Same input -> byte-identical outputs (no clock is read).
"""
import copy
import io
import json
import os
import re
import shutil

from . import __version__, level2, level3, tables
from .build import build, write_descriptor
from .canonical import sha256_bytes
from .package import load
from .package import resource_list

DEV, TEST = "development", "test"
SET = "evidence/set.json"
TEST_MANIFEST = "evidence/test_manifest_hashes.csv"
PREDICTIONS = "evidence/predictions.parquet"
QUALITY = level2.QUALITY
PROVENANCE = level2.PROVENANCE
RETENTION = level2.RETENTION
EXCLUSIONS = level2.EXCLUSIONS
README = "README.md"
SEAL_AGENT = {"id": "svc-lusmid-seal", "kind": "system", "role": "sealer"}


class SealError(ValueError):
    """The input cannot be sealed (the message says why); nothing usable was written."""


def _json_bytes(obj):
    return (json.dumps(obj, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def _csv_records(text, quote='"'):
    """Raw CSV records (each with its line end) of `text`, split at line ends outside quotes (RFC 4180)."""
    out, start, inq, i, n = [], 0, False, 0, len(text)
    while i < n:
        c = text[i]
        if c == quote:
            inq = not inq
        elif not inq and c in "\r\n":
            if c == "\r" and i + 1 < n and text[i + 1] == "\n":
                i += 1
            out.append(text[start:i + 1])
            start = i + 1
        i += 1
    if start < n:
        out.append(text[start:])
    return out


def _filter_csv(raw, keep_rows, quote='"'):
    """CSV bytes with only the data rows whose index is in `keep_rows` (header and bytes kept)."""
    text = raw.decode("utf-8")
    bom = ""
    if text.startswith("﻿"):
        bom, text = "﻿", text[1:]
    recs = _csv_records(text, quote)
    if not recs:
        return raw
    kept = [r for i, r in enumerate(recs[1:]) if i in keep_rows]
    # the file's last record may have no line end; when another record follows it in the output it gets one
    end = "\r\n" if recs[0].endswith("\r\n") else ("\n" if recs[0].endswith("\n") else "")
    fixed = []
    for j, r in enumerate(kept):
        if j < len(kept) - 1 and not r.endswith(("\n", "\r")):
            r = r + (end or "\n")
        fixed.append(r)
    return (bom + recs[0] + "".join(fixed)).encode("utf-8")


def _filter_parquet(full, keep_rows):
    import pyarrow as pa
    import pyarrow.parquet as pq
    t = pq.read_table(full)
    mask = pa.array([i in keep_rows for i in range(t.num_rows)], type=pa.bool_())
    meta = pq.ParquetFile(full).metadata
    comp = "NONE"
    if meta.num_row_groups and meta.num_columns:
        comp = meta.row_group(0).column(0).compression or "NONE"
    # the metadata names some codecs differently from write_table (an uncompressed file reads 'UNCOMPRESSED')
    comp = {"UNCOMPRESSED": "NONE", "LZ4_RAW": "LZ4"}.get(str(comp).upper(), comp)
    buf = io.BytesIO()
    pq.write_table(t.filter(mask), buf, compression=comp)
    return buf.getvalue()


def _member_of(split):
    return TEST if split == "test" else DEV


def _check_input(src, dev_out, test_out):
    if src.descriptor is None:
        raise SealError(f"cannot seal: {src.descriptor_error}")
    role = level3.declared_role(src)
    if role not in (None, "full"):
        raise SealError(f"cannot seal: lusmid.dataset_role is {role!r}; `lusmid seal` splits a full package "
                        f"(dataset_role full) into a development and a sealed test package (R6-43)")
    if src.exists(SET):
        raise SealError(f"cannot seal: the package already carries {SET} (it is a development package)")
    if not src.exists(level3.SPLIT):
        raise SealError(f"cannot seal: {level3.SPLIT} not found; both members are bound to its hash (R6-43)")
    rows, header, problems = level3.splits_rows(src)
    if rows is None or problems:
        raise SealError(f"cannot seal: {'; '.join(problems) or level3.SPLITS + ' cannot be read'} (R6-27)")
    for p in (dev_out, test_out):
        if os.path.exists(p) and (not os.path.isdir(p) or os.listdir(p)):
            raise SealError(f"cannot seal: output folder {p} exists and is not empty")
    a, b, s = (os.path.normcase(os.path.realpath(os.path.abspath(x))) for x in (dev_out, test_out, src.root))
    if a == b or s in (a, b):
        raise SealError("cannot seal: --dev-out, --test-out and the package must be three different folders")
    for x in (a, b):
        if x.startswith(s.rstrip(os.sep) + os.sep):
            raise SealError("cannot seal: an output folder may not lie inside the package")
    if a.startswith(b.rstrip(os.sep) + os.sep) or b.startswith(a.rstrip(os.sep) + os.sep):
        # one member inside the other would put the sealed test rows inside the development package (R6-43)
        raise SealError("cannot seal: --dev-out and --test-out may not lie inside each other; the sealed test "
                        "package is kept apart from the development package (R6-43)")


CODE_REF_KINDS = ("change_control", "validation_report")


def _code_ref(src, code_ref):
    """(code key, ref_id) for the seal activity's code reference (P1-LIN-02, R9-01), or None without one. The pointer
    must be listed in the full package's evidence/refs.json with kind change_control or validation_report and, when it
    names a code_version, name this lusmid version."""
    if code_ref is None:
        return None
    rid = str(code_ref).strip()
    refs_map, _ = level2.refs(src)
    p = refs_map.get(rid)
    if not rid or p is None:
        raise SealError(f"cannot seal: --code-ref {rid!r} is not listed in {level2.REFS} of the package; the seal "
                        f"activity's code pointer must be a listed pointer (R9-01, R5-13)")
    if p.get("kind") not in CODE_REF_KINDS:
        raise SealError(f"cannot seal: --code-ref {rid!r} is a pointer of kind {p.get('kind')!r}; change_control or "
                        f"validation_report is required (R9-01)")
    cv = p.get("code_version")
    if isinstance(cv, str) and cv.strip() and cv.strip() != __version__:
        raise SealError(f"cannot seal: --code-ref {rid!r} names code_version {cv.strip()!r}, but this is lusmid seal "
                        f"{__version__} (R9-01)")
    return f"{p['kind']}_ref", rid


def _assignments(src):
    """({table name: (resource, schema, [member per row])}, test_keys {(table, id)})."""
    so = level3.split_of(src)
    names = level3.split_table_names(src)
    out, test_keys = {}, set()
    by_name = {str(r.get("name")): (r, s) for r, s in level2.data_tables(src)}
    for name in names:
        r, s = by_name[name]
        t = tables.read(src, r)
        if t.error:
            raise SealError(f"cannot seal: table {name!r}: {t.error}")
        col = t.column(level3.record_key_field(s))
        if col is None:
            raise SealError(f"cannot seal: table {name!r} has no record key column {level3.record_key_field(s)!r} "
                            f"(R6-27)")
        members = []
        for v in col:
            rid = "" if v is None else str(v)
            sp = level3.split_lookup(so, name, rid)
            if sp is None:
                raise SealError(f"cannot seal: record {rid!r} of table {name!r} is not in {level3.SPLITS}; every "
                                f"record of a split table is assigned (R6-27)")
            members.append(_member_of(sp))
            if sp == "test":
                test_keys.add((name, rid))
        out[name] = (r, s, members)
    if not test_keys:
        raise SealError(f"cannot seal: {level3.SPLITS} assigns no record to the test split")
    return out, test_keys


def _write(root, rel, data):
    p = os.path.join(root, *rel.split("/"))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f:
        f.write(data)


def _read_json(root, rel):
    p = os.path.join(root, *rel.split("/"))
    if not os.path.isfile(p):
        return None
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (ValueError, UnicodeDecodeError):
        return None


def _splits_csv(src, member):
    """evidence/splits.csv bytes with the rows of `member`'s records."""
    rows, _, _ = level3.splits_rows(src)
    keep = {i for i, r in enumerate(rows) if _member_of(str(r.get("split", "")).strip()) == member}
    with open(src.path(level3.SPLITS), "rb") as f:
        return _filter_csv(f.read(), keep)


def _exclusions(src, test_keys):
    """(exclusions.csv bytes for the development package without rows that name a test record, rows withheld), or
    None when unchanged."""
    if not src.exists(EXCLUSIONS):
        return None
    rows, header, _ = level2.read_csv(src, EXCLUSIONS)
    if rows is None:
        return None
    names = level3.split_table_names(src)
    default = names[0] if len(names) == 1 else ""
    keep, dropped = set(), False
    test_ids = {rid for _t, rid in test_keys}
    for i, r in enumerate(rows):
        rid = str(r.get("record_id", "") or "").strip()
        table = str(r.get("table", "") or "").strip() or default
        hit = (table, rid) in test_keys or (not table and rid in test_ids)
        if hit:
            dropped = True
        else:
            keep.add(i)
    if not dropped:
        return None
    with open(src.path(EXCLUSIONS), "rb") as f:
        return _filter_csv(f.read(), keep), len(rows) - len(keep)


def _dev_record_ids(src, test_keys):
    """Record IDs of the split tables' records that are not test records (any table)."""
    names = set(level3.split_table_names(src))
    return {rid for t, ids in level3.record_ids(src).items() if t in names
            for rid in ids if rid and (t, rid) not in test_keys}


def _test_unit_ids(src, test_keys, dev_ids):
    """Values that name a test record or a test unit in an evidence column without a table (P49-A4, P49-A12): the
    test record IDs and the split_unit_id / physical_object_id values of splits.csv's test rows, each unless the
    development records use the same value (P44-12)."""
    rows, header, _ = level3.splits_rows(src)
    out = {rid for _t, rid in test_keys} - dev_ids
    for col in ("split_unit_id", "physical_object_id"):
        if col not in header:
            continue
        test_vals, dev_vals = set(), set()
        for r in rows or []:
            v = str(r.get(col) or "").strip()
            if v:
                (test_vals if str(r.get("split", "")).strip() == "test" else dev_vals).add(v)
        out |= test_vals - dev_vals
    return out


def _hitl_dev(src, test_ids):
    """(evidence/hitl_log.parquet bytes for the development package without the rows whose record_id names a test
    record, rows withheld), or (None, 0) when unchanged (P49-A4; hitl_log has no table column, P44-12)."""
    if not src.exists(level3.HITL_LOG):
        return None, 0
    rows, _header, _ = level3.hitl_log(src)
    if not rows:
        return None, 0
    keep = {i for i, r in enumerate(rows) if str(r.get("record_id") or "").strip() not in test_ids}
    if len(keep) == len(rows):
        return None, 0
    return _filter_parquet(src.path(level3.HITL_LOG), keep), len(rows) - len(keep)


def _retention_inputs_dev(src, unit_ids):
    """(evidence/retention_inputs.csv bytes for the development package without the rows of test batches, rows
    withheld), or (None, 0) when unchanged (P47-2: a batch_id that is a test record ID or a test split_unit_id /
    physical_object_id). The sealed test package keeps every row."""
    rel = level2.RETENTION_INPUTS
    if not src.exists(rel):
        return None, 0
    rows, header, _ = level2.read_csv(src, rel)
    if rows is None or "batch_id" not in header:
        return None, 0
    keep = {i for i, r in enumerate(rows) if str(r.get("batch_id") or "").strip() not in unit_ids}
    if len(keep) == len(rows):
        return None, 0
    with open(src.path(rel), "rb") as f:
        return _filter_csv(f.read(), keep), len(rows) - len(keep)


def _fileset_dev(src, test_keys):
    """({index path: (bytes, rows withheld)}, {file paths withheld}) for the development package: the FileSet index
    rows that name a test record (level3c.fileset_row_keys: a record column or the record ID in the file path) and
    their files stay in the sealed test package only (R6-43, R5-37; P49-A1). A row whose file a test row names is
    withheld too, so the development index never lists a file the development package does not hold."""
    from . import level3c
    out, files = {}, set()
    plans = []
    for r, t in level3c.fileset_indexes(src):
        rel = str(r.get("path"))
        if t.error:
            raise SealError(f"cannot seal: FileSet index {rel}: {t.error}")
        paths = t.column("path")
        if paths is None:
            raise SealError(f"cannot seal: FileSet index {rel} has no path column (R5-37)")
        per_row = level3c.fileset_row_keys(src, r, t, test_keys)
        drop = {i for i, k in enumerate(per_row) if k}
        files |= {str(paths[i]) for i in drop if paths[i] is not None}
        plans.append((r, rel, paths))
    for r, rel, paths in plans:
        drop = {i for i, p in enumerate(paths) if p is not None and str(p) in files}
        if not drop:
            continue
        keep = set(range(len(paths))) - drop
        if rel.lower().endswith(".parquet"):
            data = _filter_parquet(src.path(rel), keep)
        elif rel.lower().endswith(".csv"):
            d = r.get("dialect") if isinstance(r.get("dialect"), dict) else {}
            with open(src.path(rel), "rb") as f:
                data = _filter_csv(f.read(), keep, d.get("quoteChar", '"'))
        else:
            raise SealError(f"cannot seal: FileSet index {rel} is neither Parquet nor CSV")
        out[rel] = (data, len(drop))
    return out, files


def _dev_plan(src, test_keys):
    """What the development package holds back besides the split tables' test rows: {'files': {paths not copied},
    'replace': {path: bytes}, 'withheld': {path: rows (or sets) withheld}} (R6-43 'no test rows and no test IDs')."""
    dev_ids = _dev_record_ids(src, test_keys)
    test_ids = {rid for _t, rid in test_keys} - dev_ids
    plan = {"files": set(), "replace": {}, "withheld": {}}
    exc = _exclusions(src, test_keys)
    if exc is not None:
        plan["replace"][EXCLUSIONS], plan["withheld"][EXCLUSIONS] = exc
    data, n = _hitl_dev(src, test_ids)
    if data is not None:
        plan["replace"][level3.HITL_LOG], plan["withheld"][level3.HITL_LOG] = data, n
    data, n = _retention_inputs_dev(src, _test_unit_ids(src, test_keys, dev_ids))
    if data is not None:
        plan["replace"][level2.RETENTION_INPUTS], plan["withheld"][level2.RETENTION_INPUTS] = data, n
    fs, files = _fileset_dev(src, test_keys)
    for rel, (data, n) in fs.items():
        plan["replace"][rel], plan["withheld"][rel] = data, n
    plan["files"] = files
    if files:
        plan["withheld"]["fileset files"] = len(files)
    return plan


def _coverage(q, splits):
    cov = q.get("coverage") if isinstance(q, dict) else None
    if not isinstance(cov, dict):
        return
    if isinstance(cov.get("by_split"), dict):
        cov["by_split"] = {k: v for k, v in cov["by_split"].items() if k in splits}
    if isinstance(cov.get("by_subgroup"), list):
        cov["by_subgroup"] = [e for e in cov["by_subgroup"] if not (isinstance(e, dict) and e.get("split") not in splits)]
    for e in cov.get("rare_variations") or []:
        if isinstance(e, dict) and isinstance(e.get("n_by_split"), dict):
            e["n_by_split"] = {k: v for k, v in e["n_by_split"].items() if k in splits}
    if isinstance(cov.get("class_balance"), list):
        cov["class_balance"] = [e for e in cov["class_balance"]
                                if not (isinstance(e, dict) and e.get("split") not in splits)]


def _recompute_claims(root, q):
    """Recompute the recomputable claims (P1-QUA-02 definitions) on the member's rows."""
    from .checks import l2_quality as lq
    tables.clear_cache()
    pkg = load(root)
    changed = False
    for c in (q.get("claims") or []) if isinstance(q, dict) else []:
        if not isinstance(c, dict):
            continue
        m = lq.measure_of(c)
        if m not in lq.MEASURES:
            continue
        r, s, f, _why = lq._target(pkg, c.get("scope"))
        if r is None:
            continue
        t = level2.rows(pkg, r)
        if t.error:
            continue
        got, _ = lq.recompute(pkg, s, f, t, m) if f is not None else lq.recompute_table(pkg, s, t, m)
        res, tol = c.get("result"), c.get("tolerance")
        if got is None or isinstance(res, bool) or not isinstance(res, (int, float)):
            continue
        tol = tol if isinstance(tol, (int, float)) and not isinstance(tol, bool) and tol >= 0 else 0
        if abs(res - got) > tol + lq.EPS:
            c["result"] = round(got, 4)
            changed = True
    tables.clear_cache()
    return changed


def _seal_time(src, prov):
    """Deterministic time of the seal activity (no clock is read): the latest ended_at of the full package's
    activities, i.e. the earliest moment the files sealed existed; else lusmid.created_at."""
    ends = [a.get("ended_at") for a in (prov.get("activities") or []) if isinstance(a, dict)
            and level2.parse_datetime(a.get("ended_at"))]
    if ends:
        return max(ends, key=level2.parse_datetime)
    t = src.lusmid.get("created_at")
    return t if isinstance(t, str) and level2.parse_datetime(t) else "1970-01-01T00:00:00+00:00"


def _provenance(src, root, member, changed, splits, test_count, withheld=None, code=None, dev_tables=None):
    """Add the seal activity and recompute the transfer block for the member. `withheld`: {path: rows withheld from
    the development package} (logged in the activity's parameters); `code`: (code key, ref_id) of --code-ref."""
    prov = _read_json(root, PROVENANCE)
    if not isinstance(prov, dict) or not isinstance(prov.get("activities"), list):
        return
    full_name = str(src.descriptor.get("name"))
    full_sha = {p: level2.file_sha256(src, p) for p in changed}
    member_sha = {p: sha256_bytes(open(os.path.join(root, *p.split("/")), "rb").read()) for p in changed}
    produced = set()  # changed files that an earlier activity generated: the seal activity uses them by sha256
    for a in prov["activities"]:
        if not isinstance(a, dict) or not isinstance(a.get("generated"), list):
            continue
        for k, g in enumerate(a["generated"]):
            if isinstance(g, str) and g in changed:
                a["generated"][k] = {"entity": f"{full_name}:{g}", "sha256": full_sha[g]}
                produced.add(g)
            elif isinstance(g, dict) and g.get("entity") in changed:
                produced.add(g["entity"])
                g["entity"] = f"{full_name}:{g['entity']}"
    ids = {a.get("id") for a in prov["activities"] if isinstance(a, dict)}
    aid, n = f"act-lusmid-seal-{member}", 1
    while aid in ids:
        n += 1
        aid = f"act-lusmid-seal-{member}-{n}"
    when = _seal_time(src, prov)
    tables.clear_cache()
    mpkg = load(root)
    by_path = level2.resource_by_path(mpkg)
    gen = []
    for p in sorted(changed):
        item = {"entity": p, "sha256": member_sha[p]}
        r = by_path.get(p)
        if r is not None and tables.is_table(r):
            t = tables.read(mpkg, r)
            if not t.error:
                item["row_count"] = len(t.rows)
        gen.append(item)
    transfer = prov.get("transfer")
    act = {"id": aid, "activity_type": "curation", "run_id": f"lusmid-seal-{member}-{full_sha.get(level3.SPLITS, '')[:12]}",
           "started_at": when, "ended_at": when,
           "code": {"script_id": "lusmid seal", "script_version": __version__},
           "parameters": {"member": member, "splits": sorted(splits), "source_package": full_name,
                          "test_records_sealed": test_count,
                          "source_transfer": copy.deepcopy(transfer) if isinstance(transfer, dict) else None},
           "agents": [dict(SEAL_AGENT)],
           "used": [{"entity": f"{full_name}:{p}", "sha256": full_sha[p]} for p in sorted(changed)
                    if p in produced],
           "generated": gen}
    # an evidence file no activity generated (hitl_log, retention_inputs ...) has no producer to chain to (P1-LIN-01):
    # its source hash is recorded in the parameters instead of `used`
    unproduced = {f"{full_name}:{p}": full_sha[p] for p in sorted(changed) if p not in produced}
    if unproduced:
        act["parameters"]["source_files_sha256"] = unproduced
    if code:
        act["code"][code[0]] = code[1]
    if withheld:
        act["parameters"]["withheld_from_development"] = dict(sorted(withheld.items()))
    if dev_tables:
        # P53-B1: the sealed test package (its sealed hash is bound by the approved test plan) records the
        # development package's split table hashes, so the set run can show the development data are the sealed ones
        act["parameters"]["development_split_tables"] = _table_entries(dev_tables)
    prov["activities"].append(act)
    if isinstance(transfer, dict):
        # without transfer.resources P1-XFR-01 counts every data table of the package (P47-4), split or not
        data_paths = [str(r.get("path")) for r in mpkg.resources
                      if isinstance(r, dict) and r.get("lusmid:role") == "data" and isinstance(r.get("path"), str)]
        paths = [str(p) for p in transfer["resources"]] if isinstance(transfer.get("resources"), list) else data_paths
        pc, hashes = 0, []
        for p in dict.fromkeys(paths):
            r = by_path.get(p)
            if r is None or not tables.is_table(r):
                continue
            t = tables.read(mpkg, r)
            if t.error:
                continue
            pc += len(t.rows)
            hashes.append((p, level2.file_sha256(mpkg, p)))
        n_pkg = 0
        exc, _ = level2.exclusions(mpkg)
        for e in exc or []:
            if str(e.get("exclusion_scope", "") or "").strip() == "package":
                n_pkg += 1
        transfer["package_count"], transfer["source_count"], transfer["excluded_count"] = pc, pc + n_pkg, n_pkg
        ct = transfer.get("control_totals")
        if isinstance(ct, dict):
            kind = ct.get("kind", "sha256")
            if kind == "sha256":
                text = "".join(sorted(f"{h}  {p}\n" for p, h in hashes))
                ct["after"] = sha256_bytes(text.encode("utf-8"))
            elif kind == "row_count":
                ct["before"], ct["after"] = pc + n_pkg, pc
            elif kind == "sum":
                fld = ct.get("field")
                if isinstance(fld, str) and "." in fld:
                    tname, fname = fld.split(".", 1)
                    r = level2.resource_by_name(mpkg).get(tname)
                    t = tables.read(mpkg, r) if r is not None else None
                    col = t.column(fname) if t is not None and not t.error else None
                    if col is not None:
                        import decimal
                        total = decimal.Decimal(0)
                        for v in col:
                            if v not in (None, ""):
                                try:
                                    total += decimal.Decimal(str(v))
                                except decimal.InvalidOperation:
                                    pass
                        ct["after"] = float(total) if total != total.to_integral_value() else int(total)
    tables.clear_cache()
    _write(root, PROVENANCE, _json_bytes(prov))


FRONT_LEVEL = re.compile(r'^(lusmid_level_claimed:)[^\r\n]*', re.M)


def _card(raw):
    """README bytes with the front matter's lusmid_level_claimed set to "3+C" (only inside the front matter)."""
    text = raw.decode("utf-8")
    if not text.startswith("---"):
        return raw
    end = text.find("\n---", 3)
    if end < 0:
        return raw
    head = FRONT_LEVEL.sub(lambda m: m.group(1) + ' "3+C"', text[:end], count=1)
    return (head + text[end:]).encode("utf-8")


def _member_tables(src, assign, member):
    """[(path, bytes)] of the split tables of one member: the rows of its records only (deterministic)."""
    out = []
    for name, (r, s, members) in assign.items():
        path = str(r.get("path"))
        keep = {i for i, m in enumerate(members) if m == member}
        if path.lower().endswith(".csv"):
            d = r.get("dialect") if isinstance(r.get("dialect"), dict) else {}
            if d.get("commentChar") or d.get("escapeChar") or d.get("header") is False:
                raise SealError(f"cannot seal: table {name!r} uses a CSV dialect (commentChar, escapeChar or no "
                                f"header) that `lusmid seal` does not rewrite in 0.1")
            data = _filter_csv(open(src.path(path), "rb").read(), keep, d.get("quoteChar", '"'))
        elif path.lower().endswith(".parquet"):
            data = _filter_parquet(src.path(path), keep)
        else:
            raise SealError(f"cannot seal: table {name!r} ({path}) is neither CSV nor Parquet")
        out.append((path, data))
    return out


def _table_entries(pairs):
    """[{path, sha256}] sorted by path (set.json `split_tables`, P53-B1)."""
    return [{"path": p, "sha256": h} for p, h in sorted(pairs)]


def _member(src, root, member, assign, test_keys, plan=None, code=None, dev_tables=None):
    """Write one member folder (not built yet). Returns (descriptor, splits kept). `plan` (development package only):
    _dev_plan's files not copied and evidence files replaced by their filtered bytes."""
    os.makedirs(root, exist_ok=True)
    plan = plan if member == DEV and plan else {"files": set(), "replace": {}, "withheld": {}}
    skip = {SET, TEST_MANIFEST} | ({PREDICTIONS} if member == DEV else set())
    for rel in src.content_files:
        if rel in skip or rel == "datapackage.json" or rel in plan["files"]:
            continue
        dst = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(src.path(rel), dst)
    changed = []
    for path, data in _member_tables(src, assign, member):
        _write(root, path, data)
        changed.append(path)
    all_splits = {str(r.get("split", "")).strip() for r in (level3.splits_rows(src)[0] or [])}
    splits = {sp for sp in all_splits if _member_of(sp) == member}
    _write(root, level3.SPLITS, _splits_csv(src, member))
    changed.append(level3.SPLITS)
    if member == DEV:
        for rel, data in sorted(plan["replace"].items()):
            _write(root, rel, data)
            changed.append(rel)
        ret = _read_json(root, RETENTION)
        if isinstance(ret, dict) and any(isinstance(e, dict) and "physical_test_object_sets" in e
                                         for e in ret.get("entries") or []):
            n = 0
            for e in ret["entries"]:
                if isinstance(e, dict):
                    n += len(level3.as_list(e.pop("physical_test_object_sets", None)))
            plan["withheld"][RETENTION + " physical_test_object_sets"] = n
            _write(root, RETENTION, _json_bytes(ret))
    if src.exists(README):
        _write(root, README, _card(open(src.path(README), "rb").read()))
    desc = copy.deepcopy(src.descriptor)
    lb = desc.setdefault("lusmid", {})
    lb["dataset_role"] = member
    lb["level_claimed"] = "3+C"
    lb.pop("package_hash", None)
    suffix = {DEV: ("-development", " (development package)"), TEST: ("-sealed-test", " (sealed test package)")}[member]
    if isinstance(desc.get("name"), str):
        desc["name"] = desc["name"] + suffix[0]
    if isinstance(desc.get("title"), str):
        desc["title"] = desc["title"] + suffix[1]
    present = {rel for rel in skip}
    res = [r for r in resource_list(desc) if not (isinstance(r, dict) and r.get("path") in present)]
    if member == DEV:
        at = next((i for i, r in enumerate(res) if isinstance(r, dict) and r.get("lusmid:role") in ("card", "view")),
                  len(res))
        res[at:at] = [
            {"name": "set", "path": SET, "lusmid:role": "evidence", "mediatype": "application/json",
             "description": "Package set: sealed test package hash and split.json hash (R4-19)"}]
    desc["resources"] = res
    write_descriptor(root, desc)
    q = _read_json(root, QUALITY)
    if isinstance(q, dict):
        _coverage(q, splits)
        _write(root, QUALITY, _json_bytes(q))  # written before the recount so the member's rows are read
        _recompute_claims(root, q)
        _write(root, QUALITY, _json_bytes(q))
    _provenance(src, root, member, changed, splits, len(test_keys), withheld=plan["withheld"], code=code,
                dev_tables=dev_tables)
    return desc, splits


def seal_set(package, dev_out, test_out, code_ref=None):
    """Seal a full Level 3 package into (dev_out, test_out). Returns a summary dict with both folders, the
    development package's canonical hash, the sealed hash, the split.json sha256, the number of test records, what
    was withheld from the development package ({path: rows}) and warnings. `code_ref`: the ref_id of a change_control
    or validation_report pointer listed in the package's refs.json for this lusmid version; it is written into the
    seal activity's code reference (P1-LIN-02, R9-01; P47-5). Raises SealError when the input cannot be sealed.
    Deterministic."""
    from . import level3c
    tables.clear_cache()
    src = load(package)
    _check_input(src, dev_out, test_out)
    code = _code_ref(src, code_ref)
    warnings = []
    if code is None and src.record_class == "gmp_record":
        warnings.append("no --code-ref given: the seal activity's code reference names no change_control or "
                        "validation_report pointer, so P1-LIN-02 (R9-01) fails in both members of a gmp_record set")
    assign, test_keys = _assignments(src)
    split_sha = level2.file_sha256(src, level3.SPLIT)
    plan = _dev_plan(src, test_keys)
    # P53-B1: the split tables' hashes of the full package (their list hash is split.json dataset_hash) and of each
    # member are recorded at seal time, so the set run can bind both members' data to split.json
    full_tables = [(p, h) for p, h in level3.split_table_files(src) if h is not None]
    dev_tables = [(p, sha256_bytes(d)) for p, d in _member_tables(src, assign, DEV)]
    sp, _ = level3.split(src)
    want = sp.get("dataset_hash") if isinstance(sp, dict) else None
    if isinstance(want, str) and want.lower() != level3.list_hash(full_tables):
        warnings.append(f"{level3.SPLIT} dataset_hash does not match the split tables of the package (P3-SPL-02); "
                        f"the set run reports it (P3C-SEP-01)")
    try:
        _member(src, test_out, TEST, assign, test_keys, code=code, dev_tables=dev_tables)
        build(test_out, strict=True)
        tables.clear_cache()
        sealed = load(test_out)
        sealed_hash = level3c.sealed_hash(sealed)
        _member(src, dev_out, DEV, assign, test_keys, plan=plan, code=code)
        info = {"$schema": "https://w3id.org/lusmid/schemas/0.1/set.schema.json",
                "development_package": {"name": str(src.descriptor.get("name")) + "-development"},
                "sealed_test_package": {"name": sealed.descriptor.get("name"), "canonical_hash": sealed_hash,
                                        "test_records": len(test_keys)},
                "split_json_sha256": split_sha,
                "split_tables": {"full": _table_entries(full_tables), "development": _table_entries(dev_tables),
                                 "sealed_test": _table_entries(level3.split_table_files(sealed))},
                "sealed_with": f"lusmid seal {__version__}"}
        dv = src.lusmid.get("dataset_version")
        if isinstance(dv, str) and dv:
            info["sealed_test_package"]["dataset_version"] = dv
        _write(dev_out, SET, _json_bytes(info))
        dev_hash = build(dev_out, strict=True)
        tables.clear_cache()
        if sorted(level3.split_table_files(load(dev_out))) != sorted(dev_tables):
            raise SealError("cannot seal: the development package's split tables differ from the hashes recorded "
                            "at seal time (internal error, P53-B1)")
    except SealError:  # the output folders were absent or empty before (checked): remove what was written
        for m in (test_out, dev_out):
            shutil.rmtree(m, ignore_errors=True)
        raise
    except Exception as e:  # noqa: BLE001 - build errors (Croissant, views) become a seal error
        for m in (test_out, dev_out):
            shutil.rmtree(m, ignore_errors=True)
        raise SealError(f"cannot seal: building a member failed: {type(e).__name__}: {e}") from e
    finally:
        tables.clear_cache()
    return {"development": os.path.abspath(dev_out), "test": os.path.abspath(test_out),
            "development_canonical_hash": dev_hash, "sealed_hash": sealed_hash, "split_json_sha256": split_sha,
            "test_records": len(test_keys),
            "withheld_from_development": dict(sorted(plan["withheld"].items())), "warnings": warnings}
