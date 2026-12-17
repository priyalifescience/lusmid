"""`lusmid init`: draft a package from CSV or Parquet files (spec 15.2).

It copies the data files unchanged (values are never rewritten, R7-14), drafts datapackage.json with inferred
field types (100%-parse rule: a column gets a narrower type only when every non-empty value parses), and writes a
card skeleton whose questions sit in HTML comments. Everything a person must decide is left empty on purpose, so
`lusmid validate` lists it. init never writes descriptions, units, licences or card text itself (R11-02).
"""
import csv
import datetime as dt
import io
import json
import os
import re
import shutil

from . import rules, values
from .checks.p1_tables import ID_LIKELY, ID_NAME

PROFILE = "https://w3id.org/lusmid/profiles/0.1/datapackage.json"
SPEC = "https://w3id.org/lusmid/spec/0.1"
BASELINE = "xw-2026.12-a22draft2025-07"
DATA_EXT = (".csv", ".parquet")


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "dataset"


# ---- type inference ------------------------------------------------------------------------------

def _file_notes(header, body):
    """What a person must look at in the shape of the file. Found with original files of seven agencies, 17 Dec 2026."""
    n, real = [], [h for h in header if h.strip()]
    if len(real) < len(header):
        n.append(f"{len(header) - len(real)} of {len(header)} columns have no name. If the first line is a title, delete it; delete empty "
                 "columns at the end, and name the others (R5-07)")
    if len(set(real)) < len(real):
        n.append("two columns have the same name; init reads only the last one. Rename them")
    if any(h != h.strip() for h in real):
        n.append("some column names start or end with a space; remove it in the source export")
    if any(values.NUM.match(h) and len(h) != 4 or values.DATE.match(h) or NATIONAL_DATE.match(h) for h in real):
        n.append("the first line looks like data, not like column names (it holds a number or a date). Add a line with column names, "
                 "or the first record is lost")
    inner = [h for h in real if " " in h.strip() or re.search(r"[(\[%]", h)]
    if inner:
        n.append(f"{len(inner)} column names hold a space or a unit, for example {inner[0].strip()!r}. Short names without spaces are safer for "
                 "software; a unit belongs in lusmid:unit (R7-07)")
    odd = [i for i, r in enumerate(body, 2) if r and len(r) != len(header)]
    if odd:
        n.append(f"{len(odd)} rows have more or fewer cells than the first line, first at row {odd[0]}; values can stand in the wrong column")
    return n


def _csv_columns(path):
    with open(path, "rb") as f:
        raw = f.read()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        raise ValueError(f"{os.path.basename(path)} is not UTF-8 ({e}); export it as UTF-8 first")
    text = text.lstrip("﻿")
    rows = list(csv.reader(io.StringIO(text, newline="")))
    if not rows:
        raise ValueError(f"{os.path.basename(path)} is empty")
    header, body = rows[0], rows[1:]
    if len(header) == 1:  # found with real data, 17 Dec 2026: semicolon files were read as one column, without a word
        seps = ((";", "semicolons"), ("\t", "tabs"), ("|", "vertical bars"), ("~", "tildes"))
        for sep, label in sorted(seps, key=lambda x: -header[0].count(x[0]))[:1]:  # the most frequent one: DF;Route~Trade_Name~...
            if sep in header[0]:
                raise ValueError(f"{os.path.basename(path)} seems to separate its columns with {label}, not commas; save it "
                                 "as comma-separated CSV (UTF-8) with a full stop as decimal mark, then run init again")
    return header, _file_notes(header, body), {h: [r[i] if i < len(r) else "" for r in body] for i, h in enumerate(header)}


# A date as people write it: 12/03/1998, 3.12.1998, Aug 24, 2026, 24-Aug-2026
NATIONAL_DATE = re.compile(r"^(?:\d{1,2}[/.]\d{1,2}[/.](?:\d{4}|\d{2})|[A-Z][a-z]{2,8}\.? \d{1,2}, \d{4}|\d{1,2}[- ][A-Za-z]{3,9}[- ]\d{4})$")
EMAIL = re.compile(r"(?<![\w.%+-])[\w.%+-]+@[\w-]+(?:\.[\w-]+)+")
MONTH_YEAR = re.compile(r"^[A-Za-z]{3,9}[. -]{1,2}(?:\d{2}|\d{4})$")  # nov.18, Nov 2018
WITH_UNIT = re.compile(r"^[0-9]+(?:\.[0-9]+)?\s?([A-Za-z%\u00b5/]{1,8})$")  # 5MG, 10 mg
TRY_ORDER = ("boolean", "integer", "number", "date", "datetime")


def _parses(t, s):
    if t == "boolean":
        return s in ("true", "false")
    if t == "datetime":
        return bool(values.DATETIME.match(s)) and values.has_offset(s) and values.parse({"type": t}, s)[0]
    return values.parse({"type": t}, s)[0]


def infer_text_column(name, vals):
    """(field dict, notes). notes = lines for the person: values that fail the 100%-parse rule etc."""
    notes = []
    filled = [v for v in vals if v != ""]
    f = {"name": name, "type": "string", "description": ""}
    placeholders = sorted({v for v in filled if rules.is_placeholder(v)})
    if placeholders:
        notes.append(f"{name}: placeholders {placeholders} mean missing? Leave those cells empty in the source export "
                     "or declare real codes in categories (R7-01, R7-02)")
    mails = sum(1 for v in filled if "@" in v and EMAIL.search(v))
    if mails:
        notes.append(f"{name}: {mails} values hold an e-mail address. This is often personal data: leave the column out, or declare it in "
                     "lusmid.personal_data (R7-17)")
    if ID_NAME.search(name) or ID_LIKELY.search(name):
        return f, notes  # identifiers stay strings (R7-09)
    test = [v for v in filled if v not in placeholders]
    if not test:
        return f, notes
    nat = sum(1 for v in test if NATIONAL_DATE.match(v.strip()))
    if nat > len(test) / 2:
        notes.append(f"{name}: {nat} of {len(test)} values look like dates, for example {next(v for v in test if NATIONAL_DATE.match(v.strip()))!r}. "
                     "Write them as YYYY-MM-DD in the source export; 03/04/2026 is read differently in Europe and the US (R7-03)")
        return f, notes
    my = [v for v in test if MONTH_YEAR.match(v)]
    if len(my) > len(test) / 2:
        notes.append(f"{name}: {len(my)} of {len(test)} values look like a month and a year, for example {my[0]!r}. Write them as YYYY-MM (R7-03)")
        return f, notes
    units = sorted({m.group(1) for m in map(WITH_UNIT.match, test) if m})
    if units and sum(1 for v in test if WITH_UNIT.match(v)) > len(test) / 2 and len(units) <= 12:
        notes.append(f"{name}: numbers are written with a unit in the cell ({', '.join(units)}). Keep the number in the cell and the unit in "
                     "lusmid:unit" + ("; more than one spelling or unit is used" if len(units) > 1 else "") + " (R7-05, R7-07)")
        return f, notes
    zero = next((v for v in test if values.LEADING_ZERO.match(v)), None)
    if zero is not None and all(values.text_parses_as(v) in ("integer", "number") or values.LEADING_ZERO.match(v) for v in test):
        notes.append(f"{name}: {zero!r} starts with 0, so the column is kept as text; as a number it would lose the 0 (R7-09)")
        return f, notes
    fails = {t: [v for v in test if not _parses(t, v)] for t in TRY_ORDER}
    full = [t for t in TRY_ORDER if not fails[t]]
    if full:
        f["type"] = full[0]
        if full[0] == "boolean":
            f["trueValues"], f["falseValues"] = ["true"], ["false"]
    else:
        near = min(("integer", "number", "date", "datetime"), key=lambda t: len(fails[t]))
        bad = fails[near]
        if len(bad) <= max(1, len(test) // 10) and len(bad) < len(test):
            shown = ", ".join(repr(x) for x in sorted(set(bad))[:5])
            notes.append(f"{name}: {len(bad)} of {len(test)} values do not parse as {near}: {shown}. Kept as string "
                         "(100%-parse rule); fix the source export or keep the column as text")
    if f["type"] == "string" and test and all(values.LOCAL_DATETIME.match(v) for v in test):
        notes.append(f"{name}: local date-times without offset. Keep this column as the raw field with "
                     "lusmid:origin 'raw' and lusmid:timezoneAssumed, and add a derived RFC 3339 column (R7-04a)")
    return f, notes


ARROW = (("bool", "boolean"), ("int", "integer"), ("uint", "integer"), ("float", "number"), ("double", "number"),
         ("halffloat", "number"), ("decimal", "number"), ("date32", "date"), ("date64", "date"),
         ("timestamp", "datetime"), ("time", "time"), ("string", "string"), ("large_string", "string"))


def _parquet_fields(path):
    import pyarrow.parquet as pq
    schema = pq.read_schema(path)
    fields, notes = [], []
    for col in schema:
        at = str(col.type)
        t = next((v for k, v in ARROW if at.startswith(k)), "string")
        f = {"name": col.name, "type": t, "description": ""}
        if t == "boolean":
            f["trueValues"], f["falseValues"] = ["true"], ["false"]
        if t != "string" and ID_NAME.search(col.name):
            notes.append(f"{col.name}: identifier stored as {at} in Parquet; identifiers are strings (R7-09). "
                         "Change the source export; init never rewrites values")
        if t == "datetime" and "tz=" not in at:
            notes.append(f"{col.name}: Parquet timestamp without time zone ({at}); export it with a zone (R7-04)")
        fields.append(f)
    return fields, notes


def _guess_key(fields, columns):
    order = sorted(fields, key=lambda f: (not ID_NAME.search(f["name"]), fields.index(f)))
    for f in order:
        col = columns.get(f["name"])
        if col and all(v != "" for v in col) and len(set(col)) == len(col):
            return [f["name"]]
    return None


# ---- skeletons -------------------------------------------------------------------------------------

def descriptor_skeleton(name, created_at=None):
    created = created_at or dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()
    return {
        "$schema": PROFILE,
        "name": name,
        "title": "",
        "description": "",
        "homepage": "",
        "contributors": [],
        "lusmid": {
            "spec": SPEC,
            "level_claimed": "1",
            "profiles": [],
            "record_class": "",
            "access": "",
            "personal_data": "",
            "licences": [],
            "dataset_version": "0.1.0",
            "frozen": False,
            "regulatory_baseline": BASELINE,
            "created_at": created,
        },
        "resources": [],
    }


def _questions():
    with open(os.path.join(rules.DATA, "card_questions.json"), encoding="utf-8") as f:
        return json.load(f)["sections"]


def card_skeleton(title=""):
    from .cards import SECTIONS
    q = _questions()
    lines = ["---", 'pretty_name: ""', 'license: ""', "tags: []", f"lusmid_spec: {SPEC}", 'lusmid_level_claimed: "1"',
             'lusmid_author_role: ""', 'lusmid_reviewer_role: ""', 'lusmid_review_date: ""', "---",
             f"# {title or 'Dataset title'}", "",
             "<!-- One paragraph, written by a person: what this dataset is. Tools write only this skeleton (R11-02). -->",
             ""]
    for s in SECTIONS:
        lines += [f"## {s}", "", f"<!-- {q[s]} -->", ""]
        if s == "Uses":
            lines += ["### Known biases", "", "<!-- Which known biases and data gaps should users know about? -->", "",
                      "Not for:", "<!-- One use to avoid per line, each starting with '- ' (R11-04). -->", ""]
    return "\n".join(lines)


# ---- init ------------------------------------------------------------------------------------------

def init(source, out=None, name=None, created_at=None):
    """Write a draft package. Returns (package folder, notes for the person)."""
    source = os.path.abspath(source)
    if not os.path.exists(source):  # P53-A11: a usage error, before anything is created
        raise ValueError(f"source not found: {source}")
    if os.path.isdir(source):
        files = sorted(os.path.join(source, f) for f in os.listdir(source) if f.lower().endswith(DATA_EXT))
    elif source.lower().endswith(DATA_EXT):
        files = [source]
    else:
        raise ValueError("init takes a .csv or .parquet file, or a folder holding them")
    if not files:
        raise ValueError(f"no .csv or .parquet files in {source}")
    base = os.path.splitext(os.path.basename(source.rstrip("/\\")))[0]
    name = slug(name or base)
    out = os.path.abspath(out or os.path.join(os.path.dirname(source), f"{name}-lusmid"))
    if os.path.exists(out) and os.listdir(out):
        raise ValueError(f"{out} exists and is not empty; init never overwrites")
    created = not os.path.exists(out)
    try:
        return _write_draft(files, out, name, created_at)
    except BaseException:
        if created and os.path.isdir(out):  # P53-A11: a failed init leaves no half-written draft behind
            shutil.rmtree(out, ignore_errors=True)
        raise


def _write_draft(files, out, name, created_at):
    desc = descriptor_skeleton(name, created_at)
    notes = []
    os.makedirs(os.path.join(out, "data"), exist_ok=True)
    used = set()
    for path in files:
        fn = os.path.basename(path)
        rname = slug(os.path.splitext(fn)[0])
        while rname in used:
            rname += "-x"
        used.add(rname)
        shutil.copyfile(path, os.path.join(out, "data", fn))
        if fn.lower().endswith(".csv"):
            header, n, cols = _csv_columns(path)
            notes += [f"data/{fn}: {x}" for x in n]
            fields = []
            for h in header:
                f, n = infer_text_column(h, cols[h])
                fields.append(f)
                notes += [f"data/{fn} {x}" for x in n]
            fmt, mt = "csv", "text/csv"
        else:
            import pyarrow.parquet as pq
            fields, n = _parquet_fields(path)
            notes += [f"data/{fn} {x}" for x in n]
            t = pq.read_table(path)
            cols = {c: ["" if v is None else str(v) for v in t.column(c).to_pylist()] for c in t.column_names}
            fmt, mt = "parquet", "application/vnd.apache.parquet"
        schema = {"fields": fields, "missingValues": [""]}
        key = _guess_key(fields, cols)
        if key:
            schema["primaryKey"] = key
            notes.append(f"data/{fn}: primaryKey guessed as {key}; confirm it is the natural key (R5-07)")
        else:
            notes.append(f"data/{fn}: no column is unique and always filled; declare primaryKey, or add "
                         "lusmid_record_id (R5-07, 8.6)")
        res = {"name": rname, "path": f"data/{fn}", "type": "table", "format": fmt, "mediatype": mt,
               "lusmid:role": "data", "schema": schema}
        if fmt == "csv":
            res["encoding"] = "utf-8"
        desc["resources"].append(res)
    desc["resources"].append({"name": "readme", "path": "README.md", "lusmid:role": "card", "mediatype": "text/markdown"})
    with open(os.path.join(out, "README.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write(card_skeleton())
    from .build import seal
    from .build import write_descriptor
    write_descriptor(out, desc)
    seal(out, package_hash=False)  # sizes and hashes only; views come with `lusmid build`
    return out, notes
