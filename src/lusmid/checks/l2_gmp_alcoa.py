"""Level 2 checks P2-ALC-01, P2-ALC-02, P2-ALC-03, P2-ALC-04, P2-ALC-05, P2-MAN-01 (spec 4.5). Owner: P22.

ALCOA+ role mapping of GMP tables (6.5: R6-06, R6-06a, R6-07, R6-08, R6-09), source times (R7-04a), actor IDs in
private mode (R13-05) and manual transcription of critical fields (P2-MAN-01). See build/STAGE2_DESIGN.md and
build/spec_issues_P22.md for the decisions taken where the spec is silent.

Scoping by record class is done centrally (lusmid/scoping.py). Helpers used by P23 (l2_gmp_records.py) are
public names here: alcoa_map, role_column, excluded_record_ids, pointer_problems, lineage_methods, table_name.
"""
import re

from .. import cards, level2, tables, values
from ..registry import Finding, check
from .p1_tables import Capped, _fields, _is_missing, _missing_values, row_no
from .p2_gmp_l1 import ACTOR_ROLES, _gmp_tables

# R6-06 table: roles that are MUST for every GMP table. record_status and system_of_record_ref may be carried by
# the table keys lusmid:recordStatus / lusmid:systemOfRecord instead (P16-27).
MANDATORY = ("record_id", "actor", "actor_role", "recorded_at", "source_system_id")
TABLE_KEY_ROLES = {"record_status": "lusmid:recordStatus", "system_of_record_ref": "lusmid:systemOfRecord"}
# instrument_or_equipment_id is MUST "in qc-results and batch-process": tables marked as one of their profile
# tables (lusmid:profileTable, P16-24); time series belong to batch-process (R6-24). spec_issues_P22 row 2.
PROFILE_TABLES = {"qc_results", "batch", "time_series"}
NO_NULL = ("actor", "recorded_at", "source_system_id")  # "actor, timestamp and source roles have no nulls"
# batch_or_material_id is MUST "where the record relates to one": shown by a batch, lot or material column.
BATCH_COL = re.compile(r"(^|_)(batch|lot|material)(_(id|no|number|code))?$", re.I)
TIME_ROLES = ("recorded_at", "reviewed_at", "approved_at")
REVIEW_ROLES = ("review_status", "reviewed_by", "reviewed_at", "approved_by", "approved_at", "signature_meaning")
ESIG_ROLES = ("approved_by", "approved_at", "signature_meaning")
# R6-07: values that only name a role or a group ("QA", "Operator", "Lab"). Compared token by token.
ROLE_WORDS = {"qa", "qc", "qp", "operator", "operators", "lab", "labs", "laboratory", "analyst", "analysts",
              "reviewer", "approver", "supervisor", "admin", "administrator", "manager", "technician", "engineer",
              "engineering", "inspector", "production", "manufacturing", "team", "group", "shift", "dept",
              "department", "user", "users", "staff", "shared", "generic", "system", "service", "unknown", "na",
              "none", "nobody", "anonymous", "qauser", "labuser", "operatorgroup"}
SYSTEM_EVIDENCE_KINDS = ("validation_report", "sop")  # R6-08 (a)


# ---- shared helpers (also used by l2_gmp_records) -----------------------------------------------------------

def alcoa_map(schema):
    m = schema.get("lusmid:alcoaMap")
    return m if isinstance(m, dict) else {}


def role_column(schema, role):
    """Column name a role maps to, or None (unmapped or a constant)."""
    v = alcoa_map(schema).get(role)
    return v if isinstance(v, str) and v else None


def role_constant(schema, role):
    """The constant object of a role, or None."""
    v = alcoa_map(schema).get(role)
    return v if isinstance(v, dict) and "constant" in v else None


def table_name(resource):
    return str(resource.get("name") or resource.get("path"))


def field_names(schema):
    return [str(f.get("name")) for f in _fields(schema)]


def field_by_name(schema, name):
    for f in _fields(schema):
        if f.get("name") == name:
            return f
    return None


def excluded_record_ids(pkg):
    """{(table, record_id)} listed in exclusions.csv (any scope). The table column names the resource the record
    belongs to (owner decision 4a, 9 Dec 2026, H3); test a row with is_excluded."""
    rows, _ = level2.exclusions(pkg)
    out = set()
    for r in rows or []:
        rid, tab = str(r.get("record_id", "") or "").strip(), str(r.get("table", "") or "").strip()
        if rid:
            out.add((tab, rid))
    return out


def is_excluded(excluded, resource, rid):
    """Is record `rid` of table `resource` listed in exclusions.csv (by resource name, or path)?"""
    return rid is not None and any((str(resource.get(k)), rid) in excluded for k in ("name", "path"))


def record_ids(pkg, resource, schema):
    """Per-row record ID (the record_id role column), or None per row when it is not a column."""
    t = tables.read(pkg, resource)
    col = role_column(schema, "record_id")
    vals = t.column(col) if col and not t.error else None
    n = 0 if t.error else len(t.rows)
    return [str(v) if v is not None else "" for v in vals] if vals is not None else [None] * n


def pointer_problems(refs_map, ref, kinds, label, rule):
    """Problems (strings) for a pointer reference that must be listed in evidence/refs.json (R5-13) with a kind in
    `kinds` (None = any kind). `ref` is {ref_id, kind?, sha256?} or a bare ref_id string."""
    if isinstance(ref, str):
        ref = {"ref_id": ref}
    if not (isinstance(ref, dict) and isinstance(ref.get("ref_id"), str) and ref["ref_id"].strip()):
        return [f"{label}: no pointer given ({rule})"]
    rid = ref["ref_id"]
    p = refs_map.get(rid)
    if p is None:
        return [f"{label}: pointer {rid!r} is not listed in evidence/refs.json ({rule}, R5-13)"]
    kind = p.get("kind")
    out = []
    if ref.get("kind") and ref.get("kind") != kind:
        out.append(f"{label}: pointer {rid!r} is cited as kind {ref['kind']!r} but listed as {kind!r} ({rule})")
    if kinds and kind not in kinds:
        out.append(f"{label}: pointer {rid!r} is of kind {kind!r}, expected {' or '.join(kinds)} ({rule})")
    return out


def lineage_sources(pkg):
    """{entity (package path or name): [source `used` items of provenance.json that feed it]}, following
    provenance.json from source entities (items with source_system_id) through generated and used entities (by
    entity name or sha256). Provenance does not link a source entity to one output, so every output of an activity
    inherits all its sources (spec_issues_P22 row 7)."""
    prov, _ = level2.provenance(pkg)
    acts = [a for a in (prov.get("activities") or []) if isinstance(a, dict)] if isinstance(prov, dict) else []

    def key(v):  # P50: an entity or sha256 that is not a string (a schema error of provenance.json) links nothing
        return v if isinstance(v, str) else None

    def items(v):
        return v if isinstance(v, list) else []
    srcs, index = [], {}
    feeds = {}
    for _ in range(len(acts) + 1):
        changed = False
        for a in acts:
            m = set()
            for u in items(a.get("used")):
                if not isinstance(u, dict):
                    continue
                if u.get("source_system_id"):
                    if id(u) not in index:
                        index[id(u)] = len(srcs)
                        srcs.append(u)
                    m.add(index[id(u)])
                m |= feeds.get(("e", key(u.get("entity"))), set()) | feeds.get(("h", key(u.get("sha256"))), set())
            if not m:
                continue
            for g in items(a.get("generated")):
                ent = key(g.get("entity") if isinstance(g, dict) else g)
                h = key(g.get("sha256")) if isinstance(g, dict) else None
                for k in (("e", ent), ("h", h)):
                    if k[1] and not m <= feeds.get(k, set()):
                        feeds.setdefault(k, set()).update(m)
                        changed = True
        if not changed:
            break
    return {k[1]: [srcs[i] for i in sorted(v)] for k, v in feeds.items() if k[0] == "e"}


def lineage_methods(pkg):
    """{entity (package path or name): set of source extraction_method values that feed it} (see lineage_sources)."""
    out = {}
    for ent, srcs in lineage_sources(pkg).items():
        m = {str(u["extraction_method"]) for u in srcs if u.get("extraction_method")}
        if m:
            out[ent] = m
    return out


def system_ids(pkg):
    """IDs the package declares as system accounts; the one definition is level2.system_ids (owner decision 5)."""
    return level2.system_ids(pkg)


def role_values(pkg, resource, schema, role, t=None):
    """Per-row values (str, or None when missing) of a role mapped to a column or a constant; None when the role is
    unmapped or the table cannot be read."""
    t = t or tables.read(pkg, resource)
    if t.error:
        return None
    v = alcoa_map(schema).get(role)
    if isinstance(v, dict) and "constant" in v:
        c = v["constant"]
        c = None if c is None or str(c).strip() == "" else str(c)
        return [c] * len(t.rows)
    if not (isinstance(v, str) and v):
        return None
    col = t.column(v)
    if col is None:
        return None
    mv = _missing(schema, v)
    return [None if _is_missing(x, mv) else str(x) for x in col]


def actor_pattern(pkg):
    """(compiled regex or None, problem)."""
    pat = pkg.lusmid.get("actor_id_pattern")
    if not (isinstance(pat, str) and pat):
        return None, "lusmid.actor_id_pattern is missing (R6-07)"
    try:
        return re.compile(pat), ""
    except re.error as e:
        return None, f"lusmid.actor_id_pattern is not a valid regular expression: {e} (R6-07)"


def _missing(schema, name):
    f = field_by_name(schema, name) or {}
    return _missing_values(schema, f)


def _is_true(v):
    return v is True or (isinstance(v, str) and v.strip().lower() == "true")


# ---- P2-ALC-01 ------------------------------------------------------------------------------------------------

@check("P2-ALC-01", "gmp_record: every mandatory ALCOA+ role maps to a column or constant; actor, timestamp and "
       "source roles have no nulls unless the record is excluded (R6-06)", level=2)
def alc_01(pkg, opts):
    c = Capped()
    excluded = None
    for r, s in _gmp_tables(pkg):
        where = str(r.get("path"))
        amap = alcoa_map(s)
        if not amap:
            c.add("E", "table declares no lusmid:alcoaMap (R6-06)", where, "map")
            continue
        names = set(field_names(s))
        for role, v in amap.items():
            if isinstance(v, str):
                if v not in names:
                    c.add("E", f"role {role} maps to column {v!r}, which the table does not have (R6-06)", where, "col")
            elif isinstance(v, dict) and "constant" in v:
                if v["constant"] is None or str(v["constant"]).strip() == "":
                    c.add("E", f"role {role} maps to an empty constant (R6-06)", where, "const")
                elif role == "record_id":
                    c.add("E", "role record_id maps to a constant: every record would carry the same identifier; "
                               "record_id is the unique identifier of the record and must map to a column (R6-06)",
                          where, "rid-const")
            else:
                c.add("E", f"role {role} must map to a column name or {{\"constant\": ...}} (R6-06)", where, "shape")
        need = list(MANDATORY)
        if s.get("lusmid:profileTable") in PROFILE_TABLES:
            need.append("instrument_or_equipment_id")
        for role in need:
            if role not in amap:
                extra = " (profile table: qc-results / batch-process)" if role == "instrument_or_equipment_id" else ""
                c.add("E", f"mandatory role {role} is not mapped{extra} (R6-06)", where, "missing")
        for role, key in TABLE_KEY_ROLES.items():
            if role not in amap and not s.get(key):
                c.add("E", f"mandatory role {role} is neither mapped nor carried by {key} (R6-06, R6-05)", where,
                      "missing")
        if "batch_or_material_id" not in amap:
            bcols = [n for n in field_names(s) if BATCH_COL.search(n)]
            if bcols:
                c.add("E", f"records relate to a batch or material (column {bcols[0]!r}) but batch_or_material_id "
                           f"is not mapped (R6-06)", where, "batch")
        t = tables.read(pkg, r)
        if t.error:
            continue
        ids = record_ids(pkg, r, s)
        for role in NO_NULL:
            col = role_column(s, role)
            vals = t.column(col) if col else None
            if vals is None:
                continue
            mv = _missing(s, col)
            for i, raw in enumerate(vals):
                if not _is_missing(raw, mv):
                    continue
                if excluded is None:
                    excluded = excluded_record_ids(pkg)
                if is_excluded(excluded, r, ids[i]):
                    continue
                rid = f" (record {ids[i]})" if ids[i] else ""
                c.add("E", f"row {row_no(t.kind, i)}{rid}: role {role} ({col}) is empty and the record is not listed "
                           f"in exclusions.csv (R6-06)", f"{where}#{col}", f"null-{role}")
    return c.done()


# ---- P2-ALC-02 ------------------------------------------------------------------------------------------------

def _role_only(val):
    toks = [t for t in re.split(r"[^a-z0-9]+", str(val).lower()) if t and not t.isdigit()]
    return bool(toks) and all(t in ROLE_WORDS for t in toks)


@check("P2-ALC-02", "gmp_record: actor values match actor_id_pattern and identify an individual; actor_role is "
       "separate (R6-07, R13-05)", level=2)
def alc_02(pkg, opts):
    c = Capped()
    rx, err = actor_pattern(pkg)
    if rx is None:
        return [Finding("E", err, "datapackage.json lusmid.actor_id_pattern")]
    refs_map, _ = level2.refs(pkg)
    sys_ids = system_ids(pkg)
    personal = pkg.lusmid.get("personal_data") == "personal"
    if personal and pkg.access != "internal":
        c.add("E", f"personal_data is personal (system-of-record user IDs) but access is {pkg.access!r}: such IDs are "
                   "allowed only in private mode, access internal; pseudonymise before the package leaves the "
                   "regulated user's control (R13-05)", "datapackage.json lusmid.personal_data", "private")
    excluded = None
    composition = None
    for r, s in _gmp_tables(pkg):
        where = str(r.get("path"))
        amap = alcoa_map(s)
        if not amap:
            continue  # P2-ALC-01 reports the missing map
        role_col, role_const = role_column(s, "actor_role"), role_constant(s, "actor_role")
        actor_col = role_column(s, "actor")
        if "actor_role" not in amap:
            c.add("E", "actor_role is not mapped: the actor's role goes in a separate column or constant (R6-07)",
                  where, "role-sep")
        elif actor_col and role_col == actor_col:
            c.add("E", f"actor and actor_role map to the same column {actor_col!r}; the role must be separate (R6-07)",
                  where, "role-sep")
        t = tables.read(pkg, r)
        role_vals = t.column(role_col) if role_col and not t.error else None
        const_roles = {str(role_const["constant"]).strip().lower()} if role_const else set()
        ids = record_ids(pkg, r, s)
        for role in ACTOR_ROLES:
            v = amap.get(role)
            if isinstance(v, dict) and "constant" in v:
                val = str(v["constant"])
                if not rx.fullmatch(val):
                    c.add("E", f"role {role}: constant {val!r} does not match actor_id_pattern (R6-07)", where, "pat")
                if _role_only(val) or val.strip().lower() in const_roles:
                    c.add("E", f"role {role}: constant {val!r} names a role or group, not an individual (R6-07)",
                          where, "role-only")
                if val.strip() in sys_ids and v.get("actor_kind") != "system":
                    c.add("E", f"role {role}: constant {val!r} names a system account the package declares (a "
                               "provenance agent of kind system or a system actor), not an individual; a system "
                               "actor carries actor_kind = system and meets R6-08 (R6-07, R6-08)", where, "sys")
                continue
            if not (isinstance(v, str) and v):
                continue
            f = field_by_name(s, v)
            if f is None or t.error:
                continue
            fw = f"{where}#{v}"
            if personal and not f.get("lusmid:personal"):
                c.add("E", f"actor field {v!r} holds system-of-record user IDs (personal_data personal) and must be "
                           "marked with lusmid:personal (R13-05)", fw, "personal")
            shared = f.get("lusmid:attribution") == "shared_account"
            col = t.column(v) or []
            mv = _missing_values(s, f)
            accepted = False
            if shared:
                accepted = _shared_decision(pkg, opts, refs_map, f, fw, c)
                if any(not _is_missing(raw, mv) for raw in col):
                    if composition is None:
                        _, _, secs, err = cards.read(pkg)
                        composition = "" if err else secs.get("composition", "")
                    if not _discloses_shared(composition, v, table_name(r)):
                        c.add("E", f"field {v!r} holds shared or generic account values (lusmid:attribution), but the "
                                   "card's Composition section does not disclose them (name the shared or generic "
                                   f"account and the field {v!r} or table {table_name(r)!r}) (R6-08)", fw,
                              "shared-card")
            for i, raw in enumerate(col):
                if _is_missing(raw, mv):
                    continue
                val = raw if isinstance(raw, str) else str(raw)
                row = row_no(t.kind, i)
                same_role = role_vals is not None and i < len(role_vals) and role_vals[i] is not None and \
                    str(role_vals[i]).strip().lower() == val.strip().lower()
                role_like = _role_only(val) or same_role or val.strip().lower() in const_roles
                if role_like:
                    # a shared account keeps its source value (no pattern test), but a role alone still fails
                    c.add("E", f"row {row}: actor value {val!r} names a role or group, not an individual (R6-07)",
                          fw, "role-only")
                if shared:
                    if accepted:
                        continue
                    if excluded is None:
                        excluded = excluded_record_ids(pkg)
                    if is_excluded(excluded, r, ids[i]):
                        continue
                    c.add("E", f"row {row}: {val!r} is a shared or generic account (lusmid:attribution), which does "
                               "not identify an individual; list the record in exclusions.csv or cite the QA risk "
                               "decision (lusmid:attributionDecision) (R6-07, R6-08)", fw, "shared")
                    continue
                if not rx.fullmatch(val):
                    c.add("E", f"row {row}: actor value {val!r} does not match actor_id_pattern (R6-07)", fw, "pat")
                if val.strip() in sys_ids:
                    c.add("E", f"row {row}: actor value {val!r} is a system account the package declares (a provenance "
                               "agent of kind system or a system actor), not an individual (R6-07, R6-08)", fw, "sys")
    return c.done()


SHARED_WORDS = re.compile(r"\b(shared|generic)\b[^.\n]{0,60}?\b(accounts?|logins?|user ?ids?)\b", re.I)


def _discloses_shared(text, field, table):
    """R6-08 disclosure (spec_issues_P28_gmp): the Composition section names a shared or generic account and the
    field or the table that holds it."""
    if not text or not SHARED_WORDS.search(text):
        return False
    return bool(re.search(rf"(?<![A-Za-z0-9_]){re.escape(field)}(?![A-Za-z0-9_])", text) or
                re.search(rf"(?<![A-Za-z0-9_]){re.escape(table)}(?![A-Za-z0-9_])", text))


def _shared_decision(pkg, opts, refs_map, f, fw, c):
    """True when the field cites a QA risk decision (lusmid:attributionDecision) that is a listed approval pointer
    and, when a QMS index is given, resolves (R6-08). Problems of a cited decision are reported."""
    ref = f.get("lusmid:attributionDecision")
    if ref is None:
        return False
    probs = pointer_problems(refs_map, ref, ("approval",), "QA risk decision (lusmid:attributionDecision)", "R6-08")
    for p in probs:
        c.add("E", p, fw, "shared-dec")
    if probs:
        return False
    rid = ref if isinstance(ref, str) else ref["ref_id"]
    status, rprobs = level2.resolve_ref_id(pkg, opts, rid, expect_kind="approval", require_active=True)
    if status in ("unresolved", "mismatch"):
        for p in rprobs:
            c.add("E", f"QA risk decision (lusmid:attributionDecision) {rid!r} does not resolve in the QMS index: {p} "
                       "(R6-08, R13-10)", fw, "shared-dec")
        return False
    return True  # resolved, or no QMS index given (format only)


# ---- P2-ALC-03 ------------------------------------------------------------------------------------------------

def _cmp_value(field, raw):
    ok, v, _ = values.parse(field or {"type": "string"}, raw)
    return v if ok else None


@check("P2-ALC-03", "gmp_record: timestamps carry an offset or follow R7-04a; no recorded_at after the package "
       "creation time; declared sequence fields are monotonic (R6-09)", level=2)
def alc_03(pkg, opts):
    c = Capped()
    created = pkg.lusmid.get("created_at")
    created_dt = values._parse_datetime(created) if isinstance(created, str) else None
    for r, s in _gmp_tables(pkg):
        where = str(r.get("path"))
        amap = alcoa_map(s)
        t = tables.read(pkg, r)
        if t.error:
            continue
        local_fields = [f for f in _fields(s) if f.get("lusmid:timezoneAssumed")]
        # R7-04a: the raw source time and its derived RFC 3339 field
        src = role_column(s, "recorded_at_source")
        if src:
            f = field_by_name(s, src)
            if f is not None and not (f.get("lusmid:timezoneAssumed") and f.get("lusmid:origin") == "raw"):
                c.add("E", f"recorded_at_source maps to {src!r}, which is not a raw local-time field with "
                           "lusmid:timezoneAssumed (R7-04a)", where, "r704a")
        for role in TIME_ROLES:
            const = role_constant(s, role)
            if const is not None:  # a constant time stands for every record (spec_issues_P28_gmp)
                raw = const["constant"]
                if not (isinstance(raw, str) and values.DATETIME.match(raw) and values.has_offset(raw)):
                    c.add("E", f"{role} constant {raw!r} is not an RFC 3339 date-time with offset (R6-09, R7-04a)",
                          where, f"offset-{role}")
                    continue
                v = values._parse_datetime(raw)
                if v is None:
                    c.add("E", f"{role} constant {raw!r} is not a valid date-time (R6-09)", where, f"offset-{role}")
                elif role == "recorded_at" and created_dt and v > created_dt:
                    c.add("E", f"recorded_at constant {raw} is later than lusmid.created_at {created} (R6-09)", where,
                          "future")
                continue
            col = role_column(s, role)
            f = field_by_name(s, col) if col else None
            if f is None:
                continue
            fw = f"{where}#{col}"
            if f.get("lusmid:timezoneAssumed"):
                c.add("E", f"{role} maps to the raw local-time field {col!r}; map the derived RFC 3339 field and "
                           "record the raw one as recorded_at_source (R7-04a, R6-09)", fw, "raw-map")
                continue
            if role == "recorded_at" and local_fields and f.get("lusmid:origin") == "derived" and not src:
                c.add("E", f"recorded_at ({col}) is derived from a source local time ({local_fields[0].get('name')!r})"
                           " but recorded_at_source is not mapped (R7-04a)", where, "r704a")
            mv = _missing_values(s, f)
            for i, raw in enumerate(t.column(col) or []):
                if _is_missing(raw, mv):
                    continue
                row = row_no(t.kind, i)
                if isinstance(raw, str):
                    if not (values.DATETIME.match(raw) and values.has_offset(raw)):
                        c.add("E", f"row {row}: {role} {raw!r} is not an RFC 3339 date-time with offset (R6-09, "
                                   "R7-04a)", fw, f"offset-{role}")
                        continue
                    v = values._parse_datetime(raw)
                else:
                    v = raw if hasattr(raw, "tzinfo") and getattr(raw, "tzinfo", None) is not None else None
                    if v is None:
                        c.add("E", f"row {row}: {role} value carries no time zone (R6-09)", fw, f"offset-{role}")
                        continue
                if role == "recorded_at" and created_dt and v and v > created_dt:
                    c.add("E", f"row {row}: recorded_at {raw!s} is later than lusmid.created_at {created} (R6-09)", fw,
                          "future")
        # declared sequence fields (R6-09); rows flagged tz_ambiguous are left out and listed (R7-04a)
        seq = s.get("lusmid:sequenceFields")
        if not isinstance(seq, list) or not seq:
            continue
        amb = t.column("tz_ambiguous")
        skip = {i for i, v in enumerate(amb or []) if _is_true(v)}
        if skip:
            ids = record_ids(pkg, r, s)
            listed = [ids[i] or f"row {row_no(t.kind, i)}" for i in sorted(skip)]
            c.add("A", f"{len(skip)} records flagged tz_ambiguous are left out of the sequence test: "
                       f"{', '.join(listed[:10])}{' ...' if len(listed) > 10 else ''} (R7-04a, R6-09)", where, "amb")
        for name in seq:
            f = field_by_name(s, name)
            col = t.column(name) if f is not None else None
            if col is None:
                c.add("E", f"declared sequence field {name!r} is not a column of the table (R6-09)", where, "seq-col")
                continue
            mv = _missing_values(s, f)
            prev = prev_row = None
            for i, raw in enumerate(col):
                if i in skip or _is_missing(raw, mv):
                    continue
                v = _cmp_value(f, raw)
                if v is None:
                    continue
                try:
                    if prev is not None and v < prev:
                        c.add("E", f"row {row_no(t.kind, i)}: sequence field {name} goes back ({raw!s} after "
                                   f"{prev_row!s}); declared sequence fields are monotonic (R6-09)",
                              f"{where}#{name}", "monotonic")
                except TypeError:
                    continue
                prev, prev_row = v, raw
    return c.done()


# ---- P2-ALC-04 ------------------------------------------------------------------------------------------------

def _codelist(pkg, schema, field):
    """({code: final bool} or None, problem) for the review-status code list of `field` (R6-06a, P16-28)."""
    by_path, by_name = level2.resource_by_path(pkg), level2.resource_by_name(pkg)
    cand = []
    voc = field.get("lusmid:vocabulary")
    if isinstance(voc, str):
        cand.append(by_path.get(voc) or by_name.get(voc))
    for fk in schema.get("foreignKeys") or []:
        if not isinstance(fk, dict):
            continue
        fl = fk.get("fields")
        fl = [fl] if isinstance(fl, str) else fl
        ref = fk.get("reference") if isinstance(fk.get("reference"), dict) else {}
        if fl == [field.get("name")] and ref.get("resource"):
            cand.append(by_name.get(ref["resource"]))
    cand = [x for x in cand if x]
    if not cand:
        return None, (f"cannot tell which review states are final: review_status field {field.get('name')!r} has no "
                      "code list in the package (lusmid:vocabulary path or foreign key) with a 'final' column (R6-06a)")
    res = cand[0]
    t = tables.read(pkg, res)
    if t.error:
        return None, f"review-status code list {res.get('path')} cannot be read: {t.error}"
    codes, final = t.column("code"), t.column("final")
    if codes is None or final is None:
        return None, (f"cannot tell which review states are final: code list {res.get('path')} has no 'code' and "
                      "'final' columns (R6-06a)")
    return {str(k): _is_true(v) for k, v in zip(codes, final) if k is not None}, ""


def _codelist_for_constant(pkg, const):
    """Code list for a review_status constant (spec_issues_P28_gmp): the constant's own lusmid:vocabulary (path or
    resource name), else the code list of a review_status column of another GMP table, else a code-list resource
    named review_status."""
    by_path, by_name = level2.resource_by_path(pkg), level2.resource_by_name(pkg)
    voc = const.get("lusmid:vocabulary")
    if isinstance(voc, str) and (by_path.get(voc) or by_name.get(voc)):
        return _codelist(pkg, {}, {"name": "review_status", "lusmid:vocabulary": voc})
    for _, s in _gmp_tables(pkg):
        col = role_column(s, "review_status")
        f = field_by_name(s, col) if col else None
        if f is not None:
            final, _ = _codelist(pkg, s, f)
            if final is not None:
                return final, ""
    res = by_name.get("review_status")
    if res and res.get("path"):
        return _codelist(pkg, {}, {"name": "review_status", "lusmid:vocabulary": res["path"]})
    return None, ("cannot tell whether the review_status constant is final: no review-status code list with a "
                  "'final' column in the package (constant lusmid:vocabulary, another table's review_status code "
                  "list, or a code list named review_status) (R6-06a)")


def _review_cols(s):
    return [n for n in field_names(s) if n in REVIEW_ROLES or n in ("approval_status", "review_state")]


def _has_workflow(s):
    """P2-ALC-04 row: a review workflow exists when a review role is mapped, lusmid:reviewState is declared, or a
    column is named after a review role."""
    return any(k in alcoa_map(s) for k in REVIEW_ROLES) or "lusmid:reviewState" in s or bool(_review_cols(s))


def _alc04_applies(pkg):
    """CC-34 (R4-09, R4-09a): the subject of P2-ALC-04 is a review workflow in some gmp_record table."""
    if any(_has_workflow(s) for _, s in _gmp_tables(pkg)):
        return True, ""
    return False, ("no table has a review workflow (no review role mapped, no lusmid:reviewState, no column named "
                   "after a review role) (R6-06a)")


@check("P2-ALC-04", "gmp_record: review roles are mapped where the source has a review workflow; tables with "
       "non-final records declare lusmid:reviewState = includes_not_final (R6-06a)", level=2, applies=_alc04_applies)
def alc_04(pkg, opts):
    c = Capped()
    for r, s in _gmp_tables(pkg):
        where = str(r.get("path"))
        amap = alcoa_map(s)
        review_cols = _review_cols(s)
        if not _has_workflow(s):
            continue
        if "review_status" not in amap:
            c.add("E", "the source has a review workflow but the review_status role is not mapped (R6-06a)", where,
                  "status")
        mapped_cols = {v for v in amap.values() if isinstance(v, str)}
        for n in review_cols:
            if n in REVIEW_ROLES and n not in amap and n not in mapped_cols:
                c.add("E", f"column {n!r} holds a review role but is not mapped to it (R6-06a)", where, "unmapped")
        if any(k in amap for k in ESIG_ROLES):
            gone = [k for k in ESIG_ROLES if k not in amap]
            if gone:
                c.add("E", f"e-signature roles incomplete: {', '.join(gone)} not mapped (approved_by, approved_at and "
                           "signature_meaning together, R6-06a)", where, "esig")
        t = tables.read(pkg, r)
        if t.error:
            continue
        # R6-06 table: reviewed_by is a second person, never the actor of the same record
        actors = role_values(pkg, r, s, "actor", t)
        reviewers = role_values(pkg, r, s, "reviewed_by", t)
        if actors is not None and reviewers is not None:
            ids = record_ids(pkg, r, s)
            for i, (a, rv) in enumerate(zip(actors, reviewers)):
                if a is not None and rv is not None and a.strip() and a.strip() == rv.strip():
                    rid = f" (record {ids[i]})" if i < len(ids) and ids[i] else ""
                    c.add("E", f"row {row_no(t.kind, i)}{rid}: reviewed_by {rv!r} is the actor of the record; the "
                               "review is by a second person (R6-06, R6-06a)", where, "self-review")
        const = role_constant(s, "review_status")
        if const is not None:
            final, problem = _codelist_for_constant(pkg, const)
            if final is None:
                c.add("E", problem, where, "codelist")
                continue
            val = str(const["constant"])
            not_final = [] if final.get(val, False) else [(row_no(t.kind, i), val) for i in range(len(t.rows))]
            col = None
        else:
            col = role_column(s, "review_status")
            f = field_by_name(s, col) if col else None
            if f is None:
                continue
            final, problem = _codelist(pkg, s, f)
            if final is None:
                c.add("E", problem, f"{where}#{col}", "codelist")
                continue
            mv = _missing_values(s, f)
            not_final = []
            for i, raw in enumerate(t.column(col) or []):
                val = None if _is_missing(raw, mv) else str(raw)
                if val is None or not final.get(val, False):
                    not_final.append((row_no(t.kind, i), val))
        state = s.get("lusmid:reviewState")
        if not_final and state != "includes_not_final":
            row, val = not_final[0]
            shown = "empty" if val is None else repr(val)
            c.add("E", f"{len(not_final)} records have a review status that is not final (first: row {row}, {shown}); "
                       f"the table declares lusmid:reviewState {state!r}, not 'includes_not_final' (R6-06a)",
                  where, "state")
    return c.done()


# ---- P2-ALC-05 ------------------------------------------------------------------------------------------------

def _alc05_applies(pkg):
    """CC-34 (R4-09, R4-09a): the subject of P2-ALC-05 is a system actor: an ALCOA+ constant with actor_kind =
    system, or (as the check treats them as system actors) a constant or an actor-role column that names a system
    account the package declares."""
    sys_ids = system_ids(pkg)
    for r, s in _gmp_tables(pkg):
        for role, v in alcoa_map(s).items():
            if isinstance(v, dict) and "constant" in v and (
                    v.get("actor_kind") == "system"
                    or (role in ACTOR_ROLES and str(v.get("constant") or "").strip() in sys_ids)):
                return True, ""
        if sys_ids:
            t = None
            for role in ACTOR_ROLES:
                col = alcoa_map(s).get(role)
                if isinstance(col, str) and col:
                    t = t or tables.read(pkg, r)
                    vals = role_values(pkg, r, s, role, t) or []
                    if any(x is not None and x.strip() in sys_ids for x in vals):
                        return True, ""
    return False, "no ALCOA+ role uses actor_kind = system or names a declared system account (R6-08)"


@check("P2-ALC-05", "gmp_record: actor_kind = system only with a validation_report or sop pointer and in a table "
       "with no manual-entry indicator (R6-08)", level=2, applies=_alc05_applies)
def alc_05(pkg, opts):
    out = []
    refs_map, _ = level2.refs(pkg)
    sys_ids = system_ids(pkg)
    for r, s in _gmp_tables(pkg):
        where = str(r.get("path"))
        amap = alcoa_map(s)
        # actor-role columns whose values name a declared system account (treated as system actors, R6-08)
        t = None
        for role in ACTOR_ROLES:
            col = amap.get(role)
            if not (isinstance(col, str) and col and sys_ids):
                continue
            t = t or tables.read(pkg, r)
            vals = role_values(pkg, r, s, role, t) or []
            hits = sorted({x.strip() for x in vals if x is not None and x.strip() in sys_ids})
            if not hits:
                continue
            n = sum(1 for x in vals if x is not None and x.strip() in sys_ids)
            out.append(Finding("E", f"role {role} ({col}): {n} record(s) name the system account(s) "
                                    f"{', '.join(map(repr, hits))} declared by the package; a system actor is allowed "
                                    "only as a package-level constant with actor_kind = system and a validation_report "
                                    "or sop pointer (R6-08)", f"{where}#{col}"))
            if s.get("lusmid:manualEntry") is True:
                out.append(Finding("E", f"role {role} ({col}) names system account(s) {', '.join(map(repr, hits))} in "
                                        "a table with a manual-entry indicator (lusmid:manualEntry = true) (R6-08)",
                                   f"{where}#{col}"))
        for role, v in amap.items():
            if not (isinstance(v, dict) and "constant" in v):
                continue
            declared = v.get("actor_kind") == "system"
            named = role in ACTOR_ROLES and str(v.get("constant") or "").strip() in sys_ids
            if not (declared or named):
                continue
            if not declared:
                out.append(Finding("E", f"role {role}: constant {v.get('constant')!r} names a system account the "
                                        "package declares (a provenance agent of kind system) but has no actor_kind = "
                                        "system; it is treated as a system actor and must meet R6-08 (R6-08)", where))
            for p in pointer_problems(refs_map, v.get("evidence"), SYSTEM_EVIDENCE_KINDS,
                                      f"system actor ({role}) evidence", "R6-08"):
                out.append(Finding("E", p + "; it must show the field is populated automatically with no human "
                                            "entry or edit path", where))
            if s.get("lusmid:manualEntry") is True:
                out.append(Finding("E", f"role {role} uses actor_kind = system, but the table has a manual-entry "
                                        "indicator (lusmid:manualEntry = true) (R6-08)", where))
            shared = [str(f.get("name")) for f in _fields(s) if f.get("lusmid:attribution") == "shared_account"]
            if shared:
                out.append(Finding("E", f"role {role} uses actor_kind = system, but field {shared[0]!r} holds shared "
                                        "or generic account values; records created by people under shared accounts "
                                        "must not be mapped to a system actor (R6-08)", where))
    return out


# ---- P2-MAN-01 ------------------------------------------------------------------------------------------------

def _manual_tables(pkg):
    feeds = lineage_methods(pkg)
    return [(r, s) for r, s in _gmp_tables(pkg) if "manual_transcription" in feeds.get(str(r.get("path")), set())]


def _man_applies(pkg):
    if _manual_tables(pkg):
        return True, ""
    return False, "no table is fed by a source with extraction_method manual_transcription (provenance.json)"


@check("P2-MAN-01", "gmp_record: manual transcription feeding a critical field has a second-person verification "
       "pointer", level=2, applies=_man_applies)
def man_01(pkg, opts):
    out = []
    refs_map, _ = level2.refs(pkg)
    for r, s in _manual_tables(pkg):
        where = str(r.get("path"))
        table_ptr = s.get("lusmid:verificationRecord")
        for f in _fields(s):
            if f.get("lusmid:criticality") != "critical":
                continue
            ptr = f.get("lusmid:verificationRecord") or table_ptr
            fw = f"{where}#{f.get('name')}"
            if not ptr:
                out.append(Finding("W", f"critical field {f.get('name')!r} is fed by manual transcription and no "
                                        "second-person verification pointer (lusmid:verificationRecord) is present "
                                        "(P2-MAN-01, R6-05b)", fw))
                continue
            for p in pointer_problems(refs_map, ptr, ("verification_record",), "second-person verification",
                                      "P2-MAN-01"):
                out.append(Finding("W", p, fw))
    return out
