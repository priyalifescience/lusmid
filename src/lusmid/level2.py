"""Shared readers for the Level 2 files (Stage 2). Every Level 2 check reads its inputs through this module.

Each reader returns (data, problems):
- data: the parsed object (None when the file is missing or cannot be parsed). Schema errors do NOT make data
  None, so a check can still look at the parts that are there.
- problems: list of strings, empty when the file is present, parses and matches its schema. Missing file:
  ["<path> not found"]. A check turns these into Findings with its own severity and rule reference.

Results are cached on the Package object (pkg._l2) so several checks share one read.
Pointer resolution against the site's qms_index.csv: resolve(); it also records successful resolutions for the
report's pointer list (R15-08, R15-10).
"""
import csv
import datetime as dt
import functools
import io
import json
import os
import re

from jsonschema import Draft202012Validator, validators

from . import schemas, tables
from .canonical import loads_ijson, sha256_file

PROVENANCE = "provenance.json"
QUALITY = "quality.json"
EXCLUSIONS = "exclusions.csv"
DICTIONARY = "dictionary.csv"
REFS = "evidence/refs.json"
AUDIT_TRAIL = "evidence/audit_trail_refs.json"
RETENTION = "evidence/retention.json"
RETENTION_INPUTS = "evidence/retention_inputs.csv"
PREPROCESSING = "evidence/preprocessing.json"
RELEASE_REF = "release_ref.json"  # not listed in the descriptor (R5-03)

_JSON_FILES = {
    PROVENANCE: schemas.PROVENANCE_IRI,
    QUALITY: schemas.QUALITY_IRI,
    REFS: schemas.REFS_IRI,
    AUDIT_TRAIL: schemas.AUDIT_TRAIL_IRI,
    RETENTION: schemas.RETENTION_IRI,
    PREPROCESSING: schemas.PREPROCESSING_IRI,
    RELEASE_REF: schemas.RELEASE_REF_IRI,
}


def _cache(pkg):
    c = getattr(pkg, "_l2", None)
    if c is None:
        c = {}
        pkg._l2 = c
    return c


def _strict_int(_checker, instance):
    return isinstance(instance, int) and not isinstance(instance, bool)


# JSON Schema counts 999.0 as an integer (a number with a zero fraction). LUSMID counts and sizes must be JSON
# integers, so the Level 2 files are validated with a type checker that accepts only int (spec_issues_P28_frame.md
# P28F-3). The schemas themselves are unchanged.
_StrictValidator = validators.extend(
    Draft202012Validator, type_checker=Draft202012Validator.TYPE_CHECKER.redefine("integer", _strict_int))


@functools.lru_cache(maxsize=None)
def _strict_validator(iri):
    return _StrictValidator(schemas.registry().contents(iri), registry=schemas.registry())


def schema_errors(iri, instance):
    """(json-path, message) list like schemas.errors, with integers checked strictly (999.0 is not an integer)."""
    out = []
    for e in _strict_validator(iri).iter_errors(instance):
        for leaf in schemas._leaves(e):
            out.append((leaf.json_path, schemas.short(leaf.message)))
    return sorted(set(out))


# ---- RFC 3339 dates and times, checked against the calendar (spec_issues_P28_frame.md P28F-6) ------------
# re.A: \d is ASCII 0-9 only, so a value written with other Unicode digits is no date (P53-A4)
DATE_TIME_SHAPE = re.compile(r"^\d{4}-\d{2}-\d{2}[Tt]\d{2}:\d{2}", re.A)
DATE_SHAPE = re.compile(r"^\d{4}-\d{2}-\d{2}$", re.A)
_RFC3339 = re.compile(r"^(\d{4})-(\d{2})-(\d{2})[Tt](\d{2}):(\d{2}):(\d{2})(\.\d+)?([Zz]|[+-](\d{2}):(\d{2}))$", re.A)


def parse_datetime(s):
    """An RFC 3339 date-time with offset as an aware datetime, or None when the text is not one or names an
    impossible date or time (2026-02-30, 99:99:99, month 13, offset +25:00). A leap second (:60) is accepted and
    read as :59."""
    if not isinstance(s, str):
        return None
    m = _RFC3339.fullmatch(s)
    if not m:
        return None
    y, mo, d, h, mi, sec, frac, off, oh, om = m.groups()
    if int(sec) == 60:
        sec = "59"
    if oh is not None and (int(oh) > 23 or int(om) > 59):
        return None
    try:
        tz = dt.timezone.utc if off in ("Z", "z") else dt.timezone(
            (1 if off[0] == "+" else -1) * dt.timedelta(hours=int(oh), minutes=int(om)))
        micro = int((frac[1:] + "000000")[:6]) if frac else 0
        return dt.datetime(int(y), int(mo), int(d), int(h), int(mi), int(sec), micro, tzinfo=tz)
    except ValueError:
        return None


def parse_date(s):
    """An RFC 3339 full-date as a date, or None when it is not one or is not a real calendar day."""
    if not isinstance(s, str) or not DATE_SHAPE.fullmatch(s):
        return None
    try:
        return dt.date.fromisoformat(s)
    except ValueError:
        return None


def calendar_problems(data, rel, path="$"):
    """Problems for every string in a JSON document that has the shape of an RFC 3339 date or date-time but is not
    a real one. A date-time without an offset or with an impossible field is reported. Activity `parameters` are
    free-form settings, not RFC 3339 fields, and are not walked."""
    out = []
    if isinstance(data, dict):
        for k, v in data.items():
            if k != "parameters":
                out += calendar_problems(v, rel, f"{path}.{k}")
    elif isinstance(data, list):
        for i, v in enumerate(data):
            out += calendar_problems(v, rel, f"{path}[{i}]")
    elif isinstance(data, str):
        if DATE_TIME_SHAPE.match(data) and parse_datetime(data) is None:
            out.append(f"{rel}: {path}: {data!r} is not a valid RFC 3339 date-time with offset (real calendar date "
                       f"and time required)")
        elif DATE_SHAPE.match(data) and parse_date(data) is None:
            out.append(f"{rel}: {path}: {data!r} is not a valid RFC 3339 full-date (real calendar date required)")
    return out


_CALENDAR_CHECKED = {"provenance.json", "quality.json"}


def _schema_problems(iri, data, rel, limit=20):
    errs = schema_errors(iri, data)
    return [f"{rel}: {p}: {m}" for p, m in errs[:limit]] + (
        [f"{rel}: {len(errs) - limit} more schema errors"] if len(errs) > limit else [])


def json_kind(v):
    """'JSON null', 'a JSON array', 'a JSON string', ... for messages about a JSON value of the wrong type."""
    if v is None:
        return "JSON null"
    if isinstance(v, bool):
        return "a JSON boolean"
    if isinstance(v, (int, float)):
        return "a JSON number"
    return {list: "a JSON array", str: "a JSON string", dict: "a JSON object"}.get(type(v), type(v).__name__)


_SURROGATE = re.compile("[\\ud800-\\udfff]")


def lone_surrogate_path(v, path=""):
    """The JSON path (a/b/0) of the first key or string holding a lone surrogate, or None when there is none."""
    if isinstance(v, str):
        return path if _SURROGATE.search(v) else None
    if isinstance(v, dict):
        for k, x in v.items():
            p = f"{path}/{k}" if path else str(k)
            if _SURROGATE.search(str(k)):
                return p
            found = lone_surrogate_path(x, p)
            if found is not None:
                return found
    elif isinstance(v, list):
        for i, x in enumerate(v):
            found = lone_surrogate_path(x, f"{path}/{i}" if path else str(i))
            if found is not None:
                return found
    return None


def read_json(pkg, rel, iri=None):
    """(object or None, problems) for a JSON file in the package, validated against `iri` if given."""
    iri = iri or _JSON_FILES.get(rel)
    key = ("json", rel, iri)  # cache per schema: a read without a schema must not hide schema problems (P36)
    c = _cache(pkg)
    if key in c:
        return c[key]
    if not pkg.exists(rel):
        out = (None, [f"{rel} not found"])
    else:
        try:
            with open(pkg.path(rel), encoding="utf-8") as f:
                data, ijson = loads_ijson(f.read())
        except (ValueError, UnicodeDecodeError) as e:
            out = (None, [f"{rel} is not valid UTF-8 JSON: {e}"])
        else:
            if ijson:  # R5-01a (CC-05): duplicate member names, NaN, Infinity, 1e400, noncharacters
                out = (None, [f"{rel} is not I-JSON (R5-01a): {p}" for p in ijson])
                c[key] = out
                return out
            if not isinstance(data, dict):
                # P50: every LUSMID evidence file is a JSON object (its schema says so). A list, string, number or
                # null root is one problem, and the readers' callers never see a non-object (they called .get on
                # it and crashed: release_ref.json, provenance.json, quality.json).
                out = (None, [f"{rel} holds {json_kind(data)}, not a JSON object"])
                c[key] = out
                return out
            bad = lone_surrogate_path(data)
            if bad is not None:
                # P50: a \udc00 escape without its pair parses in Python but is no Unicode text (RFC 8259 8.2,
                # I-JSON); IDs and names holding one crashed every later UTF-8 encode (hashes of ID lists, reports)
                out = (None, [f"{rel} is not valid UTF-8 JSON: the string at {bad or '(root)'} holds a lone UTF-16 "
                              "surrogate escape (\\uD800-\\uDFFF without its pair), which is not Unicode text"])
                c[key] = out
                return out
            probs = _schema_problems(iri, data, rel) if iri else []
            if rel in _CALENDAR_CHECKED:
                probs += calendar_problems(data, rel)
            out = (data, probs)
    c[key] = out
    return out


def provenance(pkg):
    return read_json(pkg, PROVENANCE)


def quality(pkg):
    return read_json(pkg, QUALITY)


def audit_trail_refs(pkg):
    return read_json(pkg, AUDIT_TRAIL)


def retention(pkg):
    return read_json(pkg, RETENTION)


def preprocessing(pkg):
    return read_json(pkg, PREPROCESSING)


def release_ref(pkg):
    return read_json(pkg, RELEASE_REF)


def refs(pkg):
    """({ref_id: pointer}, problems) from evidence/refs.json (5.7, R5-13). A duplicate ref_id is a problem."""
    data, problems = read_json(pkg, REFS)
    out = {}
    if isinstance(data, dict):
        items = data.get("refs")
        for p in (items if isinstance(items, list) else []):
            if isinstance(p, dict) and isinstance(p.get("ref_id"), str):
                if p["ref_id"] in out:
                    problems = problems + [f"{REFS}: ref_id {p['ref_id']!r} is listed more than once"]
                out[p["ref_id"]] = p
    return out, problems


def _dict_rows(lines):
    reader = csv.DictReader(lines)
    header = [h.strip() for h in (reader.fieldnames or [])]
    return header, [{(k or "").strip(): (v if v is not None else "") for k, v in r.items()} for r in reader]


def read_csv(pkg_or_path, rel_or_key, columns_key=None):
    """(rows as list of dicts, header, problems) for an evidence CSV. `columns_key` names an entry of
    data/schemas/csv_columns.json; missing required columns are problems. Accepts (pkg, rel) or (None, abs path)."""
    if pkg_or_path is None:
        full, rel = rel_or_key, os.path.basename(rel_or_key)
        if not os.path.isfile(full):
            return None, [], [f"{rel} not found"]
    else:
        pkg, rel = pkg_or_path, rel_or_key
        key = ("csv", rel, columns_key)  # P53-B9: the column problems depend on the key, not on check order
        c = _cache(pkg)
        if key in c:
            return c[key]
        if not pkg.exists(rel):
            c[key] = (None, [], [f"{rel} not found"])
            return c[key]
        full = pkg.path(rel)
    try:
        try:
            # P51: streamed (a whole-file read kept the text and a 4-bytes-per-character StringIO copy beside the
            # rows). Invalid UTF-8 is re-read whole so the message keeps its absolute byte position.
            with open(full, encoding="utf-8-sig", newline="") as f:
                header, rows = _dict_rows(f)
        except UnicodeDecodeError:
            with open(full, encoding="utf-8-sig", newline="") as f:
                text = f.read()
            header, rows = _dict_rows(io.StringIO(text))
        problems = []
    except (UnicodeDecodeError, csv.Error) as e:
        out = (None, [], [f"{rel} cannot be read as UTF-8 CSV: {e}"])
    else:
        if columns_key:
            want = schemas.csv_columns()[columns_key]["columns"]
            missing = [col for col in want if col not in header]
            if missing:
                problems.append(f"{rel} lacks required columns {missing} ({schemas.csv_columns()[columns_key]['clause']})")
        out = (rows, header, problems)
    if pkg_or_path is not None:
        _cache(pkg_or_path)[("csv", rel, columns_key)] = out
    return out


def exclusions(pkg):
    """(rows or None, problems). None with ['exclusions.csv not found'] when the file is absent (R9-05 requires it
    only when something was excluded or cleaned; the check decides)."""
    rows, _, problems = read_csv(pkg, EXCLUSIONS, "exclusions.csv")
    return rows, problems


def retention_inputs(pkg):
    rows, _, problems = read_csv(pkg, RETENTION_INPUTS, "evidence/retention_inputs.csv")
    return rows, problems


# ---- package tables -----------------------------------------------------------------------------------

def data_tables(pkg, roles=("data",)):
    """[(resource, Table Schema dict)] for every table resource with one of `roles` and a readable schema."""
    out = []
    for r, s in tables.table_resources(pkg):
        if r.get("lusmid:role") in roles and isinstance(s, dict):
            out.append((r, s))
    return out


def rows(pkg, resource):
    """tables.Table for a resource (cached by lusmid.tables); .header, .rows (lists of raw cell strings for CSV),
    .error for read problems."""
    return tables.read(pkg, resource)


def row_count(pkg, resource):
    t = tables.read(pkg, resource)
    return None if t.error else len(t.rows)


def resource_by_path(pkg):
    return {str(r.get("path")): r for r in pkg.resources}


def resource_by_name(pkg):
    return {str(r.get("name")): r for r in pkg.resources}


def file_sha256(pkg, rel):
    """Lower-case hex sha256 of a package file, or None when absent."""
    return sha256_file(pkg.path(rel)) if pkg.exists(rel) else None


def declared_sha256(resource):
    """Hex sha256 from a resource's `hash` ('sha256:<hex>'), lower-cased, or None."""
    h = str(resource.get("hash", ""))
    return h[7:].lower() if h.startswith("sha256:") else None


# ---- individual IDs (owner decision 5, 9 Dec 2026, correction L2) ------------------------------------------

ACTOR_ROLES = ("actor", "reviewed_by", "approved_by")


def system_ids(pkg):
    """IDs the package declares as system accounts: provenance agents of kind `system`, and alcoaMap constants of
    the actor roles (actor, reviewed_by, approved_by) with actor_kind = system, in any data or file-set-index table.
    Such an ID never identifies an individual (owner decision 5, L2)."""
    c = _cache(pkg)
    if "system_ids" in c:
        return c["system_ids"]
    out = set()
    prov, _ = provenance(pkg)
    for a in (prov.get("activities") or []) if isinstance(prov, dict) else []:
        for g in (a.get("agents") or []) if isinstance(a, dict) else []:
            if isinstance(g, dict) and g.get("kind") == "system" and str(g.get("id") or "").strip():
                out.add(str(g["id"]).strip())
    for _, s in data_tables(pkg, roles=("data", "fileset-index")):
        amap = s.get("lusmid:alcoaMap") if isinstance(s.get("lusmid:alcoaMap"), dict) else {}
        for role, v in amap.items():
            if role in ACTOR_ROLES and isinstance(v, dict) and v.get("actor_kind") == "system" and \
                    str(v.get("constant") or "").strip():
                out.add(str(v["constant"]).strip())
    c["system_ids"] = out
    return out


def actor_regex(pkg):
    """Compiled lusmid.actor_id_pattern, or None when it is missing or invalid (P2-PII-01 / P2-ALC-02 report that)."""
    pat = pkg.lusmid.get("actor_id_pattern")
    try:
        return re.compile(pat) if isinstance(pat, str) and pat else None
    except re.error:
        return None


def individual_id(pkg, value):
    """Owner decision 5 (9 Dec 2026, L2), the one definition of an individual ID: the value fully matches
    lusmid.actor_id_pattern and is not a declared system ID (system_ids). Returns None when it is one, else
    'empty', 'pattern' (does not fully match; not tested when the pattern is missing or invalid) or 'system'."""
    v = _n(value)
    if not v:
        return "empty"
    rx = actor_regex(pkg)
    if rx is not None and not rx.fullmatch(v):
        return "pattern"
    if v in system_ids(pkg):
        return "system"
    return None


# ---- QMS index and pointer resolution --------------------------------------------------------------------

def qms_index(opts):
    """(index {ref_id: row} or None, problem, missing_input) - the P2-REC-01 reader, shared (R13-10).
    missing_input True means no index was given or it cannot be opened (a check reports not-run); False means
    the file is bad (a fail)."""
    cached = getattr(opts, "_l2_qms", None)
    if cached is not None:
        return cached
    from .checks.p2_gmp_l1 import _qms_index
    out = _qms_index(opts)
    try:
        opts._l2_qms = out
    except AttributeError:
        pass
    return out


def qms_index_meta_path(opts):
    """Path of the companion qms_index.meta.json (R13-10a): '<index stem>.meta.json' or 'qms_index.meta.json'
    beside the index. None when no index was given or no companion exists."""
    path = getattr(opts, "qms_index", None)
    if not path:
        return None
    for m in (os.path.splitext(path)[0] + ".meta.json", os.path.join(os.path.dirname(path), "qms_index.meta.json")):
        if os.path.isfile(m):
            return m
    return None


def qms_index_meta(opts):
    """(meta dict or None, problems) for the companion file, validated against qms_index_meta.schema.json."""
    m = qms_index_meta_path(opts)
    if m is None:
        return None, ["no qms_index.meta.json beside the QMS index (R13-10a)"]
    try:
        with open(m, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError, UnicodeDecodeError) as e:
        return None, [f"the QMS index metadata file (qms_index.meta_file) cannot be read: {type(e).__name__}"]
    # CC-02 (R15-08a): no file name in the message; the report records it as qms_index.meta_file
    return data, _schema_problems(schemas.QMS_META_IRI, data, "qms_index.meta_file")


# QMS statuses that mean "in force". Not part of resolution (R15-10: found, with matching hash where given); a
# check that needs an in-force record asks for it with require_active=True or reads qms_status()
# (spec_issues_P28_frame.md P28F-11; narrows rows 29 / 46 and P21-2).
ACTIVE = {"effective", "approved", "current", "active"}


def _n(v):
    return str(v if v is not None else "").strip()


def qms_status(opts, ref_id):
    """The QMS index status of a record (lower case), or None when there is no index or no such row."""
    index, _problem, _missing = qms_index(opts)
    row = (index or {}).get(_n(ref_id))
    return None if row is None else _n(row.get("status")).lower()


def resolve(opts, pointer, expect_kind=None, at=None, require_active=False):
    """Resolve one pointer object (as in evidence/refs.json, 5.7) against the QMS index (R13-10, R15-10).

    Returns (status, problems): status is 'resolved', 'mismatch' (found in the index, but system, document_id,
    version, sha256 or bound_sha256 differ: checked and wrong, owner decision 1b of 9 Dec 2026), 'unresolved'
    (index present, pointer not found, of the wrong kind, not in force when require_active, or outside its
    effective period when `at` is given) or 'no-index' (no index given or it cannot be opened: the caller decides
    between not-run and fail). A caller that needs a resolved pointer treats 'mismatch' like 'unresolved'.
    Checked (R15-10, "found ... with matching hash where given"): ref_id present in the index; system,
    document_id, version equal; sha256 (if the pointer has one) equal to the index sha256; bound_sha256 (if the
    pointer has one) among the index bound_sha256 values. The QMS record status is NOT a resolution condition: a
    closed change control or a validation report superseded after use still resolves (read it with qms_status).
    require_active=True adds the in-force rule (status in ACTIVE) for checks that need it per kind (P2-GOV-01,
    P2-REL-01). `at` (an RFC 3339 date or date-time string), if given, must lie inside effective_from..effective_to.
    A resolved or mismatched pointer is recorded for the report's pointer list (a mismatch is never overwritten)."""
    if not isinstance(pointer, dict) or not pointer.get("ref_id"):
        return "unresolved", ["pointer has no ref_id"]
    rid = _n(pointer["ref_id"])
    if expect_kind and pointer.get("kind") not in (expect_kind if isinstance(expect_kind, (set, tuple, list))
                                                  else {expect_kind}):
        return "unresolved", [f"pointer {rid!r} is of kind {pointer.get('kind')!r}, expected {expect_kind}"]
    index, problem, missing = qms_index(opts)
    if index is None:
        return ("no-index" if missing else "unresolved"), [problem]
    row = index.get(rid)
    if row is None:
        return "unresolved", [f"pointer {rid!r} is not in the QMS index (R13-10)"]
    probs = []
    for k in ("system", "document_id", "version"):
        if pointer.get(k) is not None and _n(row.get(k)) != _n(pointer.get(k)):
            probs.append(f"pointer {rid!r}: QMS index {k} {row.get(k)!r} differs from {pointer.get(k)!r}")
    sha = _n(pointer.get("sha256")).lower()
    if sha and _n(row.get("sha256")).lower() != sha:
        probs.append(f"pointer {rid!r}: QMS index sha256 differs from the pointer's sha256")
    bound = _n(pointer.get("bound_sha256")).lower()
    if bound:
        cited = {b.strip().lower() for b in _n(row.get("bound_sha256")).split(";") if b.strip()}
        if bound not in cited:
            probs.append(f"pointer {rid!r}: the QMS record does not cite bound_sha256 {bound[:12]}...")
    if probs:
        from .checks.p2_gmp_l1 import _resolved
        _resolved(opts, rid, pointer.get("kind"), "mismatch")
        return "mismatch", probs
    st = _n(row.get("status")).lower()
    if require_active and st not in ACTIVE:
        probs.append(f"pointer {rid!r}: QMS record status is {row.get('status')!r}; only {sorted(ACTIVE)} count")
    if at:
        day = str(at)[:10]
        ef, et = _n(row.get("effective_from"))[:10], _n(row.get("effective_to"))[:10]
        if ef and day < ef:
            probs.append(f"pointer {rid!r}: {day} is before effective_from {ef}")
        if et and day > et:
            probs.append(f"pointer {rid!r}: {day} is after effective_to {et}")
    if probs:
        return "unresolved", probs
    from .checks.p2_gmp_l1 import _resolved
    _resolved(opts, rid, pointer.get("kind"))
    return "resolved", []


def resolve_ref_id(pkg, opts, ref_id, expect_kind=None, at=None, require_active=False):
    """Resolve a pointer named by ref_id (looked up in evidence/refs.json first, R5-13)."""
    refs_map, rp = refs(pkg)
    p = refs_map.get(ref_id)
    if p is None:
        return "unresolved", [f"pointer {ref_id!r} is not listed in {REFS} (R5-13)"] + rp[:1]
    return resolve(opts, p, expect_kind=expect_kind, at=at, require_active=require_active)
