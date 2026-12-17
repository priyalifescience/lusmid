"""Level 1 value checks: P1-VAL-01 to P1-VAL-04 (spec 7.1, R7-01 to R7-03, R7-10, R7-11)."""
import re
import unicodedata

from .. import rules, tables, values
from ..registry import Finding, check
from .p1_tables import ID_LIKELY, ID_NAME, Capped, _fields, _has_tables, _is_missing, _missing_values, mv_strings, row_no

RETIRE_KEY = "lusmid:missingRetireBy"  # build proposal, spec issue 16: where the "dated plan" of R7-01 is recorded


def _rows(t, i):
    return row_no(t.kind, i)


def _tables(pkg):
    for r, schema in tables.table_resources(pkg):
        if schema is None:
            continue
        t = tables.read(pkg, r)
        if t.error:
            continue
        yield r, schema, t


# ---- P1-VAL-01: no placeholders that mean missing (R7-01, R7-02) -------------------------------

@check("P1-VAL-01", "No cell holds a placeholder that means missing (R7-01, R7-02)", applies=_has_tables)
def val_01(pkg, opts):
    c = Capped()
    for r, schema, t in _tables(pkg):
        where = str(r.get("path", ""))
        for p in mv_strings(schema.get("missingValues", [""])):
            if p != "" and rules.is_placeholder(p):
                c.add("E", f"table-level missingValues declares placeholder {p!r}; missing is an empty cell or null "
                           "(R7-01). Legacy placeholders go in a field-level missingValues with a retire date",
                      where, "table-mv")
        for f in _fields(schema):
            name = f.get("name")
            col = t.column(name)
            if col is None:
                continue
            fw = f"{where}#{name}"
            cats = {str(x.get("value") if isinstance(x, dict) else x) for x in f.get("categories") or []} \
                if isinstance(f.get("categories"), list) else set()
            field_mv = mv_strings(f["missingValues"]) if isinstance(f.get("missingValues"), list) else []
            legacy = {x for x in field_mv if x != "" and rules.is_placeholder(x)}
            if legacy and not values.DATE.match(str(f.get(RETIRE_KEY, ""))):
                c.add("E", f"field-level missingValues lists legacy placeholders {sorted(legacy)} without a dated plan "
                           f"to retire them ({RETIRE_KEY}: YYYY-MM-DD, R7-01)", fw, "legacy-date")
            elif legacy:
                c.add("W", f"legacy placeholders {sorted(legacy)} accepted until {f[RETIRE_KEY]} (R7-01)", fw, "legacy")
            for i, raw in enumerate(col):
                if not isinstance(raw, str) or raw == "" or not rules.is_placeholder(raw):
                    continue
                if raw in cats or raw in legacy:
                    continue
                c.add("E", f"row {_rows(t, i)}: placeholder {raw!r} used for missing; leave the cell empty, or declare "
                           "a real code in categories with a label (R7-01, R7-02)", fw, "placeholder")
    return c.done()


# ---- P1-VAL-02: partial dates have a precision column (R7-03) ----------------------------------

PARTIAL = re.compile(r"^(?:1[5-9]|2[01])[0-9]{2}(-(0[1-9]|1[0-2]))?\Z")  # ASCII digits only (P53-A4); years 1500 to 2199, so that 0012 is a code
PRECISIONS = {"year", "month", "day"}


@check("P1-VAL-02", "Partial dates (YYYY, YYYY-MM) in string fields have a <field>_precision column (R7-03)",
       applies=_has_tables)
def val_02(pkg, opts):
    c = Capped()
    for r, schema, t in _tables(pkg):
        where = str(r.get("path", ""))
        for f in _fields(schema):
            name = str(f.get("name", ""))
            if f.get("type") != "string" or name.endswith("_precision"):
                continue
            if "lusmid:vocabulary" in f or ID_NAME.search(name) or ID_LIKELY.search(name):
                continue  # identifiers stay strings even when they look like years (R7-09); spec issue 17
            col = t.column(name)
            if col is None:
                continue
            mv = _missing_values(schema, f)
            vals = [(i, x) for i, x in enumerate(col) if isinstance(x, str) and not _is_missing(x, mv)]
            if not vals or not all(PARTIAL.match(x) or values.DATE.match(x) for _, x in vals):
                continue
            if not any(PARTIAL.match(x) for _, x in vals):
                continue  # full dates only: P1-DP-03 suggests typing the field `date`
            fw = f"{where}#{name}"
            prec = t.column(name + "_precision")
            if prec is None:
                c.add("E", f"string field holds partial dates (YYYY or YYYY-MM) but the table has no "
                           f"'{name}_precision' column (R7-03)", fw, "no-precision")
                continue
            for i, x in vals:
                want = "year" if len(x) == 4 else "month" if len(x) == 7 else "day"
                got = prec[i] if i < len(prec) else None
                if got not in PRECISIONS:
                    c.add("E", f"row {_rows(t, i)}: {name}_precision {got!r} is not year, month or day", fw, "bad-precision")
                elif got != want:
                    c.add("E", f"row {_rows(t, i)}: {x!r} has precision {want}, column says {got!r}", fw, "mismatch")
    return c.done()


# ---- P1-VAL-03: list delimiters in CSV (R7-10) ------------------------------------------------

def _csv_list_fields(pkg):
    out = []
    for r, schema in tables.table_resources(pkg):
        if schema is None or not str(r.get("path", "")).lower().endswith(".csv"):
            continue
        for f in _fields(schema):
            if f.get("type") == "list":
                out.append((r, schema, f))
    return out


def _has_csv_lists(pkg):
    return (True, "") if _csv_list_fields(pkg) else (False, "no CSV field of type list")


@check("P1-VAL-03", "CSV list fields declare a delimiter that no item contains (R7-10)", applies=_has_csv_lists)
def val_03(pkg, opts):
    """A joined list cannot show an item that held the delimiter, so the check looks for what that leaves behind:
    empty items, items with edge spaces, quote or escape marks around the delimiter, and items that no longer
    parse as the declared itemType (spec issue 18)."""
    c = Capped()
    for r, schema, f in _csv_list_fields(pkg):
        t = tables.read(pkg, r)
        name = f.get("name")
        fw = f"{r.get('path')}#{name}"
        if "delimiter" not in f:
            c.add("E", "list field does not declare its delimiter (R7-10)", fw, "no-delim")
            continue
        d = str(f["delimiter"])
        if d == "":
            c.add("E", "list delimiter is empty", fw, "no-delim")
            continue
        col = t.column(name) if not t.error else None
        if col is None:
            continue
        mv = _missing_values(schema, f)
        it = f.get("itemType")
        for i, raw in enumerate(col):
            if not isinstance(raw, str) or _is_missing(raw, mv):
                continue
            row = _rows(t, i)
            if "\\" + d in raw or f'"{d}' in raw or f'{d}"' in raw:
                c.add("E", f"row {row}: an item seems to contain the delimiter {d!r} (escaped or quoted); keep the field "
                           "string and make a JSON or Parquet copy authoritative (R7-10)", fw, "escaped")
                continue
            items = raw.split(d)
            if any(x == "" for x in items):
                c.add("E", f"row {row}: empty list item; an item may have held the delimiter {d!r} (R7-10)", fw, "empty")
            elif any(x != x.strip() for x in items):
                c.add("E", f"row {row}: list item with leading or trailing space; check whether the delimiter is "
                           f"{d!r} or an item held it (R7-10)", fw, "space")
            elif it:
                for x in items:
                    ok, _, msg = values.parse({"type": it}, x)
                    if not ok:
                        c.add("E", f"row {row}: item {x!r} {msg}; an item may have held the delimiter (R7-10)",
                              fw, "itemtype")
                        break
    return c.done()


# ---- P1-VAL-04: clean text (R7-11) -----------------------------------------------------------

ENTITY = re.compile(r"&(#\d+|#x[0-9a-fA-F]+|[a-zA-Z][a-zA-Z0-9]{1,31});")


def _bad_controls(s):
    return sorted({f"U+{ord(ch):04X}" for ch in s if ch != "\n" and unicodedata.category(ch) == "Cc"})


def _texts(v):
    """Every non-empty string in a cell, including inside Parquet lists and JSON arrays or objects (P14 A-15)."""
    if isinstance(v, str):
        if v:
            yield v
    elif isinstance(v, (list, tuple)):
        for x in v:
            yield from _texts(x)
    elif isinstance(v, dict):
        for k, x in v.items():
            yield from _texts(k)
            yield from _texts(x)


@check("P1-VAL-04", "Text values are Unicode NFC with no control characters other than line feed (R7-11)",
       applies=_has_tables)
def val_04(pkg, opts):
    c = Capped()
    for r, schema, t in _tables(pkg):
        where = str(r.get("path", ""))
        for h in t.header:
            if isinstance(h, str) and (unicodedata.normalize("NFC", h) != h or _bad_controls(h)):
                c.add("E", f"column name {h!r} is not NFC or holds control characters", where, "header")
        for j, name in enumerate(t.header):
            fw = f"{where}#{name}"
            for i, row in enumerate(t.rows):
                cell = row[j] if j < len(row) else None
                n = _rows(t, i)
                for raw in _texts(cell):
                    if unicodedata.normalize("NFC", raw) != raw:
                        c.add("E", f"row {n}: text is not Unicode NFC-normalised (R7-11)", fw, "nfc")
                    bad = _bad_controls(raw)
                    if bad:
                        c.add("E", f"row {n}: control characters {', '.join(bad)} (only line feed is allowed, R7-11)",
                              fw, "control")
                    if ENTITY.search(raw):
                        c.add("W", f"row {n}: HTML entity {ENTITY.search(raw).group(0)!r} not decoded (R7-11)", fw,
                              "entity")
    return c.done()
