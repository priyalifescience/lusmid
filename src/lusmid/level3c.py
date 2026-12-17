"""Shared readers for module C (Level 3+C, Stage 4, P42). Every P3C check reads its inputs through this module.

Readers follow the level2 / level3 convention: (data, problems), cached on the Package (pkg._l2). A missing file
gives data None and ["<path> not found"]; schema errors are problems but never make data None.

The package set (R4-19, R6-43; build/STAGE4_DESIGN.md, build/spec_issues_P42.md):
- `lusmid seal` splits a full Level 3 package into a **development package** (dataset_role development: train and
  tune rows, no test rows or IDs) and a **sealed test package** (dataset_role test: the test rows). Both carry the
  same evidence/split.json. The development package carries evidence/set.json and no test manifest (CODE01-B
  CC-21, P56b X3 b): every comparison of development and test data runs in the custody run (P3C-SEP-01).
- Where the module C files live: the development package (the claim carrier, R4-19) holds set.json, custody.json,
  test_plan_ref.json, change_triggers.json, supplier_evidence.json, the retention.json entry of class
  ai_test_evidence and a copy of test_usage_log.csv. The sealed test package holds
  the test rows and the **test-run outputs** test_usage_log.csv (the authoritative export) and predictions.parquet
  (it carries test record IDs), plus, when physical_object_id is used, the ai_test_evidence entry with
  physical_test_object_sets.
- The **sealed hash** (sealed_hash) is the canonical hash (R5-08) of the sealed test package's descriptor with the
  test-run output resources left out, so outputs written in the custody environment after the test plan was
  approved do not change the hash the plan and set.json bind. With no test-run output listed it equals the
  canonical hash.
- A custody run is `lusmid validate DEV_DIR --custody-env SEALED_DIR` (validate(..., custody_env=...)). The
  sealed test package is then checked in the same run (its own report summary goes into the report's `set` block)
  and P3C checks reach it through sealed_package(opts). Without --custody-env sealed_package raises NotRun
  (missing input, R15-05), so a 3+C claim never would-confirm.
- P3C checks run only for a 3+C claim (registry) and only on the development package (scoping); P3C-SUP-01 only
  when intended_use.json does not declare the model as built by the regulated user.
"""
import hashlib
import os
import re

from . import hashing, level2, level3, schemas, tables
from .registry import NotRun
from .report import MODULE_C_CHECKS  # noqa: F401  (re-exported for the builders)

SET = "evidence/set.json"
CUSTODY = "evidence/custody.json"
TEST_USAGE_LOG = level3.TEST_USAGE_LOG
TEST_PLAN_REF = "evidence/test_plan_ref.json"
PREDICTIONS = "evidence/predictions.parquet"
CHANGE_TRIGGERS = "evidence/change_triggers.json"
SUPPLIER_EVIDENCE = "evidence/supplier_evidence.json"
RETENTION = level2.RETENTION
TEST_EVENTS = level3.TEST_EVENTS
# CC-21: the test manifest of builds before CODE01-B; a development package no longer carries it (P3C-SEP-01 fails one)
TEST_MANIFEST = "evidence/test_manifest_hashes.csv"
SPLIT = level3.SPLIT

# Files produced by the test run in the custody environment; left out of the sealed hash (build/spec_issues_P42.md)
TEST_RUN_OUTPUTS = (TEST_USAGE_LOG, PREDICTIONS)
AI_TEST_EVIDENCE = "ai_test_evidence"
CLAIM_3C = "3+C"
DEVELOPMENT, TEST = "development", "test"
UNUSED_DECISION = "unused"  # predictions.parquet decision of a test record left unused (build decision)


# ---- JSON evidence ----------------------------------------------------------------------------------------

def set_info(pkg):
    """(evidence/set.json or None, problems)."""
    return level2.read_json(pkg, SET, schemas.SET_IRI)


def custody(pkg):
    return level2.read_json(pkg, CUSTODY, schemas.CUSTODY_IRI)


def test_plan_ref(pkg):
    return level2.read_json(pkg, TEST_PLAN_REF, schemas.TEST_PLAN_REF_IRI)


def change_triggers(pkg):
    return level2.read_json(pkg, CHANGE_TRIGGERS, schemas.CHANGE_TRIGGERS_IRI)


def supplier_evidence(pkg):
    return level2.read_json(pkg, SUPPLIER_EVIDENCE, schemas.SUPPLIER_EVIDENCE_IRI)


def retention_entries(pkg, retention_class=AI_TEST_EVIDENCE):
    """([entries of evidence/retention.json with that retention_class], problems). Missing file: ([], [not found]);
    schema problems are returned as for every reader."""
    data, problems = level2.retention(pkg)
    entries = data.get("entries") if isinstance(data, dict) else None
    return [e for e in level3.as_list(entries) if isinstance(e, dict)
            and e.get("retention_class") == retention_class], problems


# ---- tables -----------------------------------------------------------------------------------------------

def usage_log(pkg):
    """(rows or None, header, problems) of evidence/test_usage_log.csv (R6-45); required columns from
    csv_columns.json."""
    return level2.read_csv(pkg, TEST_USAGE_LOG, TEST_USAGE_LOG)


def test_events(pkg):
    """The loader's usage events, evidence/test_events.csv (R6-45, R6-45a)."""
    return level3.test_events(pkg)


def read_parquet(pkg, rel, columns_key=None):
    """(rows as list of dicts or None, header, problems) of a Parquet evidence file; required columns from
    csv_columns.json when `columns_key` is given. Native values (a timestamp stays a datetime)."""
    key = ("parquet", rel)
    c = level2._cache(pkg)
    if key in c:
        return c[key]
    if not pkg.exists(rel):
        out = (None, [], [f"{rel} not found"])
    else:
        try:
            import pyarrow.parquet as pq
            t = pq.read_table(pkg.path(rel))
            header = list(t.column_names)
            out = (t.to_pylist(), header, [])
        except Exception as e:  # noqa: BLE001 - any Arrow read problem is a finding, not a crash
            out = (None, [], [f"{rel} cannot be read as Parquet: {type(e).__name__}: "
                              f"{level3._package_relative(pkg, str(e))}"])
        else:
            if columns_key:
                spec = schemas.csv_columns()[columns_key]
                missing = [col for col in spec["columns"] if col not in header]
                if missing:
                    out = (out[0], header, [f"{rel} lacks required columns {missing} ({spec['clause']})"])
                # CODE01-B CC-18: at least one row and the listed column types (Table Schema in csv_columns.json)
                out = (out[0], header, out[2] + level3.parquet_content_problems(t, rel, columns_key))
    c[key] = out
    return out


def predictions(pkg):
    """(rows or None, header, problems) of evidence/predictions.parquet (R6-47)."""
    return read_parquet(pkg, PREDICTIONS, PREDICTIONS)


# ---- declarations -----------------------------------------------------------------------------------------

def id_list_sha256(ids):
    """sha256 of an exported ID list as custody.json holds it: the UTF-8 text of the IDs in the given order, each
    followed by a line feed (build decision P42; the access_log pointer's sha256 must equal it, R6-44)."""
    return hashlib.sha256("".join(f"{i}\n" for i in ids).encode("utf-8")).hexdigest()


def supplier_is_regulated_user(pkg):
    """intended_use.json model_supplier.regulated_user: True (built by the regulated user, P3C-SUP-01 out of
    scope), False (outside supplier) or None (not declared: read as an outside supplier, the stricter reading)."""
    iu, _ = level3.intended_use(pkg)
    ms = iu.get("model_supplier") if isinstance(iu, dict) else None
    v = ms.get("regulated_user") if isinstance(ms, dict) else None
    return v if isinstance(v, bool) else None


def claim_of(pkg, opts=None):
    """The level claim of this run (opts.level_claimed) or, without opts, lusmid.level_claimed as a string."""
    c = getattr(opts, "level_claimed", None) if opts is not None else None
    if c is None:
        c = pkg.lusmid.get("level_claimed") if pkg.descriptor is not None else None
    return None if c is None else str(c)


def module_c_present(pkg, claim=None):
    """R4-03 / R4-06a: is module C present? Only for a 3+C claim (build decision P42): a development package with
    evidence/set.json (the set's claim carrier, R4-19), or a sealed test package (dataset_role test) claiming 3+C,
    which is a member of a set by its claim (its module C files are checked from the development package)."""
    if pkg.descriptor is None:
        return False
    claim = claim if claim is not None else claim_of(pkg)
    if claim != CLAIM_3C:
        return False
    role = level3.declared_role(pkg)
    if role == DEVELOPMENT:
        return pkg.exists(SET)
    return role == TEST


def sealed_hash(pkg):
    """The sealed hash of a sealed test package: the canonical hash (R5-08) of its descriptor without the resources
    whose path is a test-run output (TEST_RUN_OUTPUTS). None when the descriptor is missing or not hashable."""
    desc = pkg.descriptor
    if not isinstance(desc, dict):
        return None
    d = dict(desc)
    res = desc.get("resources")
    if isinstance(res, list):
        d["resources"] = [r for r in res if not (isinstance(r, dict) and r.get("path") in TEST_RUN_OUTPUTS)]
    try:
        return hashing.canonical_hash(d)
    except (ValueError, TypeError):
        return None


# ---- the sealed test package (custody run) ----------------------------------------------------------------

def custody_env_given(opts):
    return bool(getattr(opts, "custody_env", None))


def sealed_package(opts):
    """The sealed test package (Package) of a custody run. Raises NotRun when the run has no --custody-env (missing
    input, R15-05, R4-19) or when the folder has no readable datapackage.json."""
    path = getattr(opts, "custody_env", None)
    if not path:
        raise NotRun("no --custody-env: the sealed test package is not available, so this check cannot run outside "
                     "the custody environment (R4-19, R15-05)")
    pkg = getattr(opts, "_sealed_pkg", None)
    if pkg is None:
        from .package import load
        pkg = load(path)
        try:
            opts._sealed_pkg = pkg
        except AttributeError:
            pass
    if pkg.descriptor is None:
        raise NotRun(f"the sealed test package given with --custody-env cannot be read: {pkg.descriptor_error} "
                     f"(R4-19, R15-05)")
    return pkg


def sealed_report(opts):
    """The sealed test package's own report of this custody run (dict), or None."""
    return getattr(opts, "sealed_report", None)


def test_records(sealed):
    """{(table, record_id)} assigned to the test split in the sealed test package's splits.csv."""
    return set(level3.records_in_split(sealed, "test"))


def split_json_sha256(pkg):
    return level2.file_sha256(pkg, SPLIT)


# ---- record IDs in file paths and FileSet indexes (R5-37; P3C-SEP-01 and `lusmid seal`, build/spec_issues_P49_A.md)

def id_token_pattern(ids, ignore_case=False):
    """A compiled regex that finds any of `ids` as a whole token: no letter, digit or '-' directly before or after it.
    '_', '.', '/', spaces and other punctuation separate tokens, so 'images/FX-B-0009_top.png' names FX-B-0009 and
    'FX-B-00091' or 'FX-B-0009-2' do not (P49-A1). None when `ids` is empty."""
    ids = sorted({str(i) for i in ids if i}, key=lambda s: (-len(s), s))
    if not ids:
        return None
    return re.compile(r"(?<![^\W_])(?<!-)(?:" + "|".join(re.escape(i) for i in ids) + r")(?![^\W_])(?!-)",
                      re.IGNORECASE if ignore_case else 0)


def has_letter(s):
    return bool(re.search(r"[^\W\d_]", str(s)))


def fileset_indexes(pkg):
    """[(resource, tables.Table)] of the FileSet index tables (lusmid:role fileset-index, R5-37)."""
    return [(r, tables.read(pkg, r)) for r in pkg.resources
            if isinstance(r, dict) and r.get("lusmid:role") == "fileset-index" and isinstance(r.get("path"), str)]


RECORD_ID_COLUMNS = ("record_id", "lusmid_record_id")


def fileset_metadata_problem(pkg, resource, t):
    """CODE01-B CC-23 (R5-37): '' when the FileSet index table `t` carries record metadata, else why not. Record
    metadata is a column named as the record key field of a split table, a foreign key to a split table, or
    record_id / lusmid_record_id (with a `table` column when the package has more than one split table). A file path
    alone does not name a record."""
    if t is None or t.error:
        return ""
    names = set(level3.split_table_names(pkg))
    for r, s in level2.data_tables(pkg):
        if str(r.get("name")) in names and level3.record_key_field(s) in t.header:
            return ""
    sch = tables.table_schema(pkg, resource) or {}
    for fk in sch.get("foreignKeys") or [] if isinstance(sch, dict) else []:
        if isinstance(fk, dict) and isinstance(fk.get("reference"), dict) and fk["reference"].get("resource") in names:
            return ""
    have = [c for c in RECORD_ID_COLUMNS if c in t.header]
    if have and (len(names) <= 1 or "table" in t.header):
        return ""
    if have:
        return (f"it has {have[0]} but no table column, and the package has {len(names)} split tables, so a row does "
                f"not name its record's table (R5-37)")
    return ("it carries no record metadata (no column named as a split table's record key field, no foreign key to a "
            "split table, no record_id or lusmid_record_id), so its rows do not name the record each file belongs to; "
            "a file path is not record metadata (R5-37)")


def _path_parts(path):
    parts = [p for p in str(path).split("/") if p]
    if not parts:
        return set()
    last = parts[-1]
    return set(parts) | ({last.rsplit(".", 1)[0]} if "." in last else set())


def fileset_row_keys(pkg, resource, t, keys, path_ids=None):
    """[set of (table, record_id) of `keys` named by each row of the FileSet index table `t` (R5-37: each file row
    carries its record metadata)]. A row names a record through (a) a column named like a split table's record key
    field, a foreignKey to a data table, or record_id / lusmid_record_id (with an optional `table` column), or (b) its
    `path`: a path segment (the file name with or without its extension) equal to a record ID, or a record ID that
    contains a letter found as a token of the path (id_token_pattern). `path_ids` limits the IDs looked for in the
    path (default every ID of `keys`)."""
    keys = set(keys)
    if t is None or t.error or not keys:
        return [set() for _ in (t.rows if t is not None and not t.error else [])]
    by_id = {}
    for k in keys:
        by_id.setdefault(k[1], set()).add(k)
    key_tables = {k[0] for k in keys}
    cols = {}  # index column -> [table names], or None for any table
    for r, s in level2.data_tables(pkg):
        name = str(r.get("name"))
        if name in key_tables:
            cols.setdefault(level3.record_key_field(s), []).append(name)
    sch = tables.table_schema(pkg, resource) or {}
    for fk in sch.get("foreignKeys") or [] if isinstance(sch, dict) else []:
        if not isinstance(fk, dict) or not isinstance(fk.get("reference"), dict):
            continue
        f, ref = fk.get("fields"), fk["reference"].get("resource")
        f = f[0] if isinstance(f, list) and len(f) == 1 else f
        if isinstance(f, str) and ref in key_tables:
            cols.setdefault(f, []).append(ref)
    for c in RECORD_ID_COLUMNS:
        cols.setdefault(c, None)
    cols = {c: (v, t.column(c)) for c, v in cols.items() if c in t.header}
    pids = set(by_id) if path_ids is None else {i for i in path_ids if i in by_id}
    rx = id_token_pattern(i for i in pids if has_letter(i))
    tcol = t.column("table")
    out = []
    for i, path in enumerate(t.column("path") or [None] * len(t.rows)):
        found = set()
        for c, (tnames, values) in cols.items():
            v = values[i]
            v = "" if v is None else str(v).strip()
            if not v:
                continue
            if tnames is None:
                tb = str(tcol[i] or "").strip() if tcol is not None else ""
                found |= {k for k in by_id.get(v, ()) if not tb or k[0] == tb}
            else:
                found |= {(tn, v) for tn in tnames} & keys
        if path is not None:
            for rid in _path_parts(path) & pids:
                found |= by_id[rid]
            if rx is not None:
                for rid in rx.findall(str(path)):
                    found |= by_id.get(rid, set())
        out.append(found)
    return out


def set_binding_problems(dev, sealed):
    """[problem] of the set binding (R4-19, R6-43): set.json readable; its sealed hash, sealed name and split.json
    hash equal the sealed test package's; both members carry the same split.json; the roles are development and
    test. P3C-SEP-01 reports these; the report's `set` block lists them."""
    out = []
    info, probs = set_info(dev)
    out += probs
    if level3.declared_role(dev) != DEVELOPMENT:
        out.append(f"the package checked is not a development package (lusmid.dataset_role "
                   f"{level3.declared_role(dev)!r}); a 3+C claim is made for a package set from its development "
                   f"package (R4-19)")
    if sealed is not None and sealed.descriptor is not None and level3.declared_role(sealed) != TEST:
        out.append(f"the package given with --custody-env is not a sealed test package (lusmid.dataset_role "
                   f"{level3.declared_role(sealed)!r}, expected test) (R6-43)")
    own_split = split_json_sha256(dev)
    if own_split is None:
        out.append(f"{SPLIT} not found in the development package (R6-43)")
    if sealed is not None and sealed.descriptor is not None:
        theirs = split_json_sha256(sealed)
        if theirs is None:
            out.append(f"{SPLIT} not found in the sealed test package (R6-43)")
        elif own_split is not None and theirs != own_split:
            out.append(f"the two members carry different {SPLIT} files (sha256 {own_split[:12]}... and "
                       f"{theirs[:12]}...); both are bound to the same split.json hash (R6-43)")
    if not isinstance(info, dict):
        return out
    st = info.get("sealed_test_package") if isinstance(info.get("sealed_test_package"), dict) else {}
    want_split = info.get("split_json_sha256")
    if own_split is not None and isinstance(want_split, str) and want_split != own_split:
        out.append(f"{SET} split_json_sha256 {want_split[:12]}... differs from the sha256 {own_split[:12]}... of the "
                   f"development package's {SPLIT} (R4-19)")
    dn = info.get("development_package", {}).get("name") if isinstance(info.get("development_package"), dict) \
        else None
    if isinstance(dn, str) and dn != dev.descriptor.get("name"):
        out.append(f"{SET} names the development package {dn!r}, but this package is "
                   f"{dev.descriptor.get('name')!r} (R4-19)")
    out += split_tables_problems(dev, sealed, info)
    if sealed is None or sealed.descriptor is None:
        want_dv = st.get("dataset_version")
        if isinstance(want_dv, str) and want_dv != dev.lusmid.get("dataset_version"):
            out.append(f"{SET} lists the sealed test package's dataset_version {want_dv!r}, but the development "
                       f"package has {dev.lusmid.get('dataset_version')!r}; both members carry the dataset version "
                       f"they were sealed from (R4-19, R4-12)")
        return out
    got = sealed_hash(sealed)
    want = st.get("canonical_hash")
    if isinstance(want, str) and got != want:
        out.append(f"{SET} lists the sealed test package hash {want[:12]}..., but the package given with "
                   f"--custody-env has the sealed hash {str(got)[:12]}... (R4-19, R6-43)")
    sn = st.get("name")
    if isinstance(sn, str) and sn != sealed.descriptor.get("name"):
        out.append(f"{SET} names the sealed test package {sn!r}, but the package given with --custody-env is "
                   f"{sealed.descriptor.get('name')!r} (R4-19)")
    # one dataset version, two members (R4-12: the claim names the frozen dataset version; P49-A9)
    dv_dev, dv_test = dev.lusmid.get("dataset_version"), sealed.lusmid.get("dataset_version")
    if dv_dev != dv_test:
        out.append(f"the development package has dataset_version {dv_dev!r} and the sealed test package "
                   f"{dv_test!r}: both members of a set carry the dataset version they were sealed from (R4-19, "
                   f"R4-12)")
    want_dv = st.get("dataset_version")
    if isinstance(want_dv, str) and want_dv != dv_test:
        out.append(f"{SET} lists the sealed test package's dataset_version {want_dv!r}, but the package given with "
                   f"--custody-env has {dv_test!r} (R4-19, R4-12)")
    return out


def _entries(v):
    """{path: sha256} of a set.json split_tables list, or None when it is not a list of {path, sha256}."""
    if not isinstance(v, list):
        return None
    out = {}
    for e in v:
        if not (isinstance(e, dict) and isinstance(e.get("path"), str) and isinstance(e.get("sha256"), str)):
            return None
        out[e["path"]] = e["sha256"].lower()
    return out


def _differs(label, recorded, actual):
    """[problem] when the split table files `actual` ({path: sha256 or None}) differ from `recorded`."""
    out = []
    for p in sorted(set(recorded) | set(actual)):
        if p not in actual:
            out.append(f"{SET} split_tables.{label} lists {p}, which is not a split table file of the {label} member")
        elif p not in recorded:
            out.append(f"the {label} member's split table file {p} is not in {SET} split_tables.{label}")
        elif actual[p] != recorded[p]:
            out.append(f"the {label} member's split table file {p} (sha256 {str(actual[p])[:12]}...) is not the file "
                       f"sealed (sha256 {recorded[p][:12]}... in {SET}): its data changed after sealing")
    return [f"{x} (R6-28, R6-43)" for x in out]


def _sealed_dev_tables(sealed):
    """{path: sha256} of the development split tables recorded by the sealed test package's seal activity, or None."""
    prov, _ = level2.provenance(sealed)
    for a in level3.as_list(prov.get("activities") if isinstance(prov, dict) else None):
        if not isinstance(a, dict):
            continue
        code, params = a.get("code"), a.get("parameters")
        if isinstance(code, dict) and code.get("script_id") == "lusmid seal" and isinstance(params, dict) \
                and params.get("member") == TEST and "development_split_tables" in params:
            return _entries(params.get("development_split_tables"))
    return None


def split_tables_problems(dev, sealed, info):
    """P53-B1: [problem] binding both members' split tables to split.json dataset_hash through the hashes `lusmid
    seal` recorded in set.json `split_tables`: the list hash of the full entries equals dataset_hash, each member's
    split table files equal its entries, and the development entries equal those the sealed test package's seal
    activity recorded (the sealed hash binds them)."""
    st = info.get("split_tables") if isinstance(info, dict) else None
    if not isinstance(st, dict):
        return [f"{SET} records no split_tables (the split table hashes at seal time): the members' data cannot be "
                f"bound to {SPLIT} dataset_hash; seal the package again with this lusmid version (R6-28, R6-43)"]
    full, devt, testt = (_entries(st.get(k)) for k in ("full", "development", "sealed_test"))
    if full is None or devt is None or testt is None:
        return [f"{SET} split_tables is not three lists of {{path, sha256}} (full, development, sealed_test) "
                f"(R6-28, R6-43)"]
    out = []
    sp, _ = level3.split(dev)
    want = sp.get("dataset_hash") if isinstance(sp, dict) else None
    if isinstance(want, str) and want.lower() != level3.list_hash(list(full.items())):
        out.append(f"{SPLIT} dataset_hash {want[:12]}... is not the hash of the split tables sealed ({SET} "
                   f"split_tables.full): the data changed between the split and sealing (R6-28)")
    out += _differs("development", devt, dict(level3.split_table_files(dev)))
    if sealed is not None and sealed.descriptor is not None:
        out += _differs("sealed_test", testt, dict(level3.split_table_files(sealed)))
        bound = _sealed_dev_tables(sealed)
        if bound is None:
            out.append(f"the sealed test package's seal activity records no development_split_tables, so the "
                       f"development data are not bound by the sealed hash (R6-43)")
        elif bound != devt:
            out.append(f"{SET} split_tables.development differs from the development split tables recorded in the "
                       f"sealed test package's seal activity: the development data were changed after sealing "
                       f"(R6-43)")
    return out


def _member(pkg, hashes=False):
    d = pkg.descriptor if isinstance(pkg.descriptor, dict) else {}
    canon = getattr(pkg, "canonical_hash", None)
    if canon is None and d:
        try:
            canon = hashing.canonical_hash(d)
        except (ValueError, TypeError):
            canon = None
    m = {"root_name": os.path.basename(pkg.root),
         "name": d.get("name") if isinstance(d.get("name"), str) else None, "canonical_hash": canon}
    if hashes:
        m["sealed_hash"] = sealed_hash(pkg)
    return m


def set_block(pkg, opts):
    """The report's `set` block (R4-19) for a 3+C claim or a custody run: both members named with their hashes, the
    set.json binding and the sealed test package's own self-check result (build/spec_issues_P42.md)."""
    info, _ = set_info(pkg)
    set_json = None
    if isinstance(info, dict):
        st = info.get("sealed_test_package") if isinstance(info.get("sealed_test_package"), dict) else {}
        set_json = {"sealed_test_name": st.get("name"), "sealed_test_canonical_hash": st.get("canonical_hash"),
                    "split_json_sha256": info.get("split_json_sha256")}
    block = {"custody_env": custody_env_given(opts), "development": _member(pkg), "set_json": set_json,
             "sealed_test": None, "binding_problems": [], "members_pass": None}
    sealed = None
    if custody_env_given(opts):
        try:
            sealed = sealed_package(opts)
        except NotRun as e:
            block["binding_problems"] = [str(e)]
            block["members_pass"] = False
            return block
        m = _member(sealed, hashes=True)
        rep = sealed_report(opts)
        if isinstance(rep, dict):
            l3 = rep.get("level3") if isinstance(rep.get("level3"), dict) else {}
            m.update({"dataset_role": level3.declared_role(sealed), "level_claimed": rep.get("level_claimed"),
                      "level_confirmed": rep.get("level_confirmed"), "checks_pass": bool(l3.get("checks_pass")),
                      "summary": rep.get("summary"),
                      "not_passing": [{"id": c["id"], "status": c["status"]} for c in rep.get("checks", [])
                                      if c.get("status") in ("fail", "warn", "not-run")
                                      and "outside claimed level" not in str(c.get("reason", ""))
                                      and not str(c.get("reason", "")).startswith("not in scope")],
                      "report_content_sha256": rep.get("report_content_sha256")})
        block["sealed_test"] = m
    block["binding_problems"] = set_binding_problems(pkg, sealed)
    if sealed is not None:
        st = block["sealed_test"] or {}
        block["members_pass"] = bool(st.get("checks_pass")) and not block["binding_problems"]
    return block
