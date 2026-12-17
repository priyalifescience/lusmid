"""Level 2 checks P1-PRV-01, P1-LIN-01, P1-LIN-02, P1-XFR-01, P1-EXC-01 (spec 4.5; clause 9). Owner: P17.

Decisions where the spec is silent: build/spec_issues_P16.md (P16-8 to P16-15) and build/spec_issues_P17.md.
In short:
- "Every resource" = resources with lusmid:role data, codelist or fileset-index (P16-8).
- `generated` items are a path string or {entity, sha256, row_count}; a bare string naming a package path takes
  the descriptor hash, a bare string naming an intermediate entity has no hash (fails R9-03).
- A `used` item is a source (source_system_id), an internal input (sha256, must equal an output of an activity
  that ended no later than this one started) or a pointer-backed input (a *_ref key, e.g. identity_map_ref).
- "used sources with system IDs" (P1-PRV-01) is checked along the lineage: the activities that lead to each
  resource must reach at least one source entity with source_system_id.
- A derived field's activity must lie on the lineage of the resource that holds the field.
"""
import csv
import decimal
import hashlib
import re

from .. import level2, tables
from ..registry import Finding, check

PROV = level2.PROVENANCE
EXCL = level2.EXCLUSIONS
PROV_ROLES = ("data", "codelist", "fileset-index")  # P16-8
ID_ROLES = ("data", "fileset-index")
SHA_HEX = re.compile(r"[0-9a-f]{64}")  # used with fullmatch
SCOPES = ("package", "split", "analysis")
CODE_REF_KINDS = {"change_control", "validation_report"}
URI = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")


# ---- shared helpers ---------------------------------------------------------------------------------------

def _activities(prov):
    acts = prov.get("activities") if isinstance(prov, dict) else None
    return [a for a in acts if isinstance(a, dict)] if isinstance(acts, list) else []


def _list(x):
    return [i for i in x if isinstance(i, dict) or isinstance(i, str)] if isinstance(x, list) else []


def _gen(item):
    """(entity, sha256 or None) of a generated item."""
    if isinstance(item, str):
        return item, None
    if isinstance(item, dict):
        e = item.get("entity")
        s = item.get("sha256")
        return (e if isinstance(e, str) else None), (s.lower() if isinstance(s, str) else None)
    return None, None


def _time(s):
    """Aware datetime of an RFC 3339 date-time with offset; None when absent, malformed or not a real calendar
    date and time (level2.parse_datetime; the reader reports the bad value as a schema problem, P28F-6)."""
    return level2.parse_datetime(s)


def _aid(a, i):
    return str(a.get("id") or f"activities[{i}]")


def _pointer_backed(u):
    return any(k.endswith("_ref") and isinstance(v, str) and v for k, v in u.items())


def _resource_paths(pkg, roles=PROV_ROLES):
    return {str(r.get("path")): r for r in pkg.resources if r.get("lusmid:role") in roles and r.get("path")}


def _outputs(pkg, acts):
    """[(activity index, entity, sha256 or None)] of every generated item. A bare string naming a package
    resource takes the descriptor hash (P17 decision)."""
    by_path = level2.resource_by_path(pkg)
    out = []
    for i, a in enumerate(acts):
        for g in _list(a.get("generated")):
            e, s = _gen(g)
            if e is None:
                continue
            if s is None and e in by_path:
                s = level2.declared_sha256(by_path[e]) or level2.file_sha256(pkg, e)
            out.append((i, e, s))
    return out


def _earlier(acts, producer, consumer):
    """True when activity `producer` ended no later than `consumer` started (list order if a time is missing)."""
    if producer == consumer:
        return False
    end, start = _time(acts[producer].get("ended_at")), _time(acts[consumer].get("started_at"))
    if end is not None and start is not None:
        return end <= start
    return producer < consumer


def _producers(acts, outputs, consumer, used):
    """Indexes of the activities whose outputs the `used` item of activity `consumer` refers to."""
    sha = used.get("sha256").lower() if isinstance(used.get("sha256"), str) else None
    ent = used.get("entity")
    if sha:
        return [i for i, _e, s in outputs if s == sha and i != consumer]
    return [i for i, e, _s in outputs if e == ent and i != consumer]


def _lineage(acts, outputs, entity):
    """Indexes of every activity on the lineage of `entity` (its generators and, recursively, theirs)."""
    todo = [i for i, e, _s in outputs if e == entity]
    seen = set()
    while todo:
        i = todo.pop()
        if i in seen:
            continue
        seen.add(i)
        for u in _list(acts[i].get("used")):
            if isinstance(u, dict) and not u.get("source_system_id"):
                todo.extend(_producers(acts, outputs, i, u))
    return seen


def _refs(pkg):
    refs, _ = level2.refs(pkg)
    return refs


def _read_prov(pkg, rule):
    """(provenance dict or None, findings for a missing or unreadable file)."""
    prov, problems = level2.provenance(pkg)
    if prov is None:
        return None, [Finding("E", f"{problems[0] if problems else PROV + ' cannot be read'} ({rule})", PROV)]
    if not isinstance(prov, dict):
        return None, [Finding("E", f"{PROV} is not a JSON object ({rule})", PROV)]
    return prov, []


# ---- P1-PRV-01 ------------------------------------------------------------------------------------------

@check("P1-PRV-01", "provenance.json validates; every resource has a generating activity with times, agents and "
                    "sources with system IDs (R9-01)", level=2)
def prv_01(pkg, opts):
    prov, out = _read_prov(pkg, "R9-01")
    if prov is None:
        return out
    _, problems = level2.provenance(pkg)
    out += [Finding("E", f"{p} (R9-01)", PROV) for p in problems]
    acts = _activities(prov)
    if not acts:
        return out
    seen = {}
    for i, a in enumerate(acts):
        aid = _aid(a, i)
        if a.get("id") in seen:
            out.append(Finding("E", f"activity id {aid!r} is used more than once (R9-01)", f"{PROV}#{aid}"))
        seen[a.get("id")] = i
        s, e = _time(a.get("started_at")), _time(a.get("ended_at"))
        for k, t in (("started_at", s), ("ended_at", e)):
            if t is None and a.get(k) is not None:  # an absent time is a schema error, reported above
                out.append(Finding("E", f"activity {aid!r}: {k} {a.get(k)!r} is not a valid RFC 3339 date-time with "
                                        f"offset (real calendar date and time) (R9-01)", f"{PROV}#{aid}"))
        if s is not None and e is not None and e < s:
            out.append(Finding("E", f"activity {aid!r} ends ({a.get('ended_at')}) before it starts "
                                    f"({a.get('started_at')}) (R9-01)", f"{PROV}#{aid}"))
    outputs = _outputs(pkg, acts)
    generated = {e for _i, e, _s in outputs}
    for path in sorted(_resource_paths(pkg)):
        if path not in generated:
            out.append(Finding("E", f"resource {path} has no generating activity in {PROV} (R9-01)", path))
            continue
        lin = _lineage(acts, outputs, path)
        if not any(isinstance(u, dict) and u.get("source_system_id")
                   for i in lin for u in _list(acts[i].get("used"))):
            out.append(Finding("E", f"the activities that generated {path} reach no source entity with a "
                                    f"source_system_id (R9-01)", path))
    refs = _refs(pkg)
    gmp = pkg.record_class == "gmp_record"
    for i, a in enumerate(acts):
        aid = _aid(a, i)
        for u in _list(a.get("used")):
            if not isinstance(u, dict) or not u.get("source_system_id"):
                continue
            ent = u.get("entity") or "?"
            vs = u.get("validated_state_ref")
            if not vs:
                if gmp:
                    out.append(Finding("E", f"activity {aid!r}: source entity {ent!r} has no validated_state_ref "
                                            f"(a QMS pointer to the source system's validated state) (R9-01)",
                                       f"{PROV}#{aid}"))
            elif vs not in refs:
                out.append(Finding("E", f"activity {aid!r}: source entity {ent!r} validated_state_ref {vs!r} is not "
                                        f"listed in {level2.REFS} (R9-01, R5-13)", f"{PROV}#{aid}"))
    return out


# ---- P1-LIN-01 ------------------------------------------------------------------------------------------

def _code_ok(code):
    if not isinstance(code, dict):
        return False
    if isinstance(code.get("repo_commit"), str) and code["repo_commit"].strip():
        return True
    return all(isinstance(code.get(k), str) and code[k].strip() for k in ("script_id", "script_version"))


@check("P1-LIN-01", "Every derived field is traced to an activity with code, parameters and run time; input and "
                    "output hashes chain back to the descriptor (R9-02, R9-03)", level=2)
def lin_01(pkg, opts):
    prov, out = _read_prov(pkg, "R9-02, R9-03")
    acts = _activities(prov) if prov is not None else []
    by_id = {}
    for i, a in enumerate(acts):
        by_id.setdefault(a.get("id"), i)
    outputs = _outputs(pkg, acts)

    # R9-02: every field carries lusmid:origin; a derived field is traced to its activity
    for r, sch in tables.table_resources(pkg):
        if r.get("lusmid:role") not in PROV_ROLES or not isinstance(sch, dict):
            continue
        path = str(r.get("path"))
        lin = None
        for f in sch.get("fields") or []:
            if not isinstance(f, dict):
                continue
            fw = f"{path}#{f.get('name')}"
            origin = f.get("lusmid:origin")
            if origin not in ("raw", "derived"):
                got = "no lusmid:origin" if origin is None else f"lusmid:origin {origin!r}"
                out.append(Finding("E", f"field {f.get('name')!r} has {got}; 'raw' or 'derived' is required (R9-02)",
                                   fw))
                continue
            if origin != "derived":
                continue
            act = f.get("lusmid:derivedBy")
            if not act:
                out.append(Finding("E", f"untraced derived field {f.get('name')!r}: no lusmid:derivedBy (R9-02)", fw))
                continue
            if prov is None:
                continue
            if act not in by_id:
                out.append(Finding("E", f"untraced derived field {f.get('name')!r}: activity {act!r} is not in "
                                        f"{PROV} (R9-02)", fw))
                continue
            a = acts[by_id[act]]
            miss = []
            if not _code_ok(a.get("code")):
                miss.append("a code reference (repo_commit, or script_id and script_version)")
            if not isinstance(a.get("parameters"), dict):
                miss.append("parameters")
            if not (a.get("run_id") and _time(a.get("started_at")) and _time(a.get("ended_at"))):
                miss.append("a run time (run_id, started_at, ended_at)")
            if miss:
                out.append(Finding("E", f"derived field {f.get('name')!r}: activity {act!r} lacks "
                                        f"{', '.join(miss)} (R9-02)", fw))
            if lin is None:
                lin = _lineage(acts, outputs, path)
            if by_id[act] not in lin:
                out.append(Finding("E", f"untraced derived field {f.get('name')!r}: activity {act!r} is not on the "
                                        f"lineage of {path} in {PROV} (R9-02)", fw))
    if prov is None:
        return out

    # R9-03: hashes chain back to the descriptor
    by_path = level2.resource_by_path(pkg)
    for i, a in enumerate(acts):
        aid = _aid(a, i)
        where = f"{PROV}#{aid}"
        for g in _list(a.get("generated")):
            e, s = _gen(g)
            if e is None:
                continue
            if e in by_path:
                want = level2.declared_sha256(by_path[e]) or level2.file_sha256(pkg, e)
                if s is not None and want is not None and s != want:
                    out.append(Finding("E", f"activity {aid!r} output {e} has sha256 {s[:12]}..., the descriptor "
                                            f"has {want[:12]}...: the chain does not reach the descriptor (R9-03)",
                                       where))
            elif s is None:
                out.append(Finding("E", f"activity {aid!r} output {e!r} carries no sha256, so its hash cannot chain "
                                        f"(R9-03)", where))
        for u in _list(a.get("used")):
            if not isinstance(u, dict):
                continue
            ent = u.get("entity") or "?"
            if isinstance(u.get("sha256"), str):
                prods = _producers(acts, outputs, i, u)
                if not prods:
                    out.append(Finding("E", f"activity {aid!r} input {ent!r}: its sha256 matches no output of any "
                                            f"activity in {PROV} (R9-03)", where))
                elif not any(_earlier(acts, p, i) for p in prods):
                    out.append(Finding("E", f"activity {aid!r} input {ent!r} is the output of an activity that ends "
                                            f"after this one starts (R9-03)", where))
            elif u.get("source_system_id") or _pointer_backed(u):
                continue
            else:
                out.append(Finding("E", f"activity {aid!r} input {ent!r} has neither a sha256 (internal input) nor a "
                                        f"source_system_id (source entity), so it cannot chain (R9-03)", where))
    return out


# ---- P1-LIN-02 ------------------------------------------------------------------------------------------

@check("P1-LIN-02", "Each activity's code reference carries a change_control or validation_report pointer (R9-01)",
       level=2)
def lin_02(pkg, opts):
    prov, out = _read_prov(pkg, "R9-01")
    if prov is None:
        return out
    refs = _refs(pkg)
    for i, a in enumerate(_activities(prov)):
        aid = _aid(a, i)
        where = f"{PROV}#{aid}.code"
        code = a.get("code") if isinstance(a.get("code"), dict) else {}
        names = [k for k in ("change_control_ref", "validation_report_ref") if code.get(k)]
        if not names:
            bare = "a bare commit hash" if code.get("repo_commit") else "a code reference"
            out.append(Finding("E", f"activity {aid!r}: {bare} without a change_control or validation_report "
                                    f"pointer for that code version (R9-01)", where))
            continue
        for k in names:
            rid = code[k]
            p = refs.get(rid)
            if p is None:
                out.append(Finding("E", f"activity {aid!r}: {k} {rid!r} is not listed in {level2.REFS} "
                                        f"(R9-01, R5-13)", where))
            elif p.get("kind") not in CODE_REF_KINDS:
                out.append(Finding("E", f"activity {aid!r}: {k} {rid!r} is a pointer of kind {p.get('kind')!r}; "
                                        f"change_control or validation_report is required (R9-01)", where))
            else:
                msg = _code_version_mismatch(code, p)
                if msg:
                    out.append(Finding("E", f"activity {aid!r}: {k} {rid!r} {msg}, so it is not the pointer for "
                                            f"that code version (R9-01)", where))
    return out


def _code_versions(code):
    """[('script', version), ('commit', hash)] named by an activity's code reference (either may be absent)."""
    out = []
    sv = code.get("script_version")
    if isinstance(sv, str) and sv.strip():
        out.append(("script version", sv.strip()))
    rc = code.get("repo_commit")
    if isinstance(rc, str) and rc.strip():
        out.append(("commit", rc.strip().lower()))
    return out


def _same_version(kind, pv, v):
    if kind == "commit":
        a = pv.lower()
        return len(a) >= 7 and len(v) >= 7 and (a.startswith(v) or v.startswith(a))
    return pv == v


def _code_version_mismatch(code, pointer):
    """P28F-9: a pointer that names the code version it covers (`code_version`, a build key on the pointer, since the
    pointer's own `version` is the QMS document version, 5.7) must name the activity's code version: the same
    script version, or the same commit (one hash may be an abbreviation of the other, at least 7 characters).
    Empty string when they agree or either side names no code version."""
    pv = pointer.get("code_version")
    cvs = _code_versions(code)
    if not (isinstance(pv, str) and pv.strip()) or not cvs:
        return ""
    pv = pv.strip()
    if any(_same_version(k, pv, v) for k, v in cvs):
        return ""
    ran = " / ".join(f"{k} {v!r}" for k, v in cvs)
    return f"names code version {pv!r}, but the activity ran {ran}"


# ---- P1-XFR-01 ------------------------------------------------------------------------------------------

def _package_scope_rows(pkg):
    """(number of exclusions.csv rows with scope package, finding or None)."""
    rows, problems = level2.exclusions(pkg)
    if rows is None:
        if problems and problems[0].endswith("not found"):
            return 0, None
        return None, Finding("E", f"{problems[0]}; the transfer cannot be reconciled (R9-04)", EXCL)
    return sum(1 for r in rows if str(r.get("exclusion_scope", "")).strip() == "package"), None


def _num(x):
    if isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        return decimal.Decimal(str(x))
    if isinstance(x, str):
        try:
            return decimal.Decimal(x.strip())
        except decimal.InvalidOperation:
            return None
    return None


def _count(t, key, W, out):
    """A transfer count as int, or None. Counts are JSON integers (P28F-3): 999.0 fails (the value is still used,
    as 999, for the reconciliation so that every mismatch is reported); a fraction, a string or a negative number
    fails and is not used."""
    x = t.get(key)
    if x is None:
        return None  # reported as missing above
    if isinstance(x, int) and not isinstance(x, bool):
        if x < 0:
            out.append(Finding("E", f"transfer {key} {x} is negative (R9-04)", f"{W}.{key}"))
            return None
        return x
    if isinstance(x, float) and x.is_integer() and x >= 0:
        out.append(Finding("E", f"transfer {key} is {x!r}, a number with a fraction part; counts are JSON integers "
                                f"(R9-04)", f"{W}.{key}"))
        return int(x)
    out.append(Finding("E", f"transfer {key} {x!r} is not a whole count (R9-04)", f"{W}.{key}"))
    return None


def _close(a, b):
    return abs(a - b) <= decimal.Decimal("1e-9") * max(decimal.Decimal(1), abs(a), abs(b))


@check("P1-XFR-01", "Transfer reconciles: source count = package count + package-scope exclusions; control totals "
                    "match (R9-04)", level=2)
def xfr_01(pkg, opts):
    prov, out = _read_prov(pkg, "R9-04")
    if prov is None:
        return out
    t = prov.get("transfer")
    W = f"{PROV}#transfer"
    if not isinstance(t, dict):
        return [Finding("E", f"{PROV} has no transfer record (method, counts, control totals, audit-trail pointer) "
                             f"(R9-04)", W)]
    for k in ("method", "source_count", "package_count", "excluded_count", "control_totals", "audit_trail_ref"):
        if t.get(k) in (None, ""):
            out.append(Finding("E", f"transfer has no {k} (R9-04)", f"{W}.{k}"))
    by_path = level2.resource_by_path(pkg)
    data_paths = [str(r.get("path")) for r in pkg.resources if r.get("lusmid:role") == "data"]
    if isinstance(t.get("resources"), list):
        paths = [str(p) for p in t["resources"]]
        # P28F-4: package_count is the package's count (R9-04), so the verification covers every data table
        for p in sorted({p for p in paths if paths.count(p) > 1}):
            out.append(Finding("E", f"transfer.resources lists {p} more than once, so its rows would be counted twice "
                                    f"(R9-04)", f"{W}.resources"))
        for p in data_paths:
            if p not in paths:
                out.append(Finding("E", f"transfer.resources leaves out the data table {p}: the transfer verification "
                                        f"must cover every data table of the package, since package_count is the "
                                        f"package's count (R9-04)", f"{W}.resources"))
        paths = list(dict.fromkeys(paths))
    else:
        paths = data_paths
    actual, hashes = 0, []
    for p in paths:
        r = by_path.get(p)
        if r is None or not tables.is_table(r):
            out.append(Finding("E", f"transfer.resources names {p}, which is not a table resource of the package "
                                    f"(R9-04)", f"{W}.resources"))
            actual = None
            continue
        n = level2.row_count(pkg, r)
        if n is None:
            out.append(Finding("E", f"{p} cannot be read: {level2.rows(pkg, r).error}; package count unknown (R9-04)",
                               p))
            actual = None
        elif actual is not None:
            actual += n
        hashes.append((p, level2.file_sha256(pkg, p)))
    pc, sc, ec = (_count(t, k, W, out) for k in ("package_count", "source_count", "excluded_count"))
    ints = all(x is not None for x in (pc, sc, ec))
    if pc is not None and actual is not None and pc != actual:
        out.append(Finding("E", f"package_count {pc} differs from the {actual} data rows in the package (R9-04)",
                           f"{W}.package_count"))
    n_pkg, f = _package_scope_rows(pkg)
    if f is not None:
        out.append(f)
    elif ints:
        if sc != pc + n_pkg:
            out.append(Finding("E", f"source_count {sc} != package_count {pc} + {n_pkg} exclusions.csv rows with "
                                    f"exclusion_scope package (R9-04, R9-05)", f"{W}.source_count"))
        if ec != n_pkg:
            out.append(Finding("E", f"excluded_count {ec} differs from the {n_pkg} exclusions.csv rows with "
                                    f"exclusion_scope package (R9-04, R9-05)", f"{W}.excluded_count"))
    ct = t.get("control_totals")
    if isinstance(ct, dict):
        out += _control_totals(pkg, ct, paths, hashes, actual, sc, W)
    atr = t.get("audit_trail_ref")
    refs = _refs(pkg)
    if atr and atr not in refs:
        out.append(Finding("E", f"transfer audit_trail_ref {atr!r} is not listed in {level2.REFS} (R9-04, R5-13)",
                           f"{W}.audit_trail_ref"))
    elif atr and refs[atr].get("kind") not in _transfer_kinds(pkg):
        # CC-08 (owner decision P56 5): a public_reference collector run may point to its hash-bound run log
        # (kind run_record); audit_trail_export stays the kind for system audit trails (5.7, R9-04)
        allowed = ("audit_trail_export, or run_record for a public_reference collector run"
                   if pkg.record_class != "public_reference" else "audit_trail_export or run_record")
        out.append(Finding("E", f"transfer audit_trail_ref {atr!r} is a pointer of kind {refs[atr].get('kind')!r}; "
                                f"the transfer audit-trail pointer must be of kind {allowed} (R9-04, R15-10a)",
                           f"{W}.audit_trail_ref"))
    return out


def _transfer_kinds(pkg):
    """Pointer kinds the transfer audit_trail_ref may have (R9-04, 5.7): run_record only for public_reference."""
    return ("audit_trail_export", "run_record") if pkg.record_class == "public_reference" else ("audit_trail_export",)


def _control_totals(pkg, ct, paths, hashes, actual, source_count, W):
    out = []
    kind = ct.get("kind", "sha256")
    before, after = ct.get("before"), ct.get("after")
    w = f"{W}.control_totals"
    if kind == "sha256":
        if not (isinstance(before, str) and SHA_HEX.fullmatch(before.lower())):
            out.append(Finding("E", "control_totals.before is not a sha256 (64 hex characters) (R9-04)", w))
        if any(h is None for _p, h in hashes):
            return out  # unreadable file already reported
        text = "".join(sorted(f"{h}  {p}\n" for p, h in hashes))
        want = _sha_text(text)
        if not (isinstance(after, str) and after.lower() == want):
            out.append(Finding("E", f"control_totals.after does not match the sha256 of the package files "
                                    f"(sorted '<sha256>  <path>' lines over {len(paths)} resources) (R9-04)", w))
    elif kind == "row_count":
        if actual is not None and _num(after) != actual:
            out.append(Finding("E", f"control_totals.after {after!r} differs from the {actual} rows in the package "
                                    f"(R9-04)", w))
        if isinstance(source_count, int) and _num(before) != source_count:
            out.append(Finding("E", f"control_totals.before {before!r} differs from source_count {source_count} "
                                    f"(R9-04)", w))
    elif kind == "sum":
        out += _control_sum(pkg, ct, after, w)
    return out


def _sha_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _control_sum(pkg, ct, after, w):
    fld = ct.get("field")
    if not isinstance(fld, str) or "." not in fld:
        return [Finding("E", "control_totals kind 'sum' needs field '<table>.<field>' (R9-04)", w)]
    tname, fname = fld.split(".", 1)
    r = level2.resource_by_name(pkg).get(tname)
    if r is None:
        return [Finding("E", f"control_totals.field names table {tname!r}, which is not a resource (R9-04)", w)]
    tb = level2.rows(pkg, r)
    col = tb.column(fname) if not tb.error else None
    if col is None:
        return [Finding("E", f"control_totals.field {fld!r} cannot be read from the package (R9-04)", w)]
    total = decimal.Decimal(0)
    for v in col:
        if v is None or v == "":
            continue
        n = _num(v)
        if n is None:
            return [Finding("E", f"control_totals.field {fld!r} holds the non-numeric value {v!r} (R9-04)", w)]
        total += n
    a = _num(after)
    if a is None or not _close(a, total):
        return [Finding("E", f"control_totals.after {after!r} differs from the sum {total} of {fld} in the package "
                             f"(R9-04)", w)]
    return []


# ---- P1-EXC-01 ------------------------------------------------------------------------------------------

def _transfer_excluded(pkg):
    prov, _ = level2.provenance(pkg)
    t = prov.get("transfer") if isinstance(prov, dict) else None
    if not isinstance(t, dict):
        return 0
    ec, sc, pc = (_whole(t.get(k)) for k in ("excluded_count", "source_count", "package_count"))
    n = ec if ec is not None else 0
    if sc is not None and pc is not None:
        n = max(n, sc - pc)
    return n


def _whole(x):
    """int for an int or an integral float (999.0; XFR-01 reports the float), else None."""
    if isinstance(x, bool):
        return None
    if isinstance(x, int):
        return x
    if isinstance(x, float) and x.is_integer():
        return int(x)
    return None


def _exc_applies(pkg):
    if pkg.exists(EXCL) or _transfer_excluded(pkg) > 0:
        return True, ""
    return False, "no exclusions.csv and the transfer record shows no excluded records (R9-05)"


def _record_ids(pkg):
    """Record IDs present in the package: single-field primary keys, lusmid_record_id and the alcoaMap record_id
    column of every data and file-set-index table (record_ids are unique across the package, P16-15)."""
    ids = set()
    for r, sch in tables.table_resources(pkg):
        if r.get("lusmid:role") not in ID_ROLES or not isinstance(sch, dict):
            continue
        cols = set()
        pk = sch.get("primaryKey")
        if isinstance(pk, str):
            cols.add(pk)
        elif isinstance(pk, list) and len(pk) == 1:
            cols.add(str(pk[0]))
        cols.add("lusmid_record_id")
        am = sch.get("lusmid:alcoaMap")
        if isinstance(am, dict) and isinstance(am.get("record_id"), str):
            cols.add(am["record_id"])
        t = level2.rows(pkg, r)
        if t.error:
            continue
        for c in cols:
            for v in t.column(c) or []:
                if v is not None and str(v).strip():
                    ids.add(str(v).strip())
    return ids


def _record_ids_by_table(pkg):
    """{resource name: record IDs present in that table} for every data and file-set-index table (the same ID
    columns as _record_ids). Owner decision 4a (9 Dec 2026, H3): exclusions.csv names the table of each record and
    "present in the package" is checked within that table."""
    out = {}
    for r, sch in tables.table_resources(pkg):
        if r.get("lusmid:role") not in ID_ROLES or not isinstance(sch, dict):
            continue
        cols = set()
        pk = sch.get("primaryKey")
        if isinstance(pk, str):
            cols.add(pk)
        elif isinstance(pk, list) and len(pk) == 1:
            cols.add(str(pk[0]))
        cols.add("lusmid_record_id")
        am = sch.get("lusmid:alcoaMap")
        if isinstance(am, dict) and isinstance(am.get("record_id"), str):
            cols.add(am["record_id"])
        ids = out.setdefault(str(r.get("name")), set())
        t = level2.rows(pkg, r)
        if t.error:
            continue
        for c in cols:
            for v in t.column(c) or []:
                if v is not None and str(v).strip():
                    ids.add(str(v).strip())
    return out


@check("P1-EXC-01", "Every exclusion row is complete; package-scope rows resolve in the retained raw set; split and "
                    "analysis rows refer to records in the package (R9-05)", level=2, applies=_exc_applies)
def exc_01(pkg, opts):
    rows, problems = level2.exclusions(pkg)
    if rows is None:
        n = _transfer_excluded(pkg)
        why = problems[0] if problems else f"{EXCL} cannot be read"
        return [Finding("E", f"{why}; the transfer record shows {n} excluded records (R9-05)", EXCL)]
    out = [Finding("E", f"{p}", EXCL) for p in problems]
    if problems:
        return out
    cols = ("record_id", "exclusion_scope", "reason_code", "justification", "decided_by", "decided_at",
            "retained_in", "table")
    prov, _ = level2.provenance(pkg)
    acts = _activities(prov)
    outputs = _outputs(pkg, acts)
    out_by_sha = {}
    for _i, e, s in outputs:
        if s:
            out_by_sha.setdefault(s, e)
    resources = set(level2.resource_by_path(pkg))
    systems = {str(ag.get("id")) for a in acts for ag in (a.get("agents") or [])
               if isinstance(ag, dict) and ag.get("kind") == "system"}
    refs = _refs(pkg)
    by_table = _record_ids_by_table(pkg)
    hash_list, hl_findings = _hash_list(pkg)
    out += hl_findings
    seen_pkg = set()
    for n, r in enumerate(rows, start=2):
        w = EXCL  # every message starts "row {n}" (P53-A6: the where no longer repeats it)
        v = {c: str(r.get(c, "") or "").strip() for c in cols}
        empty = [c for c in cols if not v[c]]
        if empty:
            out.append(Finding("E", f"row {n} is incomplete: {', '.join(empty)} empty (R9-05)", w))
        rid, scope, tab = v["record_id"], v["exclusion_scope"], v["table"]
        if tab and tab not in by_table:
            out.append(Finding("E", f"row {n}: table {tab!r} is not the name of a data or file-set-index table of the "
                                    f"package (R9-05, owner decision 4a)", w))
        ids = by_table.get(tab, set())
        if scope and scope not in SCOPES:
            out.append(Finding("E", f"row {n}: exclusion_scope {scope!r} is not package, split or analysis (R9-05)", w))
        if v["decided_at"] and level2.parse_datetime(v["decided_at"]) is None:
            out.append(Finding("E", f"row {n}: decided_at {v['decided_at']!r} is not a valid RFC 3339 date-time with "
                                    f"offset (real calendar date and time) (R9-05)", w))
        dby = v["decided_by"]
        why = level2.individual_id(pkg, dby) if dby else None  # owner decision 5 (L2)
        if why == "pattern":
            out.append(Finding("E", f"row {n}: decided_by {dby!r} does not match lusmid.actor_id_pattern; an "
                                    f"individual ID is required (R9-05)", w))
        elif why == "system":
            where_sys = f"a system agent in {PROV}" if dby in systems else "a system actor the package declares"
            out.append(Finding("E", f"row {n}: decided_by {dby!r} is {where_sys}; an individual ID is "
                                    f"required (R9-05)", w))
        ret = v["retained_in"]
        target = None
        if ret:
            if ret.lower().startswith("sha256:"):
                hx = ret[7:].lower()
                if not SHA_HEX.fullmatch(hx):
                    out.append(Finding("E", f"row {n}: retained_in {ret!r} is not 'sha256:' + 64 hex characters "
                                            f"(R9-05)", w))
                else:
                    target = ("sha", hx)
            elif ret in refs:
                target = ("ref", ret)
            else:
                out.append(Finding("E", f"row {n}: retained_in {ret!r} is neither a ref_id in {level2.REFS} nor "
                                        f"'sha256:<hex>' of the retained raw set (R9-05)", w))
        if not rid or not tab or tab not in by_table:
            continue
        if scope == "package":
            if (tab, rid) in seen_pkg:
                out.append(Finding("E", f"row {n}: record {rid!r} of table {tab!r} is excluded from the package more "
                                        f"than once (R9-05)", w))
            seen_pkg.add((tab, rid))
            if rid in ids:
                out.append(Finding("E", f"row {n}: record {rid!r} has scope package but is still in the package "
                                        f"(table {tab!r}) (R9-05)", w))
            if target:
                out += _resolve_raw(pkg, n, rid, target, ret, out_by_sha, resources, hash_list, w)
        elif scope in ("split", "analysis") and rid not in ids:
            out.append(Finding("E", f"row {n}: record {rid!r} has scope {scope} but is not a record in the package "
                                    f"(table {tab!r}) (R9-05)", w))
    return out


HASH_LIST = "evidence/retained_records.csv"
HASH_LIST_COLUMNS = ("retained_in", "record_id", "record_sha256")


def _hash_list(pkg):
    """({retained_in (lower-cased for sha256:): {record_id}}, findings) from the hash list of the retained raw sets
    (P28F-7): evidence/retained_records.csv with columns retained_in, record_id, record_sha256 (sha256 of the
    record as retained). None when the package has no hash list."""
    if not pkg.exists(HASH_LIST):
        return None, []
    rows, header, problems = level2.read_csv(pkg, HASH_LIST)
    if rows is None:
        return {}, [Finding("E", f"{problems[0]} (R9-05)", HASH_LIST)]
    missing = [c for c in HASH_LIST_COLUMNS if c not in header]
    if missing:
        return {}, [Finding("E", f"{HASH_LIST} lacks the columns {missing}; a hash list of a retained raw set has "
                                 f"{', '.join(HASH_LIST_COLUMNS)} (R9-05)", HASH_LIST)]
    out, found = {}, []
    for n, r in enumerate(rows, start=2):
        ret, rid, h = (str(r.get(c, "") or "").strip() for c in HASH_LIST_COLUMNS)
        w = HASH_LIST  # every message names "row {n}" (P53-A6)
        if not (ret and rid):
            found.append(Finding("E", f"row {n} of the hash list has an empty retained_in or record_id (R9-05)", w))
            continue
        if not SHA_HEX.fullmatch(h.lower()):
            found.append(Finding("E", f"row {n} of the hash list: record_sha256 {h!r} is not 64 hex characters "
                                      f"(R9-05)", w))
        key = ret.lower() if ret.lower().startswith("sha256:") else ret
        ids = out.setdefault(key, set())
        if rid in ids:
            found.append(Finding("E", f"row {n} of the hash list: record {rid!r} is listed twice for {ret} (R9-05)", w))
        ids.add(rid)
    return out, found + _hash_list_counts(pkg, out)


def _hash_list_counts(pkg, hl):
    """A hash list for a raw set generated in provenance.json with a row_count must list that many records."""
    prov, _ = level2.provenance(pkg)
    out = []
    for a in _activities(prov):
        for g in _list(a.get("generated")):
            if not isinstance(g, dict):
                continue
            e, sh = _gen(g)
            rc = g.get("row_count")
            key = f"sha256:{sh}" if sh else None
            if key in hl and isinstance(rc, int) and not isinstance(rc, bool) and len(hl[key]) != rc:
                out.append(Finding("E", f"the hash list lists {len(hl[key])} records for the retained raw set {e} "
                                        f"(sha256:{sh[:12]}...), but provenance.json gives it {rc} rows (R9-05)",
                                   HASH_LIST))
    return out


def _resolve_raw(pkg, n, rid, target, ret, out_by_sha, resources, hash_list, w):
    """P28F-7: a package-scope row must resolve in the retained raw set.
    - retained_in sha256:<hex>: the hash must be an entity generated in provenance.json and not a package resource
      other than one with lusmid:role evidence (P53-A6). By ID: when that entity is a file in the folder with that
      hash (listed as an evidence resource, as R5-05 requires), record_id must be a cell of it. By hash list:
      otherwise evidence/retained_records.csv must list (retained_in, record_id).
    - retained_in ref_id (a QMS or archive pointer): the raw set is outside the package, so only the hash list can
      resolve the record.
    When neither the raw set nor a hash list entry can be checked, the row fails with the reason."""
    kind, val = target
    if kind == "sha":
        ent = out_by_sha.get(val)
        if ent is None:
            return [Finding("E", f"row {n}: retained_in sha256:{val[:12]}... is not the hash of any entity in {PROV}; "
                                 f"record {rid!r} does not resolve in a retained raw set (R9-05)", w)]
        # P53-A6: a retained raw set kept in the package folder must be listed (R5-05, P1-HASH-01), so it is a
        # resource; it is accepted as the retained raw set when listed with lusmid:role evidence. A data, code-list,
        # view or other resource is the package's own content, not the retained raw set.
        role = (level2.resource_by_path(pkg).get(ent) or {}).get("lusmid:role") if ent in resources else None
        if ent in resources and role != "evidence":
            return [Finding("E", f"row {n}: retained_in names {ent}, a resource of the package with lusmid:role "
                                 f"{role!r}, not the retained raw set; list a retained raw set kept in the package "
                                 f"with lusmid:role evidence (R9-05, R5-05)", w)]
        if pkg.exists(ent) and level2.file_sha256(pkg, ent) == val:
            try:
                with open(pkg.path(ent), encoding="utf-8-sig", newline="") as f:
                    cells = {c.strip() for row in csv.reader(f) for c in row}
            except (OSError, UnicodeDecodeError, csv.Error) as e:
                return [Finding("E", f"row {n}: the retained raw set {ent} cannot be read to resolve record {rid!r} by "
                                     f"ID: {e} (R9-05)", w)]
            if rid not in cells:
                return [Finding("E", f"row {n}: record {rid!r} is not in the retained raw set {ent} (R9-05)", w)]
            return []
        key, where = f"sha256:{val}", f"the retained raw set {ent}"
    else:
        key, where = val, f"the retained raw set behind pointer {val!r}"
    if hash_list is None:
        return [Finding("E", f"row {n}: record {rid!r} cannot be resolved: {where} is not in the package and there is "
                             f"no hash list ({HASH_LIST}) to resolve it by (R9-05)", w)]
    if rid not in hash_list.get(key, set()):
        return [Finding("E", f"row {n}: record {rid!r} is not in the hash list {HASH_LIST} of {where} (retained_in "
                             f"{ret}) (R9-05)", w)]
    return []
