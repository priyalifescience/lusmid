"""Level 1 table checks: P1-DP-02, P1-DP-03, P1-UNIT-01, P1-TIME-01, P1-CODE-01 (spec 4.4, Clause 7)."""
import functools
import json
import os
import re

from .. import rules, tables, ucum, values
from ..registry import Finding, check

MAX_PER_RULE = 5  # findings listed per field and rule; the rest are counted


class Capped:
    """Collects findings, listing at most MAX_PER_RULE per (where, rule) and counting the rest."""

    def __init__(self):
        self.out, self.counts = [], {}

    def add(self, sev, msg, where, rule):
        k = (where, rule)
        self.counts[k] = self.counts.get(k, 0) + 1
        if self.counts[k] <= MAX_PER_RULE:
            self.out.append(Finding(sev, msg, where))

    def done(self):
        for (where, rule), n in sorted(self.counts.items()):
            if n > MAX_PER_RULE:
                sev = next(f.severity for f in self.out if f.where == where)
                self.out.append(Finding(sev, f"{n - MAX_PER_RULE} more '{rule}' findings not listed", where))
        return self.out


def mv_strings(mv):
    """Table Schema v2 missingValues: a list of strings or of {value, label} objects."""
    if not isinstance(mv, list):
        return [""]
    return [str(x.get("value", "")) if isinstance(x, dict) else str(x) for x in mv]


def _missing_values(schema, field):
    return mv_strings(field.get("missingValues", schema.get("missingValues", [""])))


def row_no(kind, i):
    """1-based row number as a user sees it: CSV counts the header line; Parquet and JSON count data rows."""
    return i + 2 if kind == "csv" else i + 1


def hk(x):
    """Hashable key for a parsed value (lists and objects from JSON or Parquet are not hashable)."""
    try:
        hash(x)
        return x
    except TypeError:
        return ("__json__", json.dumps(x, sort_keys=True, default=str))


def _is_missing(raw, mv):
    return raw is None or (isinstance(raw, str) and raw in mv)


def _fields(schema):
    f = schema.get("fields") if isinstance(schema, dict) else None
    return [x for x in f if isinstance(x, dict)] if isinstance(f, list) else []


def _key_list(k):
    return [k] if isinstance(k, str) else (list(k) if isinstance(k, list) else [])


def _rname(name):
    """A resource name as a lookup key. A name that is not a string fails P1-DP-01 (schema); it is keyed by its JSON
    text so the table checks still run and a foreign key never resolves to it (P50)."""
    return name if isinstance(name, str) else "\0" + json.dumps(name, sort_keys=True, default=str)


def _has_tables(pkg):
    return (True, "") if tables.table_resources(pkg) else (False, "the package has no table resources")


# ---- P1-DP-02: values meet the declared Table Schema v2 rules ---------------------------------

ARROW_OK = {
    "string": ("string", "large_string", "dictionary<values=string"),
    "integer": ("int", "uint"),
    "number": ("int", "uint", "float", "double", "halffloat", "decimal"),
    "boolean": ("bool",),
    "date": ("date32", "date64"),
    "datetime": ("timestamp",),
    "time": ("time32", "time64"),
    "year": ("int", "uint"),
}


@check("P1-DP-02", "Table values meet their Table Schema v2 rules (types, constraints, keys)", applies=_has_tables)
def dp_02(pkg, opts):
    c = Capped()
    parsed_cols = {}  # (resource name, field) -> list of parsed values (None = missing)
    kinds = {}  # resource name -> table kind, for row numbers
    fk_cols = _fk_columns(pkg)
    for r, schema in tables.table_resources(pkg):
        where = str(r.get("path", r.get("name", "")))
        if schema is None:
            c.add("E", "Table Schema missing or unreadable", where, "schema")
            continue
        if "primaryKey" not in schema:
            c.add("E", "table declares no primaryKey (R5-07)", where, "R5-07")
        if "missingValues" not in schema:
            c.add("E", "table declares no missingValues (R5-07)", where, "R5-07")
        t = tables.read(pkg, r)
        if t.error:
            c.add("E", t.error, where, "read")
            continue
        if isinstance(r.get("name"), str):  # P50: a non-string name (P1-DP-01 fails) crashed the dict key
            kinds[r["name"]] = t.kind
        fields = _fields(schema)
        names = [f.get("name") for f in fields]
        for k in _key_list(schema.get("primaryKey")):
            if k not in names:
                c.add("E", f"primaryKey names {k!r}, which is not a field of this schema", where, "pk-field")
        for fk in schema.get("foreignKeys") or []:
            for k in _key_list(fk.get("fields")) if isinstance(fk, dict) else []:
                if k not in names:
                    c.add("E", f"foreignKey names {k!r}, which is not a field of this schema", where, "fk-field")
        _check_header(c, where, t.header, names, schema.get("fieldsMatch", "exact"), t.kind)
        mine = []  # parsed columns of this table
        if t.kind == "csv":
            for i, row in enumerate(t.rows):
                if len(row) != len(t.header):
                    c.add("E", f"row {i + 2} has {len(row)} cells, the header has {len(t.header)} (RFC 4180; "
                               "quote values that contain the delimiter)", where, "row-width")
        for f in fields:
            name = f.get("name")
            col = t.column(name)
            fw = f"{where}#{name}"
            if col is None:
                continue
            for k in ("decimalChar", "groupChar"):
                if k in f and not (k == "decimalChar" and f[k] == "."):
                    c.add("E", f"{k} {f[k]!r} not allowed: decimals use '.' and no grouping (R7-05)", fw, k)
            if f.get("bareNumber") is False:
                c.add("E", "bareNumber false not allowed: no symbols in numeric cells (R7-05)", fw, "bareNumber")
            if t.kind == "parquet":
                at = t.arrow_types.get(name, "")
                ok = ARROW_OK.get(f.get("type"))
                if ok and not at.startswith(ok):
                    c.add("E", f"Parquet column type {at} does not match field type {f.get('type')}", fw, "arrow")
            mv = _missing_values(schema, f)
            cons = f.get("constraints") if isinstance(f.get("constraints"), dict) else {}
            cats = _categories(f)
            enum = _enum(f, cons)
            parsed = []
            for i, raw in enumerate(col):
                row = row_no(t.kind, i)
                if _is_missing(raw, mv):
                    parsed.append(None)
                    if cons.get("required"):
                        c.add("E", f"row {row}: required value is missing", fw, "required")
                    continue
                ok, v, msg = values.parse(f, raw)
                if not ok:
                    parsed.append(None)
                    c.add("E", f"row {row}: {raw!r} {msg}", fw, "type")
                    continue
                parsed.append(v)
                _constraints(c, fw, row, raw, v, cons, f)
                if enum is not None and hk(v) not in enum:
                    c.add("E", f"row {row}: {raw!r} is not in enum", fw, "enum")
                if cats is not None and hk(v) not in cats:
                    c.add("E", f"row {row}: {raw!r} is not one of the declared categories", fw, "categories")
            if cons.get("unique"):
                _unique(c, fw, [(p,) for p in parsed], "unique", t.kind)
            parsed_cols[(_rname(r.get("name")), name)] = parsed
            mine.append((_rname(r.get("name")), name))
        pk = _key_list(schema.get("primaryKey"))
        if pk and all((_rname(r.get("name")), k) in parsed_cols for k in pk):
            keys = list(zip(*[parsed_cols[(_rname(r.get("name")), k)] for k in pk]))
            for i, kv in enumerate(keys):
                if any(x is None for x in kv):
                    c.add("E", f"row {row_no(t.kind, i)}: primary key {pk} has a missing value",
                          where, "pk-null")
            _unique(c, where, keys, f"primary key {pk}", t.kind)
            del keys
        for key in mine:  # P51: only the columns a foreign key reads are kept for _foreign_keys
            if fk_cols is not None and key not in fk_cols:
                parsed_cols.pop(key, None)
    _foreign_keys(c, pkg, parsed_cols, kinds)
    return c.done()


def _check_header(c, where, header, names, mode, kind="csv"):
    if kind == "json" and mode == "exact":
        mode = "equal"  # JSON object keys have no order; the set of keys must match (P14 A-6)
    if mode == "exact" and header != names:
        c.add("E", f"header {header} does not match the schema field names {names} in order", where, "header")
    elif mode == "equal" and sorted(header) != sorted(names):
        c.add("E", "header and schema fields differ", where, "header")
    elif mode == "subset" and not set(header) <= set(names):
        c.add("E", "header has columns not in the schema", where, "header")
    elif mode == "superset" and not set(names) <= set(header):
        c.add("E", "schema fields missing from the header", where, "header")
    elif mode == "partial" and not set(header) & set(names):
        c.add("E", "no header column matches a schema field", where, "header")


_BAD = object()


def _logical(f, x):
    """Parse a value written in the schema (enum item, category) with the field's type, so that it compares with
    parsed cells by meaning: 105 matches a cell '105.0' in a number field (P14 A-3)."""
    ok, v, _ = values.parse(f, x)
    if not ok and not isinstance(x, str):
        ok, v, _ = values.parse(f, str(x).lower() if isinstance(x, bool) else str(x))
    return hk(v) if ok else _BAD


def _categories(f):
    cats = f.get("categories")
    if not isinstance(cats, list):
        return None
    return {_logical(f, x.get("value") if isinstance(x, dict) else x) for x in cats}


def _enum(f, cons):
    e = cons.get("enum") if isinstance(cons, dict) else None
    return {_logical(f, x) for x in e} if isinstance(e, list) else None


def _cmp(f, bound):
    ok, v, _ = values.parse(f, bound if isinstance(bound, str) else str(bound))
    return v if ok else None


def _constraints(c, fw, row, raw, v, cons, f):
    if not cons:
        return
    length_of = v if isinstance(v, (str, list, dict)) else None
    if length_of is not None:
        if "minLength" in cons and len(length_of) < cons["minLength"]:
            c.add("E", f"row {row}: shorter than minLength {cons['minLength']}", fw, "minLength")
        if "maxLength" in cons and len(length_of) > cons["maxLength"]:
            c.add("E", f"row {row}: longer than maxLength {cons['maxLength']}", fw, "maxLength")
    for key, bad in (("minimum", lambda a, b: a < b), ("maximum", lambda a, b: a > b),
                     ("exclusiveMinimum", lambda a, b: a <= b), ("exclusiveMaximum", lambda a, b: a >= b)):
        if key in cons:
            b = _cmp(f, cons[key])
            try:
                if b is not None and bad(v, b):
                    c.add("E", f"row {row}: {raw!r} breaks {key} {cons[key]}", fw, key)
            except TypeError:
                c.add("E", f"{key} {cons[key]!r} cannot be compared with the field type", fw, key + "-type")
    if "pattern" in cons and isinstance(raw, str):
        try:
            if not re.fullmatch(cons["pattern"], raw):
                c.add("E", f"row {row}: {raw!r} does not match pattern {cons['pattern']}", fw, "pattern")
        except re.error as e:
            c.add("E", f"pattern {cons['pattern']!r} is not a valid regular expression: {e}", fw, "pattern-bad")


def _unique(c, where, keys, label, kind="csv"):
    seen = {}
    for i, k in enumerate(keys):
        if any(x is None for x in k):
            continue
        hkey = tuple(hk(x) for x in k)
        if hkey in seen:
            c.add("E", f"rows {seen[hkey]} and {row_no(kind, i)}: {label} repeats {list(map(str, k))}", where,
                  "unique-" + label)
        else:
            seen[hkey] = row_no(kind, i)


def _fk_columns(pkg):
    """{(resource name, field)} that a foreign key of any table reads, on either side (None: keep every column).
    P1-DP-02 keeps the parsed values of these columns only (P51: keeping every parsed column of every table to the
    end of the check held a second copy of all the package's values, about 150 MB per 10^6 rows of a six-column
    table)."""
    need = set()
    try:
        for r, schema in tables.table_resources(pkg):
            for fk in (schema or {}).get("foreignKeys") or []:
                if not isinstance(fk, dict):
                    continue
                ref = fk.get("reference") if isinstance(fk.get("reference"), dict) else {}
                need |= {(_rname(r.get("name")), k) for k in _key_list(fk.get("fields"))}
                need |= {(_rname(ref.get("resource") or r.get("name")), k) for k in _key_list(ref.get("fields"))}
    except TypeError:  # a field list holding a list or an object: keep every column, as before P51
        return None
    return need


def _foreign_keys(c, pkg, parsed_cols, kinds=None):
    kinds = kinds or {}
    by_name = {_rname(r.get("name")): (r, s) for r, s in tables.table_resources(pkg)}
    for r, schema in tables.table_resources(pkg):
        for fk in (schema or {}).get("foreignKeys") or []:
            if not isinstance(fk, dict):
                continue
            src = _key_list(fk.get("fields"))
            ref = fk.get("reference") if isinstance(fk.get("reference"), dict) else {}
            target = _rname(ref.get("resource") or r.get("name"))
            dst = _key_list(ref.get("fields"))
            where = f"{r.get('path')} foreignKey {src}"
            if target not in by_name:
                c.add("E", f"foreign key points to resource {target!r}, not in this package", where, "fk-target")
                continue
            if len(src) != len(dst) or not all((_rname(r.get("name")), k) in parsed_cols for k in src) \
                    or not all((target, k) in parsed_cols for k in dst):
                c.add("E", "foreign key fields do not exist on both sides", where, "fk-fields")
                continue
            # compared by parsed value, so a number 1.0 matches 1 (P14 A-4)
            have = {tuple(hk(x) for x in kv) for kv in zip(*[parsed_cols[(target, k)] for k in dst])}
            for i, kv in enumerate(zip(*[parsed_cols[(_rname(r.get("name")), k)] for k in src])):
                if any(x is None for x in kv):
                    continue
                if tuple(hk(x) for x in kv) not in have:
                    c.add("E", f"row {row_no(kinds.get(r.get('name'), 'csv'), i)}: {list(map(str, kv))} not found in "
                               f"{target} {dst}", where, "fk-missing")


# ---- P1-DP-03: type and description; identifiers are strings; string columns that hide numbers ----

ID_NAME = re.compile(r"(_id|_code|_no|_number)$", re.I)
# Names that are most likely identifiers (R7-09): init keeps them as text and no number type is advised for them
ID_LIKELY = re.compile(r"(?:^|_)(?:id|code|batch|lot|serial|campaign)$", re.I)


def _key_fields(schema):
    """Fields of the primary key, the unique keys and the foreign keys of a table."""
    out = set()
    for k in [(schema or {}).get("primaryKey"), *((schema or {}).get("uniqueKeys") or []),
              *(fk.get("fields") for fk in (schema or {}).get("foreignKeys") or [] if isinstance(fk, dict))]:
        out.update([k] if isinstance(k, str) else [x for x in k if isinstance(x, str)] if isinstance(k, list) else [])
    return out


@check("P1-DP-03", "Fields have type and description; identifiers are strings (R7-09)", applies=_has_tables)
def dp_03(pkg, opts):
    c = Capped()
    for r, schema in tables.table_resources(pkg):
        where = str(r.get("path", ""))
        keys = _key_fields(schema)
        for f in _fields(schema or {}):
            name = str(f.get("name", ""))
            fw = f"{where}#{name}"
            if not f.get("type"):
                c.add("E", "field has no type", fw, "type")
            if not str(f.get("description", "")).strip():
                c.add("E", "field has no description", fw, "description")
            if "x_vocabulary" in f or "x_entity" in f:
                c.add("W", "ADS-1 key x_vocabulary/x_entity accepted as alias; use lusmid:vocabulary/lusmid:entity (R5-10)",
                      fw, "alias")
            is_code = "lusmid:vocabulary" in f or "x_vocabulary" in f or ID_NAME.search(name)
            # P53-A7: the version column of a code list (R6-51) is an identifier, always a string (R7-09); typing
            # it number would make P1-UNIT-01 ask for a unit. No narrowing advice for it.
            cl_version = r.get("lusmid:role") == "codelist" and name.casefold() == "version"
            if is_code and f.get("type") not in (None, "string"):
                c.add("E", f"code or identifier field typed {f.get('type')}; identifiers are always strings (R7-09)",
                      fw, "id-type")
                continue
            if f.get("type") in ("integer", "number"):
                t = tables.read(pkg, r)
                z = next((x for x in (t.column(name) if not t.error else None) or () if isinstance(x, str) and values.LEADING_ZERO.match(x)), None)
                if z is not None:
                    c.add("W", f"value {z!r} starts with 0, so the column is most likely a code; as a number it loses the 0. Type it "
                               "string (R7-09)", fw, "leading-zero")
            likely = ID_LIKELY.search(name) or name in keys
            if f.get("type") == "string" and not (is_code or likely or cl_version) and "lusmid:timezoneAssumed" not in f:
                t = tables.read(pkg, r)
                col = t.column(name) if not t.error else None
                if not col:
                    continue
                mv = _missing_values(schema, f)
                kinds = {values.text_parses_as(x) for x in col if isinstance(x, str) and not _is_missing(x, mv)}
                if kinds and "" not in kinds:
                    narrow = "number" if kinds <= {"integer", "number"} else "/".join(sorted(kinds))
                    c.add("W", f"every value parses as {narrow}; consider typing the field {narrow} (P1-DP-03)",
                          fw, "narrow")
    return c.done()


# ---- P1-UNIT-01: units on every number and integer field ----------------------------------------


@functools.lru_cache(maxsize=None)
def _iso4217():
    with open(os.path.join(rules.DATA, "iso4217.json"), encoding="utf-8") as fh:
        d = json.load(fh)
    return frozenset(d["active"]), frozenset(d["withdrawn"])


@check("P1-UNIT-01", "Every number and integer field declares a UCUM unit or an ISO 4217 currency", applies=_has_tables)
def unit_01(pkg, opts):
    out = []
    for r, schema in tables.table_resources(pkg):
        where = str(r.get("path", ""))
        for f in _fields(schema or {}):
            if f.get("type") not in ("number", "integer"):
                continue
            fw = f"{where}#{f.get('name')}"
            unit = f.get("lusmid:unit", f.get("x_unit"))
            cur = f.get("lusmid:currency", f.get("x_currency"))
            if "x_unit" in f or "x_currency" in f:
                out.append(Finding("W", "ADS-1 key x_unit/x_currency accepted as alias; use lusmid:unit/lusmid:currency (R5-10)", fw))
            if unit is None and cur is None:
                out.append(Finding("E", "number or integer field without lusmid:unit (UCUM; '1' if dimensionless) "
                                        "or lusmid:currency", fw))
            elif unit is not None and not (isinstance(unit, str) and ucum.valid(unit)):
                out.append(Finding("E", f"lusmid:unit {unit!r} is not a UCUM code (case matters, no spaces; e.g. 'mg', "
                                        f"'%', '{{count}}', '1'){ucum.hint(unit)}", fw))
            if cur is not None:
                active, withdrawn = _iso4217()
                if isinstance(cur, str) and cur in withdrawn:
                    out.append(Finding("W", f"lusmid:currency {cur!r} is a withdrawn ISO 4217 code; right only for "
                                            "historical values", fw))
                elif not (isinstance(cur, str) and cur in active):
                    out.append(Finding("E", f"lusmid:currency {cur!r} is not an ISO 4217 currency code", fw))
    return out


# ---- P1-TIME-01: dates and date-times (R7-03, R7-04, R7-04a) -------------------------------------

@check("P1-TIME-01", "Dates are RFC 3339 full-date; date-times carry an offset (R7-04, R7-04a)", applies=_has_tables)
def time_01(pkg, opts):
    c = Capped()
    for r, schema in tables.table_resources(pkg):
        where = str(r.get("path", ""))
        t = tables.read(pkg, r)
        if t.error:
            continue
        fields = _fields(schema or {})
        for f in fields:
            name, typ = f.get("name"), f.get("type")
            fw = f"{where}#{name}"
            col = t.column(name)
            if col is None:
                continue
            mv = _missing_values(schema, f)
            if typ in ("date", "datetime") and f.get("format", "default") not in ("default",):
                c.add("E", f"format {f.get('format')!r} not allowed; use the RFC 3339 default form", fw, "format")
            if typ == "datetime":
                if t.kind == "parquet":
                    at = t.arrow_types.get(name, "")
                    if at.startswith("timestamp") and "tz=" not in at:
                        c.add("E", f"Parquet timestamp without time zone ({at})", fw, "tz")
                    continue
                for i, raw in enumerate(col):
                    if isinstance(raw, str) and not _is_missing(raw, mv) and values.DATETIME.match(raw) \
                            and not values.has_offset(raw):
                        c.add("E", f"row {row_no(t.kind, i)}: {raw!r} has no UTC offset", fw, "offset")
            if typ == "string":
                vals = [x for x in col if isinstance(x, str) and not _is_missing(x, mv)]
                local = [(i, x) for i, x in enumerate(col) if isinstance(x, str) and not _is_missing(x, mv)
                         and values.LOCAL_DATETIME.match(x)]
                offset = any(values.DATETIME.match(x) and values.has_offset(x) for x in vals)
                if local and offset:
                    # some values carry an offset and some do not: the ones without fail (R7-04, P14 A-12)
                    for i, x in local:
                        c.add("E", f"row {row_no(t.kind, i)}: {x!r} has no UTC offset, while other values in this "
                                   "field carry one (R7-04)", fw, "mixed-offset")
                elif local:
                    # P53-A3: checked per value. Every value that is a whole local date-time fails unless the field
                    # declares lusmid:timezoneAssumed, whatever the other values are (a plain date, or text that
                    # only contains a date-time, is not a local date-time and is not reported)
                    if "lusmid:timezoneAssumed" not in f:
                        for i, x in local:
                            c.add("E", f"row {row_no(t.kind, i)}: {x!r} is a local date-time without UTC offset; a "
                                       "string field holding source local times needs lusmid:timezoneAssumed and a "
                                       "derived RFC 3339 field (R7-04, R7-04a)", fw, "local")
                    else:
                        if f.get("lusmid:origin") != "raw":
                            c.add("E", "raw local-time field declares lusmid:origin 'raw' (R7-04a)", fw, "origin")
                        if not any(g.get("type") == "datetime" for g in fields):
                            c.add("E", "no derived RFC 3339 datetime field in this table (R7-04a)", fw, "derived")
    return c.done()


# ---- P1-CODE-01: code-list tables carry a version (R6-51) ---------------------------------------

CODELIST_EXT = (".csv", ".tsv", ".parquet", ".json", ".jsonl")


def _codelist_files(pkg):
    """Table files under codelists/ (a README or notes file there is not a code list; P14 A-11)."""
    return [f for f in pkg.files if f.startswith("codelists/") and f.lower().endswith(CODELIST_EXT)]


def _has_codelists(pkg):
    has = bool(_codelist_files(pkg)) or any(
        r.get("lusmid:role") == "codelist" for r in pkg.resources)
    return (True, "") if has else (False, "no codelists/ folder in this package")


@check("P1-CODE-01", "Every code-list table carries a version (R6-51)", applies=_has_codelists)
def code_01(pkg, opts):
    out = []
    listed = {r.get("path"): r for r in pkg.resources}
    for f in _codelist_files(pkg):
        r = listed.get(f)
        if r is None:
            out.append(Finding("E", "code-list file is not listed as a resource", f))
            continue
        if r.get("lusmid:role") != "codelist":
            out.append(Finding("E", "code-list resource has lusmid:role other than 'codelist'", f))
        if str(r.get("version", "")).strip():
            continue
        t = tables.read(pkg, r) if tables.is_table(r) else None
        col = t.column("version") if t is not None and not t.error else None
        if col and all(str(x or "").strip() for x in col):
            continue
        out.append(Finding("E", "code list has no version (resource 'version' or a filled 'version' column)", f))
    return out
