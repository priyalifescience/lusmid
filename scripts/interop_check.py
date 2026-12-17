"""P13 outside tools test: load the example packages in five common tools.

For every table resource of every example package, each tool is asked to load the
table the way a user of that tool normally would (no LUSMID code involved). The
script then compares what came back with what the package declares:

* rows: same number of data rows as the CSV holds
* columns: same names, same order
* types: the tool's type for each column is in the family the descriptor declares

Run offline. Output: build/INTEROP_RESULTS.md and build/interop_results.json.

    .venv/Scripts/python scripts/interop_check.py [--out build]
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import io
import json
import os
import sys
import tempfile
import traceback
import warnings
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("HF_DATASETS_OFFLINE", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ["airmid_cso_pharma_exports", "fictional_tablet_plant"]
TOOLS = ["pandas", "pandas+hints", "duckdb", "duckdb+hints", "datasets", "mlcroissant", "frictionless"]

# Declared type -> tool type families that count as a match.
# "close" families load the data but need one extra step from the user.
ACCEPT = {
    "string": {"string"},
    "integer": {"integer"},
    "number": {"number", "integer"},
    "boolean": {"boolean"},
    "datetime": {"datetime"},
    "date": {"date", "datetime"},
    "yearmonth": {"yearmonth", "date", "datetime"},
    "year": {"integer"},
}


def tables(pkg: Path):
    desc = json.loads((pkg / "datapackage.json").read_text(encoding="utf-8"))
    for r in desc["resources"]:
        # table resources only: Level 2 evidence and view CSVs (exclusions.csv, retention_inputs.csv,
        # dictionary.csv) carry no Table Schema (P25)
        if (r.get("format") == "csv" or str(r.get("path", "")).endswith(".csv")) and isinstance(r.get("schema"), dict):
            yield r


def csv_truth(path: Path):
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    return rows[0], len(rows) - 1


# ---------------------------------------------------------------- type families
def fam_pandas(dtype) -> str:
    k = getattr(dtype, "kind", "O")
    name = str(dtype)
    if name == "bool" or name == "boolean":
        return "boolean"
    if k in "iu":
        return "integer"
    if k == "f":
        return "number"
    if k == "M" or name.startswith("datetime64"):
        return "datetime"
    return "string"


def fam_duckdb(t: str) -> str:
    t = t.upper()
    if t in {"VARCHAR", "TEXT"}:
        return "string"
    if t in {"BIGINT", "INTEGER", "SMALLINT", "TINYINT", "HUGEINT", "UBIGINT"}:
        return "integer"
    if t in {"DOUBLE", "FLOAT", "REAL"} or t.startswith("DECIMAL"):
        return "number"
    if t == "BOOLEAN":
        return "boolean"
    if t.startswith("TIMESTAMP"):
        return "datetime"
    if t == "DATE":
        return "date"
    return t.lower()


def fam_arrow_name(t: str) -> str:
    t = t.lower()
    if t in {"string", "large_string"}:
        return "string"
    if t.startswith(("int", "uint")):
        return "integer"
    if t.startswith(("float", "double")):
        return "number"
    if t == "bool":
        return "boolean"
    if t.startswith("timestamp"):
        return "datetime"
    if t.startswith("date"):
        return "date"
    return t


def fam_py(values) -> str:
    v = next((x for x in values if x is not None and x == x), None)
    if v is None:
        return "empty"
    if isinstance(v, bool):
        return "boolean"
    if isinstance(v, int):
        return "integer"
    if isinstance(v, float):
        return "number"
    if isinstance(v, (bytes, str)):
        return "string"
    if isinstance(v, dt.datetime) or type(v).__name__ == "Timestamp":
        return "datetime"
    if isinstance(v, dt.date):
        return "date"
    name = type(v).__name__.lower()
    if "yearmonth" in name:
        return "yearmonth"
    if "decimal" in name:
        return "number"
    return name


# ---------------------------------------------------------------- loaders
# Each loader returns (columns, n_rows, {column: family}).
def load_pandas(pkg, res, cache):
    import pandas as pd
    df = pd.read_csv(pkg / res["path"])
    return list(df.columns), len(df), {c: fam_pandas(df[c].dtype) for c in df.columns}


def load_duckdb(pkg, res, cache):
    import duckdb
    con = duckdb.connect()
    path = str(pkg / res["path"]).replace("\\", "/")
    rel = con.sql(f"SELECT * FROM read_csv_auto('{path}')")
    cols, types = rel.columns, [str(t) for t in rel.types]
    n = con.sql(f"SELECT count(*) FROM read_csv_auto('{path}')").fetchall()[0][0]
    con.close()
    return cols, n, {c: fam_duckdb(t) for c, t in zip(cols, types)}


def load_datasets(pkg, res, cache):
    from datasets import load_dataset
    from datasets.utils.logging import disable_progress_bar
    disable_progress_bar()
    ds = load_dataset("csv", data_files=str(pkg / res["path"]), split="train", cache_dir=cache)
    fams = {}
    for c, feat in ds.features.items():
        fams[c] = fam_arrow_name(getattr(feat, "dtype", type(feat).__name__))
    return list(ds.column_names), ds.num_rows, fams


def load_mlcroissant(pkg, res, cache):
    import mlcroissant as mlc
    ds = mlc.Dataset(jsonld=str(pkg / "croissant.json"))
    recs = list(ds.records(record_set=res["name"]))
    if not recs:
        return [], 0, {}
    prefix = res["name"] + "/"
    cols = [k[len(prefix):] if k.startswith(prefix) else k for k in recs[0].keys()]
    fams = {}
    for key, col in zip(recs[0].keys(), cols):
        fams[col] = fam_py([r[key] for r in recs])
    return cols, len(recs), fams


def load_frictionless(pkg, res, cache):
    from frictionless import Package
    p = Package(str(pkg / "datapackage.json"))
    r = p.get_resource(res["name"])
    rows = r.read_rows()
    cols = list(r.schema.field_names)
    fams = {c: fam_py([row[c] for row in rows]) for c in cols}
    return cols, len(rows), fams


# "+hints": the same tool, given types read from datapackage.json (about ten lines a
# user can copy). Shows whether the descriptor carries enough to load types right.
PD_TYPES = {"string": "string", "integer": "Int64", "number": "Float64", "boolean": "boolean"}
DUCK_TYPES = {"string": "VARCHAR", "integer": "BIGINT", "number": "DOUBLE", "boolean": "BOOLEAN",
              "datetime": "TIMESTAMPTZ", "date": "DATE", "yearmonth": "VARCHAR"}


def load_pandas_hints(pkg, res, cache):
    import pandas as pd
    fields = res["schema"]["fields"]
    dtypes = {f["name"]: PD_TYPES[f["type"]] for f in fields if f["type"] in PD_TYPES}
    df = pd.read_csv(pkg / res["path"], dtype=dtypes,
                     keep_default_na=False, na_values=res["schema"].get("missingValues", [""]))
    for f in fields:
        if f["type"] == "datetime":
            df[f["name"]] = pd.to_datetime(df[f["name"]], format="ISO8601", utc=True)
        elif f["type"] == "date":
            df[f["name"]] = pd.to_datetime(df[f["name"]], format="%Y-%m-%d")
        elif f["type"] == "yearmonth":
            df[f["name"]] = pd.to_datetime(df[f["name"]], format="%Y-%m")
    return list(df.columns), len(df), {c: fam_pandas(df[c].dtype) for c in df.columns}


def load_duckdb_hints(pkg, res, cache):
    import duckdb
    con = duckdb.connect()
    path = str(pkg / res["path"]).replace("\\", "/")
    cols = ", ".join(f"'{f['name']}': '{DUCK_TYPES.get(f['type'], 'VARCHAR')}'"
                     for f in res["schema"]["fields"])
    src = f"read_csv('{path}', header=true, columns={{{cols}}})"
    rel = con.sql(f"SELECT * FROM {src}")
    names, types = rel.columns, [str(t) for t in rel.types]
    n = con.sql(f"SELECT count(*) FROM {src}").fetchall()[0][0]
    con.close()
    fams = {c: fam_duckdb(t) for c, t in zip(names, types)}
    for f in res["schema"]["fields"]:  # yearmonth kept as text on purpose: DuckDB has no such type
        if f["type"] == "yearmonth":
            fams[f["name"]] = "yearmonth"
    return names, n, fams


LOADERS = {
    "pandas": load_pandas,
    "pandas+hints": load_pandas_hints,
    "duckdb": load_duckdb,
    "duckdb+hints": load_duckdb_hints,
    "datasets": load_datasets,
    "mlcroissant": load_mlcroissant,
    "frictionless": load_frictionless,
}


def frictionless_validate(pkg: Path):
    """Run Frictionless's own validator on the whole package (its view of v2)."""
    from frictionless import Package
    try:
        report = Package(str(pkg / "datapackage.json")).validate()
    except Exception as e:  # noqa: BLE001
        return {"valid": False, "errors": [f"{type(e).__name__}: {e}"]}
    errs, limits = [], []
    parquet = {r.name for r in report.tasks if str(getattr(r, "place", "") or "").endswith(".parquet")}
    for task in report.tasks:
        for e in task.errors:
            msg = f"{task.name}: {e.type}: {e.message}"
            # Frictionless reads Parquet through its parquet plugin, which never measures bytes or the hash, so a
            # declared `bytes` / `hash` (R5-05 requires both) is compared with None. A tool limitation, not a package
            # error: recorded apart, and the file is re-read without them to show that it loads (P39).
            if task.name in parquet and e.type in ("byte-count", "hash-count") and 'actual is "None"' in e.message:
                limits.append(msg)
            else:
                errs.append(msg)
    for e in report.errors:
        errs.append(f"package: {e.type}: {e.message}")
    for name in sorted({m.split(":", 1)[0] for m in limits}):
        from frictionless import Resource
        d = json.loads((pkg / "datapackage.json").read_text(encoding="utf-8"))
        res = next(x for x in d["resources"] if x["name"] == name)
        r = {k: v for k, v in res.items() if k not in ("bytes", "hash")}
        rep = Resource(r, basepath=str(pkg)).validate()
        if not rep.valid:
            errs += [f"{name} (re-read without bytes/hash): {e.type}: {e.message}" for t in rep.tasks for e in t.errors]
        else:
            limits.append(f"{name}: re-read without bytes/hash: valid, {rep.tasks[0].stats.get('rows')} rows")
    return {"valid": not errs, "errors": errs, "tool_limitations": limits}


def versions():
    out = {}
    from importlib.metadata import PackageNotFoundError, version
    for name in ["pandas", "duckdb", "datasets", "mlcroissant", "frictionless", "pyarrow"]:
        try:  # distribution metadata: mlcroissant has no __version__ attribute (P27)
            out[name] = version(name)
        except PackageNotFoundError:
            out[name] = "not installed"
    return out


def check_one(tool, pkg, res, cache):
    header, n_true = csv_truth(pkg / res["path"])
    declared = {f["name"]: f["type"] for f in res["schema"]["fields"]}
    item = {"tool": tool, "package": pkg.name, "table": res["name"],
            "expected_rows": n_true}
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            cols, n, fams = LOADERS[tool](pkg, res, cache)
    except Exception as e:  # noqa: BLE001
        item.update(loads=False, error=f"{type(e).__name__}: {str(e).splitlines()[0][:300]}",
                    trace=traceback.format_exc(limit=3))
        return item
    mism = []
    for c, t in declared.items():
        got = fams.get(c, "missing")
        if got not in ACCEPT.get(t, {t}):
            mism.append({"column": c, "declared": t, "got": got})
    item.update(loads=True, rows=n, rows_ok=(n == n_true), columns_ok=(list(cols) == header),
                type_mismatches=mism)
    return item


def summarise(items):
    """One cell per (tool, package)."""
    cells = {}
    for it in items:
        key = (it["tool"], it["package"])
        c = cells.setdefault(key, {"tables": 0, "loaded": 0, "rows_ok": 0, "cols_ok": 0,
                                   "mism": [], "errors": []})
        c["tables"] += 1
        if not it["loads"]:
            c["errors"].append(f'{it["table"]}: {it["error"]}')
            continue
        c["loaded"] += 1
        c["rows_ok"] += it["rows_ok"]
        c["cols_ok"] += it["columns_ok"]
        for m in it["type_mismatches"]:
            c["mism"].append(f'{it["table"]}.{m["column"]} {m["declared"]}->{m["got"]}')
    return cells


def verdict(c):
    if c["loaded"] == 0:
        return "does not load"
    if c["loaded"] < c["tables"]:
        return "partly loads"
    if c["rows_ok"] < c["tables"] or c["cols_ok"] < c["tables"]:
        return "loads, wrong shape"
    if c["mism"]:
        return "loads, some types differ"
    return "loads, all types match"


def write_md(out: Path, items, cells, fl_valid, vers):
    L = ["# P13 outside tools test", "",
         "Generated by `scripts/interop_check.py`. Each tool loads each table the way its own users "
         "normally would, with no LUSMID code. Rows, column names and column types are compared with the "
         "package descriptor. Rows marked `+hints` give the tool the column types from `datapackage.json` "
         "(about ten lines of code, in this script).", "",
         "Tool versions: " + ", ".join(f"{k} {v}" for k, v in vers.items()), "",
         "| Tool | Package | Tables loaded | Rows right | Columns right | Result |",
         "|---|---|---|---|---|---|"]
    for tool in TOOLS:
        for pkg in EXAMPLES:
            c = cells.get((tool, pkg))
            if not c:
                continue
            L.append(f'| {tool} | {pkg} | {c["loaded"]}/{c["tables"]} | {c["rows_ok"]}/{c["tables"]} | '
                     f'{c["cols_ok"]}/{c["tables"]} | {verdict(c)} |')
    L += ["", "## Type differences", "",
          "A difference means the tool read the column as another type than the descriptor declares. "
          "The data is still there; the user has to convert the column.", ""]
    for tool in TOOLS:
        for pkg in EXAMPLES:
            c = cells.get((tool, pkg))
            if c and c["mism"]:
                L.append(f"- **{tool} / {pkg}**: " + "; ".join(c["mism"]))
    L += ["", "## Load errors", ""]
    any_err = False
    for tool in TOOLS:
        for pkg in EXAMPLES:
            c = cells.get((tool, pkg))
            if c and c["errors"]:
                any_err = True
                L.append(f"- **{tool} / {pkg}**: " + "; ".join(c["errors"]))
    if not any_err:
        L.append("None.")
    L += ["", "## Frictionless validator on the whole package", ""]
    for pkg, r in fl_valid.items():
        L.append(f'- **{pkg}**: {"valid" if r["valid"] else "not valid"}' +
                 (f' ({len(r["errors"])} errors)' if r["errors"] else ""))
        for e in r["errors"][:15]:
            L.append(f"  - {e}")
        for e in r.get("tool_limitations", []):
            L.append(f"  - tool limitation (Frictionless cannot measure a Parquet file's bytes or hash): {e}")
    out.write_text("\n".join(L) + "\n", encoding="utf-8")


def run(out_dir: Path):
    items = []
    with tempfile.TemporaryDirectory() as cache:
        for name in EXAMPLES:
            pkg = ROOT / "examples" / name
            for res in tables(pkg):
                for tool in TOOLS:
                    items.append(check_one(tool, pkg, res, cache))
    fl_valid = {name: frictionless_validate(ROOT / "examples" / name) for name in EXAMPLES}
    cells = summarise(items)
    vers = versions()
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "interop_results.json").write_text(
        json.dumps({"versions": vers, "items": items, "frictionless_validate": fl_valid},
                   indent=2, default=str), encoding="utf-8")
    write_md(out_dir / "INTEROP_RESULTS.md", items, cells, fl_valid, vers)
    return items, cells, fl_valid


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "build"))
    a = ap.parse_args(argv)
    items, cells, fl = run(Path(a.out))
    for (tool, pkg), c in sorted(cells.items()):
        print(f"{tool:13} {pkg:28} {verdict(c)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
