"""Level 2 checks P1-QUA-01, P1-QUA-02 (spec 4.5; clause 10, R10-01, R10-02, R8-02). Owner: P18.

Decisions where the spec is silent: build/spec_issues_P16.md (P16-16) and build/spec_issues_P18.md. In short:
- Every claim of completeness, uniqueness, type conformance or code validity is recomputed, whatever its method_ref
  (R10-02 is not opt-in; spec_issues_P28_frame.md P28F-5). The measure is read from method_ref
  'lusmid-validate:<measure>', else from the claim's `measure` text (it contains completeness, uniqueness,
  type_conformance or code_validity, spaces and hyphens read as '_'), else from sub_dimension completeness or
  uniqueness. Its result is a number 0..1 compared with the recomputed value within `tolerance`. Claims of other
  measures are only validated (P1-QUA-01). A quality.json with no claims fails P1-QUA-01 (L2-4).
- Scope: table + field = per field; table only = over the whole table (completeness and type conformance over all
  cells, code validity over the cells of fields with a code list, uniqueness over the primaryKey); field only = the
  one table holding that field. A claim limited to a subgroup or split cannot be recomputed and fails.
- missing = a value in the field's (or the table's) missingValues; completeness = non-missing / rows;
  uniqueness = distinct non-missing / non-missing; type_conformance = non-missing values that parse as the field
  type / non-missing; code_validity = non-missing values in the code list / non-missing; 1.0 when the
  denominator is 0.
- Code list of a field: its `categories`, its `constraints.enum`, the `code` column of its lusmid:vocabulary
  table, or the field a single-field foreign key points to (in that order).
- No overall score is computed; targets are not judged (quality is evidenced, not scored, 10.1).
"""
import re

from .. import level2, tables, values
from ..package import is_validator_output
from ..registry import Finding, check
from .p1_tables import _BAD, _categories, _enum, _is_missing, _logical, _missing_values, hk

Q = level2.QUALITY
PREFIX = "lusmid-validate:"
MEASURES = ("completeness", "uniqueness", "type_conformance", "code_validity")
URI = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:\S+$")
# EMA DQF placement of the sub-dimensions (10.2): uniqueness and conformance under coherence, traceability under
# reliability; the others as the DQF groups them.
SUBDIM_OF = {"accuracy": "reliability", "precision": "reliability", "plausibility": "reliability",
             "traceability": "reliability", "completeness": "extensiveness", "coverage": "extensiveness",
             "conformance": "coherence", "uniqueness": "coherence", "currency": "timeliness"}
EPS = 1e-9


def _claims(data):
    c = data.get("claims") if isinstance(data, dict) else None
    return [x for x in c if isinstance(x, dict)] if isinstance(c, list) else []


def _cid(c, i):
    return str(c.get("id") or f"claims[{i}]")


def _table(pkg, name):
    """(resource, schema) for a claim's scope.table: a resource name, or a path."""
    if not isinstance(name, str) or not name:
        return None, None
    for r, s in tables.table_resources(pkg):
        if r.get("name") == name or r.get("path") == name:
            return r, s
    return None, None


def _field(schema, name):
    for f in (schema or {}).get("fields") or []:
        if isinstance(f, dict) and f.get("name") == name:
            return f
    return None


def _evidence_ok(pkg, ev, refs):
    """R10-01: 'path or pointer to the evidence': a package file, a validator output (conformance_report.json,
    optionally '#<check>'), a ref_id in evidence/refs.json, or a URI."""
    if not isinstance(ev, str) or not ev.strip() or any(ch.isspace() for ch in ev.strip()):
        return False
    ev = ev.strip()
    path = ev.split("#", 1)[0]
    if path and (pkg.exists(path) or is_validator_output(path)):
        return True
    if ev in refs:
        return True
    return bool(URI.match(ev)) and "://" in ev or ev.lower().startswith(("doi:", "urn:"))


# ---- P1-QUA-01 ------------------------------------------------------------------------------------------

@check("P1-QUA-01", "Every quality claim validates and has a dimension, method, target, result, evidence, date and "
                    "checker (R10-01)", level=2)
def qua_01(pkg, opts):
    data, problems = level2.quality(pkg)
    if data is None:
        return [Finding("E", f"{problems[0] if problems else Q + ' cannot be read'} (R10-01)", Q)]
    out = [Finding("E", f"{p} (R10-01)", Q) for p in problems]
    if not _claims(data):  # P28F-5: L2-4 is a quality report of claims; an empty list evidences nothing
        out.append(Finding("E", f"{Q} holds no quality claims; a Level 2 package states its claims, each with a "
                                f"dimension, method, target, result and evidence (L2-4, R10-01)", f"{Q}#claims"))
    refs, _ = level2.refs(pkg)
    seen = set()
    for i, c in enumerate(_claims(data)):
        cid = _cid(c, i)
        w = f"{Q}#{cid}"
        if c.get("id") in seen:
            out.append(Finding("E", f"claim id {cid!r} is not unique within the file (R10-01)", w))
        seen.add(c.get("id"))
        for k in ("result", "target"):
            if k in c and (c[k] is None or (isinstance(c[k], str) and not c[k].strip())):
                out.append(Finding("E", f"claim {cid!r}: {k} is empty (R10-01)", w))
        dim, sub = c.get("dimension"), c.get("sub_dimension")
        if sub in SUBDIM_OF and dim in set(SUBDIM_OF.values()) | {"relevance"} and SUBDIM_OF[sub] != dim:
            out.append(Finding("E", f"claim {cid!r}: sub_dimension {sub!r} belongs to dimension {SUBDIM_OF[sub]!r} in "
                                    f"the EMA DQF, not {dim!r} (R10-01)", w))
        sc = c.get("scope") if isinstance(c.get("scope"), dict) else {}
        tname, fname = sc.get("table"), sc.get("field")
        if tname is not None:
            r, s = _table(pkg, tname)
            if r is None:
                out.append(Finding("E", f"claim {cid!r}: scope.table {tname!r} is not a table of the package (R10-01)",
                                   w))
            elif fname is not None and _field(s, fname) is None:
                out.append(Finding("E", f"claim {cid!r}: scope.field {fname!r} is not a field of table {tname!r} "
                                        f"(R10-01)", w))
        elif fname is not None and not any(_field(s, fname) for _r, s in tables.table_resources(pkg)):
            out.append(Finding("E", f"claim {cid!r}: scope.field {fname!r} is not a field of any table (R10-01)", w))
        if "evidence" in c and isinstance(c.get("evidence"), str) and c["evidence"].strip() \
                and not _evidence_ok(pkg, c["evidence"], refs):
            out.append(Finding("E", f"claim {cid!r}: evidence {c['evidence']!r} is not a path or pointer (a package "
                                    f"file, conformance_report.json#<check>, a ref_id in {level2.REFS}, or a URI) "
                                    f"(R10-01)", w))
    return out


# ---- P1-QUA-02 ------------------------------------------------------------------------------------------

def _norm(x):
    return re.sub(r"[\s\-]+", "_", str(x or "").strip().lower())


def measure_of(c):
    """The recomputable measure a claim states (P28F-5), whatever its method_ref: 'lusmid-validate:<m>' (may name an
    unknown measure, which fails), else a MEASURES name inside the claim's `measure` text, else sub_dimension
    completeness or uniqueness. None for claims of other measures."""
    m = c.get("method_ref")
    if isinstance(m, str) and m.startswith(PREFIX):
        return m[len(PREFIX):]
    name = _norm(c.get("measure"))
    for k in MEASURES:
        if k in name:
            return k
    sub = _norm(c.get("sub_dimension"))
    return sub if sub in ("completeness", "uniqueness") else None


def _recomputable(c):
    return measure_of(c) is not None


def _qua02_applies(pkg):
    data, _ = level2.quality(pkg)
    if data is None or any(_recomputable(c) for c in _claims(data)):
        return True, ""
    return False, (f"{Q} has no claims of completeness, uniqueness, type conformance or code validity to "
                   f"recompute (R10-02)")


def _code_list(pkg, schema, f):
    """Set of allowed logical values for a field, or None when no code list can be found."""
    cats = _categories(f)
    if cats is not None:
        return cats
    cons = f.get("constraints")
    en = _enum(f, cons)
    if en is not None:
        return en
    voc = f.get("lusmid:vocabulary") or f.get("x_vocabulary")
    if isinstance(voc, str) and voc:
        r, _s = _table(pkg, voc)
        if r is not None:
            t = level2.rows(pkg, r)
            col = t.column("code") if not t.error else None
            if col is not None:
                return {_logical(f, x) for x in col if x is not None}
    for fk in (schema or {}).get("foreignKeys") or []:
        if not isinstance(fk, dict):
            continue
        flds = fk.get("fields")
        flds = [flds] if isinstance(flds, str) else flds
        ref = fk.get("reference") if isinstance(fk.get("reference"), dict) else {}
        rf = ref.get("fields")
        rf = [rf] if isinstance(rf, str) else rf
        if flds == [f.get("name")] and isinstance(rf, list) and len(rf) == 1:
            r, _s = _table(pkg, ref.get("resource"))
            if r is not None:
                t = level2.rows(pkg, r)
                col = t.column(rf[0]) if not t.error else None
                if col is not None:
                    return {_logical(f, x) for x in col if x is not None}
    return None


def _counts(pkg, schema, f, table, measure):
    """(numerator, denominator, problem) of a measure over one field (definitions in the module docstring)."""
    col = table.column(f.get("name"))
    if col is None:
        return None, None, f"column {f.get('name')!r} is not in the file"
    mv = _missing_values(schema, f)
    present = [v for v in col if not _is_missing(v, mv)]
    if measure == "completeness":
        return len(present), len(col), ""
    if measure == "uniqueness":
        keys = set()
        for v in present:
            ok, pv, _ = values.parse(f, v)
            keys.add(hk(pv) if ok else ("__raw__", str(v)))
        return len(keys), len(present), ""
    if measure == "type_conformance":
        return sum(1 for v in present if values.parse(f, v)[0]), len(present), ""
    if measure == "code_validity":
        allowed = _code_list(pkg, schema, f)
        if allowed is None:
            return None, None, "the field has no code list (categories, enum, lusmid:vocabulary table or foreign key)"
        return sum(1 for v in present if (lv := _logical(f, v)) is not _BAD and lv in allowed), len(present), ""
    return None, None, f"unknown measure {measure!r}"


def _ratio(num, den):
    return num / den if den else 1.0


def recompute(pkg, schema, f, table, measure):
    """(value 0..1 or None, problem) of a measure over one field. 1.0 when the denominator is 0."""
    num, den, why = _counts(pkg, schema, f, table, measure)
    return (None, why) if num is None else (_ratio(num, den), "")


def recompute_table(pkg, schema, table, measure):
    """(value 0..1 or None, problem) of a measure over a whole table (P28F-5): completeness and type conformance
    over all cells of all fields, code validity over the cells of the fields that have a code list, uniqueness over
    the primaryKey (distinct complete key tuples / rows whose key fields are all present)."""
    fields = [f for f in (schema or {}).get("fields") or [] if isinstance(f, dict)]
    if measure == "uniqueness":
        pk = (schema or {}).get("primaryKey")
        pk = [pk] if isinstance(pk, str) else pk
        if not (isinstance(pk, list) and pk):
            return None, "the table has no primaryKey; name the key field in scope.field"
        byname = {f.get("name"): f for f in fields}
        cols = []
        for k in pk:
            col = table.column(k)
            if col is None or k not in byname:
                return None, f"key field {k!r} is not in the file"
            cols.append((byname[k], col, _missing_values(schema, byname[k])))
        keys, complete = set(), 0
        for i in range(len(table.rows)):
            cells = [(f, col[i], mv) for f, col, mv in cols]
            if any(_is_missing(v, mv) for _f, v, mv in cells):
                continue
            complete += 1
            tup = []
            for f, v, _mv in cells:
                ok, pv, _ = values.parse(f, v)
                tup.append(hk(pv) if ok else ("__raw__", str(v)))
            keys.add(tuple(tup))
        return _ratio(len(keys), complete), ""
    num = den = 0
    used = 0
    for f in fields:
        if measure == "code_validity" and _code_list(pkg, schema, f) is None:
            continue
        n, d, why = _counts(pkg, schema, f, table, measure)
        if n is None:
            return None, why
        num, den, used = num + n, den + d, used + 1
    if measure == "code_validity" and not used:
        return None, "no field of the table has a code list"
    return _ratio(num, den), ""


def _target(pkg, sc):
    """(resource, schema, field or None, problem) of a claim's scope for recomputation."""
    if not isinstance(sc, dict):
        return None, None, None, "the claim has no scope"
    part = [k for k in ("subgroup", "split") if sc.get(k) not in (None, "")]
    if part:
        return None, None, None, (f"the scope is limited to a {part[0]} ({sc[part[0]]!r}), which the validator "
                                  f"cannot select rows for; state the claim per table or field")
    tname, fname = sc.get("table"), sc.get("field")
    if tname is None and fname is None:
        return None, None, None, "scope must name a table or a field of the package"
    if tname is None:
        hits = [(r, s) for r, s in tables.table_resources(pkg) if _field(s, fname) is not None]
        if len(hits) != 1:
            return None, None, None, (f"scope.field {fname!r} is in {len(hits)} tables; scope must name the table")
        r, s = hits[0]
        return r, s, _field(s, fname), ""
    r, s = _table(pkg, tname)
    if r is None:
        return None, None, None, f"scope.table {tname!r} is not a table of the package"
    if fname is None:
        return r, s, None, ""
    f = _field(s, fname)
    if f is None:
        return None, None, None, f"scope.field {fname!r} is not a field of table {tname!r}"
    return r, s, f, ""


@check("P1-QUA-02", "Recomputed completeness, uniqueness, type conformance and code validity match the declared "
                    "claims within tolerance (R10-02)", level=2, applies=_qua02_applies)
def qua_02(pkg, opts):
    data, problems = level2.quality(pkg)
    if data is None:
        return [Finding("E", f"{problems[0] if problems else Q + ' cannot be read'} (R10-02)", Q)]
    out = []
    for i, c in enumerate(_claims(data)):
        measure = measure_of(c)
        if measure is None:
            continue
        cid = _cid(c, i)
        w = f"{Q}#{cid}"
        if measure not in MEASURES:
            out.append(Finding("E", f"claim {cid!r}: method_ref {c['method_ref']!r} names no recomputable measure "
                                    f"({', '.join(MEASURES)}) (R10-02)", w))
            continue
        sc = c.get("scope")
        r, s, f, why = _target(pkg, sc)
        if r is None:
            out.append(Finding("E", f"claim {cid!r}: cannot recompute {measure}: {why} (R10-02)", w))
            continue
        t = level2.rows(pkg, r)
        if t.error:
            out.append(Finding("E", f"claim {cid!r}: cannot recompute {measure}: {t.error} (R10-02)", w))
            continue
        got, why = recompute(pkg, s, f, t, measure) if f is not None else recompute_table(pkg, s, t, measure)
        if got is None:
            out.append(Finding("E", f"claim {cid!r}: cannot recompute {measure}: {why} (R10-02)", w))
            continue
        res, tol = c.get("result"), c.get("tolerance")
        if isinstance(res, bool) or not isinstance(res, (int, float)):
            out.append(Finding("E", f"claim {cid!r}: result {res!r} is not a number to compare with the recomputed "
                                    f"{measure} {got:.4f} (R10-02)", w))
            continue
        if isinstance(tol, bool) or not isinstance(tol, (int, float)) or tol < 0:
            out.append(Finding("E", f"claim {cid!r}: no valid tolerance for the recomputed {measure} (R10-01 requires "
                                    f"a tolerance where a result is recomputed) (R10-02)", w))
            continue
        where = f"{r.get('name')}.{f.get('name')}" if f is not None else f"table {r.get('name')}"
        if abs(res - got) > tol + EPS:
            out.append(Finding("E", f"claim {cid!r}: declared {measure} {res} of {where} differs from the recomputed "
                                    f"{got:.4f} by more than the tolerance {tol} (R10-02)", w))
    return out
