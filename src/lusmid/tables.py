"""Reading table resources for the value checks (read-only; values are never rewritten, R7-14).

A Table holds the header and the rows as raw cell values:
  CSV         -> str for every cell (exactly as written, after RFC 4180 unquoting)
  Parquet     -> native Python values from pyarrow (None for null), plus the Arrow type of each column
  JSON/JSONL  -> native JSON values (array of objects; missing key = None)
"""
import csv
import io
import json
from dataclasses import dataclass, field

# P50: Python's csv module refuses a cell over 131,072 characters ("field larger than field limit"), so a valid CSV
# with one long free-text value was reported as unreadable. RFC 4180 sets no limit; every CSV reader of this tool
# (tables, level2.read_csv, dictionary.csv, the QMS index) shares this process-wide setting. 2**31 - 1 is the largest
# value a C long holds on every platform (Windows included).
csv.field_size_limit(2 ** 31 - 1)


@dataclass
class Table:
    resource: dict
    header: list
    rows: list
    kind: str  # csv | parquet | json
    arrow_types: dict = field(default_factory=dict)
    error: str = ""

    def column(self, name):
        if name not in self.header:
            return None
        i = self.header.index(name)
        return [r[i] if i < len(r) else None for r in self.rows]


def table_schema(pkg, resource):
    sch = resource.get("schema")
    if isinstance(sch, dict):
        return sch
    if isinstance(sch, str) and not sch.startswith(("http://", "https://")) and pkg.exists(sch):
        try:
            with open(pkg.path(sch), encoding="utf-8") as f:
                d = json.load(f)
            return d if isinstance(d, dict) else None
        except ValueError:
            return None
    return None


TABULAR_EXT = (".csv", ".tsv", ".parquet", ".jsonl")
TABLE_ROLES = ("data", "codelist", "fileset-index")


def is_table(r) -> bool:
    """A resource is a table if it says so (type 'table'), carries a Table Schema, or is a data, code-list or
    FileSet-index resource in a tabular format. Table checks must not be skipped because `type` was left out
    (P14 review C-2). Views and the card are never tables."""
    if not isinstance(r, dict) or r.get("lusmid:role") in ("view", "card"):
        return False
    if r.get("type") == "table" or "schema" in r:
        return True
    path = str(r.get("path", "")).lower()
    fmt = str(r.get("format", "")).lower()
    tabular = path.endswith(TABULAR_EXT) or fmt in ("csv", "tsv", "parquet", "jsonl")
    return tabular and r.get("lusmid:role") in TABLE_ROLES


def table_resources(pkg):
    """(resource, Table Schema dict or None) for every table resource (see is_table)."""
    return [(r, table_schema(pkg, r)) for r in pkg.resources if is_table(r)]


_CACHE = {}


def read(pkg, resource) -> Table:
    path = str(resource.get("path", ""))
    key = (pkg.root, path)
    if key in _CACHE:
        return _CACHE[key]
    t = _read(pkg, resource, path)
    _CACHE[key] = t
    return t


def clear_cache():
    _CACHE.clear()


def _read(pkg, resource, path) -> Table:
    if not pkg.exists(path):
        return Table(resource, [], [], "none", error=f"file {path} not found")
    low = path.lower()
    try:
        if low.endswith(".csv"):
            return _read_csv(pkg.path(path), resource, table_schema(pkg, resource))
        if low.endswith(".parquet"):
            return _read_parquet(pkg.path(path), resource)
        if low.endswith(".jsonl"):
            with open(pkg.path(path), encoding="utf-8") as f:
                objs = [json.loads(line) for line in f if line.strip()]
            return _from_objects(objs, resource, "json")
        if low.endswith(".json"):
            with open(pkg.path(path), encoding="utf-8") as f:
                objs = json.load(f)
            if not isinstance(objs, list):
                return Table(resource, [], [], "json", error="JSON table must be an array of objects")
            return _from_objects(objs, resource, "json")
    except UnicodeDecodeError as e:
        return Table(resource, [], [], "csv", error=f"not valid UTF-8: {e}")
    except Exception as e:  # pyarrow, json and csv errors
        return Table(resource, [], [], "none", error=f"cannot read {path}: {type(e).__name__}: {e}")
    return Table(resource, [], [], "none", error=f"no table reader for {path}")


def _read_csv(full, resource, schema=None) -> Table:
    d = resource.get("dialect") if isinstance(resource.get("dialect"), dict) else {}
    enc = (resource.get("encoding") or "utf-8").lower()
    if enc not in ("utf-8", "utf8"):
        return Table(resource, [], [], "csv", error=f"CSV encoding must be UTF-8 (L1-1), declared {enc}")
    esc = d.get("escapeChar")
    kw = dict(delimiter=d.get("delimiter", ","), quotechar=d.get("quoteChar", '"'), doublequote=d.get("doubleQuote", True),
              escapechar=esc if isinstance(esc, str) and len(esc) == 1 else None,
              skipinitialspace=bool(d.get("skipInitialSpace", False)), strict=True)
    cc = d.get("commentChar")
    rows = None
    if not (isinstance(cc, str) and cc):
        # P51: stream the file into the reader. Reading it whole kept the bytes, the text and the StringIO copy
        # (4 bytes per character) alive next to the rows: about 6x the file size on top of the rows at 10^6 rows.
        # utf-8-sig drops one leading BOM, as before. Invalid UTF-8 falls back to the whole-file read below, so
        # the error message (with its absolute byte position) stays as it was.
        try:
            with open(full, encoding="utf-8-sig", newline="") as f:
                rows = list(csv.reader(f, **kw))
        except UnicodeDecodeError:
            rows = None
    if rows is None:
        with open(full, "rb") as f:
            raw = f.read()
        text = raw.decode("utf-8")
        if text.startswith("﻿"):
            text = text[1:]
        if isinstance(cc, str) and cc:
            # Table Schema dialect: a line that begins with commentChar is ignored
            text = "".join(line for line in text.splitlines(keepends=True) if not line.startswith(cc))
        rows = list(csv.reader(io.StringIO(text, newline=""), **kw))
    if d.get("header", True) is False:
        sch = schema if isinstance(schema, dict) else {}
        header = [f.get("name") for f in sch.get("fields", []) if isinstance(f, dict)]
    else:
        header, rows = (rows[0], rows[1:]) if rows else ([], [])
    return Table(resource, header, rows, "csv")


def _read_parquet(full, resource) -> Table:
    import pyarrow.parquet as pq
    t = pq.read_table(full)
    header = list(t.column_names)
    cols = [t.column(i).to_pylist() for i in range(t.num_columns)]
    rows = [list(r) for r in zip(*cols)] if cols else []
    types = {n: str(t.schema.field(n).type) for n in header}
    return Table(resource, header, rows, "parquet", arrow_types=types)


def _from_objects(objs, resource, kind) -> Table:
    header = []
    for o in objs:
        if isinstance(o, dict):
            for k in o:
                if k not in header:
                    header.append(k)
    rows = [[o.get(h) if isinstance(o, dict) else None for h in header] for o in objs]
    return Table(resource, header, rows, kind)
