"""Shared readers for the Level 3 files (Stage 3, P31). Every Level 3 check reads its inputs through this module.

Readers follow the level2 convention: (data, problems), cached on the Package (pkg._l2, shared with level2).
A missing file gives data None and ["<path> not found"]; schema errors are problems but never make data None.

Build decisions recorded in build/spec_issues_P31.md:
- criticality is read from evidence/intended_use.json. When it is missing or not one of the two values, the
  validator treats the package as critical (the stricter reading): severities stay E and R4-11 applies (P31-3).
- dataset_role missing is treated as `full` for scoping; P1-DP-01 already fails the descriptor at Level 3 (P31-2).
- the first test use is the earliest used_at (or first_acceptance_test_at) in test_usage_log.csv (module C) or
  evidence/test_events.csv (R6-45a); without either, checks that need it report not-run (P3-INT-02, P3-PRE-01).
  Only rows with purpose acceptance_test count when the file has a `purpose` column, and an unreadable time of
  such a row is reported, never skipped (spec_issues_P40_A.md P40-A1, P40-A2).
"""
from . import level2, schemas
from .registry import Finding, NotRun

INTENDED_USE = "evidence/intended_use.json"
SPLIT = "evidence/split.json"
SPLITS = "evidence/splits.csv"
LABELS = "evidence/labels.json"
MONITORING_BASELINE = "evidence/monitoring_baseline.json"
MODEL_BINDINGS = "evidence/model_bindings.csv"
TEST_EVENTS = "evidence/test_events.csv"
TEST_USAGE_LOG = "evidence/test_usage_log.csv"  # module C (6.14); read only for the first test use
HITL_LOG = "evidence/hitl_log.parquet"

ROLES = ("development", "test", "monitoring", "full")
SPLIT_NAMES = ("train", "tune", "test")
SPLIT_VALUES = SPLIT_NAMES + ("unused", "excluded")
CRITICAL, NON_CRITICAL = "critical", "non_critical"


# ---- descriptor facts -------------------------------------------------------------------------------------

def dataset_role(pkg):
    """lusmid.dataset_role, or 'full' when it is absent or not one of the four values (P31-2)."""
    r = pkg.lusmid.get("dataset_role")
    return r if r in ROLES else "full"


def scope_role(pkg):
    """The role that selects the Level 3 checks (R4-18). Equal to dataset_role, except for a monitoring package
    (baseline data only) whose splits.csv assigns records to the test split, or to more than one of train and tune:
    it is checked as `full` (a test split is present) or `development` (train and tune), so the monitoring role
    cannot switch the split, label and leak checks off for data it does not hold by definition (P53-B5)."""
    role = dataset_role(pkg)
    if role != "monitoring" or not pkg.exists(SPLITS):
        return role
    rows, _, _ = splits_rows(pkg)
    present = {str(r.get("split", "") or "").strip() for r in rows or [] if isinstance(r, dict)} & set(SPLIT_NAMES)
    if "test" in present:
        return "full"
    if len(present) > 1:
        return "development"
    return role


def declared_role(pkg):
    """The role exactly as declared (None when absent)."""
    r = pkg.lusmid.get("dataset_role")
    return r if isinstance(r, str) else None


# ---- JSON evidence ----------------------------------------------------------------------------------------

def intended_use(pkg):
    return level2.read_json(pkg, INTENDED_USE, schemas.INTENDED_USE_IRI)


def split(pkg):
    return level2.read_json(pkg, SPLIT, schemas.SPLIT_IRI)


def labels(pkg):
    return level2.read_json(pkg, LABELS, schemas.LABELS_IRI)


def monitoring_baseline(pkg):
    return level2.read_json(pkg, MONITORING_BASELINE, schemas.MONITORING_BASELINE_IRI)


def criticality(pkg):
    """'critical' or 'non_critical' as declared in intended_use.json, else None."""
    iu, _ = intended_use(pkg)
    c = iu.get("criticality") if isinstance(iu, dict) else None
    return c if c in (CRITICAL, NON_CRITICAL) else None


def is_critical(pkg):
    """True unless intended_use.json declares non_critical (missing or invalid counts as critical, P31-3)."""
    return criticality(pkg) != NON_CRITICAL


def crit_sev(pkg):
    """R4-16: severity of P3-LAB-01, P3-SPL-04 and P3-SPL-05 (E when critical, W when non_critical)."""
    return "E" if is_critical(pkg) else "W"


def hitl_declared(pkg):
    """R4-18 last row: human in the loop is declared in intended_use.json (`human_in_the_loop.declared` true)."""
    iu, _ = intended_use(pkg)
    h = iu.get("human_in_the_loop") if isinstance(iu, dict) else None
    return isinstance(h, dict) and h.get("declared") is True


def as_list(v):
    """v when it is a list, else [] (a wrong JSON type is a schema problem the checks report, never a crash; P40-A4)."""
    return v if isinstance(v, list) else []


# ---- model rules (CODE01-B CC-20: R6-25a to R6-25e, Table 6.13.1-A, Annex G) -------------------------------------

MODEL_FAMILIES_FILE = "model_families.json"
DECISION, ASSIST = "decision", "assist"


def model_families_data():
    """The pinned model rules per regulatory baseline (data/model_families.json), cached."""
    if "rules" not in _MODEL_RULES:
        import json
        import os
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", MODEL_FAMILIES_FILE),
                  encoding="utf-8") as f:
            _MODEL_RULES["rules"] = json.load(f)
    return _MODEL_RULES["rules"]


_MODEL_RULES = {}


def model_rules(pkg):
    """(baseline id, rules dict, note) for the package (R6-25e): the baseline named in lusmid.regulatory_baseline when
    it defines model rules, else the default baseline; `note` says why the default was used ('' when the package's
    own baseline is used)."""
    data = model_families_data()
    default = data["default_baseline"]
    named = pkg.lusmid.get("regulatory_baseline") if pkg.descriptor is not None else None
    if isinstance(named, str) and named in data["baselines"]:
        return named, data["baselines"][named], ""
    if isinstance(named, str) and named.strip():
        note = (f"the package names baseline {named!r}, which defines no model rules, so it is checked against the "
                f"default baseline {default!r} (R6-25e)")
    else:
        note = f"the package names no regulatory baseline, so it is checked against {default!r} (R6-25e)"
    return default, data["baselines"][default], note


def model_components(pkg):
    """The `model_components` value of intended_use.json: a list (possibly empty), or None when the file cannot be
    read, is not an object, or has no list there."""
    iu, _ = intended_use(pkg)
    if not isinstance(iu, dict):
        return None
    v = iu.get("model_components")
    return v if isinstance(v, list) else None


def component_role(c):
    """R6-25b: a missing or unknown role is read as `decision`."""
    r = c.get("role") if isinstance(c, dict) else None
    return r if r in (DECISION, ASSIST) else DECISION


def component_class(c, rules):
    """The declared model_class when it is one of the baseline's classes, else None (R6-25b: read as not
    static_deterministic)."""
    v = c.get("model_class") if isinstance(c, dict) else None
    return v if v in rules["classes"] else None


def describe_component(i, c):
    """'component 1 {family, class, role}' as written, for findings."""
    if not isinstance(c, dict):
        return f"component {i} (not an object)"
    parts = [str(c.get(k)) if c.get(k) is not None else f"no {k}" for k in ("model_family", "model_class", "role")]
    return f"component {i} {{{', '.join(parts)}}}"


def subgroups(pkg):
    """[subgroup dict] from intended_use.json (only dicts with a string id)."""
    iu, _ = intended_use(pkg)
    sg = iu.get("subgroups") if isinstance(iu, dict) else None
    return [s for s in as_list(sg) if isinstance(s, dict) and isinstance(s.get("id"), str)]


def input_features(pkg):
    iu, _ = intended_use(pkg)
    f = iu.get("input_features") if isinstance(iu, dict) else None
    return [x for x in as_list(f) if isinstance(x, str)]


# ---- CSV evidence -----------------------------------------------------------------------------------------

def splits_rows(pkg):
    """(rows or None, header, problems) of evidence/splits.csv."""
    return level2.read_csv(pkg, SPLITS, SPLITS)


def model_bindings(pkg):
    return level2.read_csv(pkg, MODEL_BINDINGS, MODEL_BINDINGS)


def test_events(pkg):
    """(rows or None, header, problems) of evidence/test_events.csv (R6-45a). CODE01-B CC-36: the time column is
    `used_at` or its alias `first_acceptance_test_at` (one of the two is required); rows of a file that has only the
    alias are returned with `used_at` set from it, so every reader compares the same time."""
    rows, header, problems = level2.read_csv(pkg, TEST_EVENTS, TEST_EVENTS)
    if rows is None:
        return rows, header, problems
    if not any(c in header for c in USE_TIME_COLUMNS):
        problems = list(problems) + [f"{TEST_EVENTS} lacks a time column: used_at or first_acceptance_test_at "
                                     f"(R6-45a)"]
    elif "used_at" not in header:
        rows = [dict(r, used_at=r.get("first_acceptance_test_at")) for r in rows]
    return rows, header, problems


def hitl_log(pkg):
    """(rows as list of dicts or None, header, problems) of evidence/hitl_log.parquet."""
    key = ("parquet", HITL_LOG)
    c = level2._cache(pkg)
    if key in c:
        return c[key]
    if not pkg.exists(HITL_LOG):
        out = (None, [], [f"{HITL_LOG} not found"])
    else:
        try:
            import pyarrow.parquet as pq
            t = pq.read_table(pkg.path(HITL_LOG))
            header = list(t.column_names)
            out = (t.to_pylist(), header, [])
        except Exception as e:  # noqa: BLE001 - any Arrow read problem is a finding, not a crash
            out = (None, [], [f"{HITL_LOG} cannot be read as Parquet: {type(e).__name__}: "
                              f"{_package_relative(pkg, str(e))}"])
        else:
            want = schemas.csv_columns()[HITL_LOG]["columns"]
            missing = [col for col in want if col not in header]
            if missing:
                out = (out[0], header, [f"{HITL_LOG} lacks required columns {missing} "
                                        f"({schemas.csv_columns()[HITL_LOG]['clause']})"])
            out = (out[0], header, out[2] + parquet_content_problems(t, HITL_LOG, HITL_LOG))
    c[key] = out
    return out


def _arrow_kind(typ):
    """'string', 'number', 'timestamp_tz', 'timestamp_naive', 'null' or 'other' for a pyarrow DataType."""
    import pyarrow as pa
    if pa.types.is_dictionary(typ):
        typ = typ.value_type
    if pa.types.is_null(typ):
        return "null"
    if pa.types.is_string(typ) or pa.types.is_large_string(typ):
        return "string"
    if pa.types.is_integer(typ) or pa.types.is_floating(typ) or pa.types.is_decimal(typ):
        return "number"
    if pa.types.is_timestamp(typ):
        return "timestamp_tz" if typ.tz else "timestamp_naive"
    return "other"


_TYPE_OK = {"string": {"string"}, "number": {"number"}, "string_or_number": {"string", "number"},
            "datetime": {"string", "timestamp_tz"}}
_TYPE_WORDS = {"string": "text (string)", "number": "a number", "string_or_number": "text or a number",
               "datetime": "a timezone-aware timestamp or RFC 3339 text with offset"}


def parquet_content_problems(table, rel, columns_key):
    """CODE01-B CC-18 (R6-38, R6-47; P56b AB16): the Table Schema of a Parquet evidence file, from csv_columns.json
    `types` and `may_be_empty`: the file has at least one row, and each listed column present has its type. A column
    with no value at all (Arrow null type) passes only where the column may be empty. A naive timestamp fails."""
    spec = schemas.csv_columns()[columns_key]
    clause = spec["clause"]
    out = []
    if table.num_rows == 0:
        out.append(f"{rel} has no rows: the file holds at least one row ({clause})")
    may_be_empty = set(spec.get("may_be_empty") or [])
    for col, want in (spec.get("types") or {}).items():
        if col not in table.column_names:
            continue
        kind = _arrow_kind(table.schema.field(col).type)
        if kind == "null" and (col in may_be_empty or table.num_rows == 0):
            continue
        if kind not in _TYPE_OK[want]:
            got = {"timestamp_naive": "a timestamp without a time zone (naive)", "null": "no values (null type)"}.get(
                kind, str(table.schema.field(col).type))
            out.append(f"{rel} column {col} is {got}, not {_TYPE_WORDS[want]} ({clause})")
    return out


def _package_relative(pkg, text):
    """text with the package's absolute root (either slash form) replaced by nothing, so a message names the
    package-relative path and the report does not depend on the folder (P40-C8)."""
    root = str(pkg.root).rstrip("\\/")
    for r in dict.fromkeys((root, root.replace("\\", "/"), root.replace("/", "\\"))):
        for sep in ("/", "\\"):
            text = text.replace(r + sep, "")
        text = text.replace(r, ".")
    return text


ACCEPTANCE_TEST = "acceptance_test"
USE_TIME_COLUMNS = ("first_acceptance_test_at", "used_at")


def _usage_times(pkg, rel, columns_key=None):
    """([aware datetime], [problem]) of the acceptance-test uses in `rel` (R6-45a). When the file has a `purpose`
    column only rows with purpose acceptance_test count (P40-A1). A non-empty time of such a row that is not an
    RFC 3339 date-time with offset is a problem, never skipped (P40-A2): the first test use cannot be shown."""
    rows, header, _ = level2.read_csv(pkg, rel, columns_key)
    times, problems = [], []
    for i, r in enumerate(rows or [], start=1):
        if "purpose" in header and str(r.get("purpose") or "").strip() != ACCEPTANCE_TEST:
            continue
        first = None
        for col in USE_TIME_COLUMNS:
            raw = str(r.get(col) or "").strip()
            if not raw:
                continue
            t = level2.parse_datetime(raw)
            if t is None:
                problems.append(f"{rel} data row {i}: {col} {raw!r} is not an RFC 3339 date-time with offset; the "
                                f"first test use cannot be shown (R6-45a)")
            elif first is None:
                first = t
        if first is not None:
            times.append(first)
    return times, problems


def _usage_sources(pkg):
    return [(rel, TEST_EVENTS if rel == TEST_EVENTS else None) for rel in (TEST_USAGE_LOG, TEST_EVENTS)
            if pkg.exists(rel)]


def acceptance_time_problems(pkg):
    """[(file, message)] for acceptance-test rows whose time cannot be read (P40-A2). P3-INT-02 and P3-PRE-01
    fail on each (E): an unreadable row may hide an earlier use."""
    return [(rel, p) for rel, key in _usage_sources(pkg) for p in _usage_times(pkg, rel, key)[1]]


def first_test_use(pkg):
    """(earliest acceptance-test use as an aware datetime, source file) from test_usage_log.csv (module C) or
    evidence/test_events.csv (R6-45a). Raises NotRun when neither file exists or neither holds an acceptance-test
    use with a readable time (P3-INT-02: never pass). Rows whose time cannot be read are left out here; the checks
    report them with acceptance_time_problems."""
    found = []
    for rel, key in _usage_sources(pkg):
        times, _ = _usage_times(pkg, rel, key)
        if times:
            found.append((min(times), rel))
    if not found:
        have = [rel for rel, _ in _usage_sources(pkg)]
        if have:
            raise NotRun(f"{' and '.join(have)} hold no acceptance-test use with a readable time (R6-45a)")
        raise NotRun(f"no {TEST_USAGE_LOG} (module C) and no {TEST_EVENTS}: the first test use is unknown (R6-45a)")
    return min(found)


# ---- records and splits -----------------------------------------------------------------------------------

def record_key_field(schema):
    """The column that identifies a record (R6-27): the single-column primaryKey, else lusmid_record_id."""
    pk = schema.get("primaryKey") if isinstance(schema, dict) else None
    if isinstance(pk, str):
        return pk
    if isinstance(pk, list) and len(pk) == 1 and isinstance(pk[0], str):
        return pk[0]
    return "lusmid_record_id"


def record_ids(pkg):
    """{table name: [record id strings in file order]} for every data table (role data)."""
    out = {}
    for r, s in level2.data_tables(pkg):
        t = level2.rows(pkg, r)
        if t.error:
            continue
        col = t.column(record_key_field(s))
        if col is not None:
            out[str(r.get("name"))] = ["" if v is None else str(v) for v in col]
    return out


def split_table_names(pkg):
    """Names of the split tables: the data tables named in split.json `tables`, else every data table (P32-8;
    the same rule as checks/l3_use.split_tables)."""
    names = [str(r.get("name")) for r, _ in level2.data_tables(pkg)]
    sp, _ = split(pkg)
    chosen = sp.get("tables") if isinstance(sp, dict) else None
    if isinstance(chosen, list):
        pick = [n for n in names if n in chosen]
        if pick:
            return pick
    return names


def list_hash(entries):
    """sha256 (hex) of the UTF-8 text of the sorted '<sha256>  <path>\\n' lines of [(path, sha256)]: the form of the
    transfer control total and of split.json dataset_hash (SPEC_CORRECTIONS R3)."""
    import hashlib
    return hashlib.sha256("".join(sorted(f"{h}  {p}\n" for p, h in entries)).encode("utf-8")).hexdigest()


def split_table_files(pkg):
    """[(path, sha256 or None)] of the files of the split tables (split_table_names), in resource order."""
    by_name = {str(r.get("name")): r for r, _ in level2.data_tables(pkg)}
    out = []
    for n in split_table_names(pkg):
        p = by_name[n].get("path") if n in by_name else None
        for x in (p if isinstance(p, list) else [p]):
            if isinstance(x, str) and x:
                out.append((x, level2.file_sha256(pkg, x)))
    return out


def split_of(pkg):
    """{(table, record_id): split} from splits.csv. A row with no table (no `table` column or an empty cell) is
    keyed to the only split table; with several split tables its table is '' (P3-SPL-01 reports it) and
    split_lookup places it by record id (P40-A8)."""
    rows, header, _ = splits_rows(pkg)
    names = split_table_names(pkg)
    default = names[0] if len(names) == 1 else ""
    out = {}
    for r in rows or []:
        table = str(r.get("table", "")).strip() if "table" in header else default
        out.setdefault((table or default, str(r.get("record_id", "")).strip()), str(r.get("split", "")).strip())
    return out


def split_lookup(so, table, record_id):
    """The split of (table, record_id) in split_of `so`; a splits.csv row that names no table matches the record
    id in any split table (P40-A8)."""
    v = so.get((table, record_id))
    return v if v is not None else so.get(("", record_id))


def records_in_split(pkg, name):
    """[(table, record_id)] assigned to split `name`."""
    return [k for k, v in split_of(pkg).items() if v == name]


def findings_from(problems, rule, where, sev="E", limit=20):
    """Problems (strings) as Findings with the rule reference appended."""
    out = [Finding(sev, f"{p} ({rule})", where) for p in problems[:limit]]
    if len(problems) > limit:
        out.append(Finding(sev, f"{len(problems) - limit} more problems of this kind ({rule})", where))
    return out
