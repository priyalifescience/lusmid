"""P39 outside tools test, Level 3: do common outside tools read the Level 3 files the way the spec intends, and do
their own numbers agree with what the self-check reports?

No LUSMID code is used to read or check the files. Each part uses the outside tool directly:

1. evidence/splits.csv (R6-27): pandas and DuckDB read it; header against the spec list; DuckDB joins it to each split
   table on the record key; every record is assigned once; counts per split against quality.json coverage (R6-30).
2. Croissant splits (R5-20c): mlcroissant reads the splits from the package's own croissant.json (a cr:Split
   RecordSet plus a RecordSet over splits.csv whose split field references it); counts per split compared.
3. evidence/model_bindings.csv (R6-37) and evidence/test_events.csv (R6-45a): pandas and DuckDB; header against the
   spec list; every time stamp parses with its offset; training ends before binding and before the first test use.
4. evidence/hitl_log.parquet (R6-38): pyarrow, pandas and DuckDB read it; the five things R6-38 names are present;
   no row lacks a reviewer or a time.
5. Recomputed with pandas from the data: the train-fitted z-score column has mean 0 and SD 1 on train (R6-35); the
   monitoring baseline n, mean, SD, min, max and histogram counts (R6-36); subgroup coverage counts (R6-30); test rows
   whose input features equal a train row's (R6-31a, P3-LEAK-01). The P3-LEAK-01 conformance fixture is included so
   the outside count can be compared with the check's warning.
6. The JSON evidence files (intended_use, split, labels, preprocessing, monitoring_baseline): the `jsonschema`
   library (Draft 2020-12) validates each against its published LUSMID schema.
7. Stage 1 and Stage 2 runs repeated (scripts/interop_l2.py, which reruns scripts/interop_check.py).

Offline. Output: a Level 3 section appended to build/INTEROP_RESULTS.md and key "level3" in
build/interop_results.json.

    .venv/Scripts/python scripts/interop_l3.py [--out build]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import interop_l2 as L2  # noqa: E402  (outside-tool helpers only: item(), ver(), sha256_file())

PACKAGES = {"fictional_tablet_plant": ROOT / "examples" / "fictional_tablet_plant",
            "good_full (conformance)": ROOT / "conformance" / "level3" / "fixtures" / "good_full"}
LEAK_FIXTURE = ("P3-LEAK-01 (conformance)", ROOT / "conformance" / "level3" / "fixtures" / "P3-LEAK-01")
SCHEMAS = ROOT / "src" / "lusmid" / "data" / "schemas"
LOADS, NOTES, FAILS = L2.LOADS, L2.NOTES, L2.FAILS
item, ver = L2.item, L2.ver

# Column lists named by the spec (R6-27 with the E.4 `table` column, R6-37, R6-45a).
SPLITS_COLS = ["record_id", "split", "split_unit_id", "physical_object_id", "reason", "table"]
BINDINGS_COLS = ["model_id", "model_version", "dataset_version", "package_hash", "splits_used",
                 "training_started_at", "training_ended_at", "bound_at"]
TEST_EVENTS_COLS = ["used_at", "model_id", "model_version"]  # R6-45a; `purpose` is an extra column
# R6-38: AI output, human decision, change made, reviewer, time (column names as in the example and test package)
HITL_NEEDS = {"AI output": "ai_output", "human decision": "human_decision", "change": "human_change",
              "reviewer": "reviewer", "time": "decided_at"}


def jload(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def desc(pkg: Path):
    return jload(pkg / "datapackage.json")


def split_tables(pkg: Path):
    """[(name, path, record key column)] for the tables split.json names."""
    d, sp = desc(pkg), jload(pkg / "evidence" / "split.json")
    out = []
    for r in d["resources"]:
        if r.get("name") in sp.get("tables", []):
            pk = r["schema"].get("primaryKey")
            pk = pk[0] if isinstance(pk, list) and len(pk) == 1 else pk if isinstance(pk, str) else "lusmid_record_id"
            out.append((r["name"], r["path"], pk))
    return out


def subgroup_cols(pkg: Path, table: str):
    r = next(r for r in desc(pkg)["resources"] if r.get("name") == table)
    return {f["lusmid:subgroup"]: f["name"] for f in r["schema"]["fields"] if f.get("lusmid:subgroup")}


def duck_path(p: Path) -> str:
    return str(p).replace("\\", "/")


def parse_ts(v):
    try:
        t = dt.datetime.fromisoformat(str(v))
    except ValueError:
        return None
    return t if t.tzinfo else None


# =============================================================== 1. splits.csv
def test_splits(name, pkg: Path):
    import duckdb
    import pandas as pd
    out = []
    path = pkg / "evidence" / "splits.csv"
    cov = jload(pkg / "quality.json").get("coverage", {})
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    notes = [] if list(df.columns) == SPLITS_COLS else [f"header {list(df.columns)} differs from {SPLITS_COLS}"]
    dup = df.duplicated(subset=["table", "record_id"]).sum()
    if dup:
        notes.append(f"{dup} records assigned more than once")
    by = df["split"].value_counts().to_dict()
    want = cov.get("by_split", {})
    if any(by.get(s, 0) != n for s, n in want.items()):
        notes.append(f"pandas counts {by} differ from quality.json coverage.by_split {want}")
    out.append(item("1 splits.csv", name, "evidence/splits.csv", f"pandas {ver('pandas')}",
                    LOADS if not notes else FAILS, notes,
                    {"rows": len(df), "per split": by, "coverage.by_split": want, "duplicates": int(dup)}))
    # DuckDB: auto-detect, then join to every split table on its record key
    con = duckdb.connect()
    notes, counts = [], {}
    try:
        sp = duck_path(path)
        cols = con.sql(f"SELECT * FROM read_csv_auto('{sp}', all_varchar=true)").columns
        if list(cols) != SPLITS_COLS:
            notes.append(f"read_csv_auto columns {cols}")
        for t, rel, key in split_tables(pkg):
            tp = duck_path(pkg / rel)
            n_tab = con.sql(f"SELECT count(*) FROM read_csv_auto('{tp}', all_varchar=true)").fetchall()[0][0]
            n_join = con.sql(
                f"SELECT count(*) FROM read_csv_auto('{tp}', all_varchar=true) d JOIN "
                f"read_csv_auto('{sp}', all_varchar=true) s ON s.record_id = d.\"{key}\" AND s.\"table\" = '{t}'"
            ).fetchall()[0][0]
            n_orphan = con.sql(
                f"SELECT count(*) FROM read_csv_auto('{sp}', all_varchar=true) s WHERE s.\"table\" = '{t}' AND "
                f"s.record_id NOT IN (SELECT \"{key}\" FROM read_csv_auto('{tp}', all_varchar=true))").fetchall()[0][0]
            counts[t] = {"table rows": n_tab, "joined": n_join, "splits rows not in table": n_orphan}
            if n_join != n_tab:
                notes.append(f"{t}: {n_join} of {n_tab} records have a split row")
            if n_orphan:
                notes.append(f"{t}: {n_orphan} splits.csv rows name records not in the table")
    except Exception as e:  # noqa: BLE001
        notes.append(f"duckdb: {type(e).__name__}: {str(e)[:200]}")
    finally:
        con.close()
    out.append(item("1 splits.csv", name, "evidence/splits.csv + split tables", f"duckdb {ver('duckdb')}",
                    LOADS if not notes else FAILS, notes, counts))
    return out


# =============================================================== 2. Croissant splits via mlcroissant
def test_croissant(name, pkg: Path):
    """The package's own croissant.json declares the splits (R5-20c, CODE01-B CC-19)."""
    import mlcroissant as mlc
    want = jload(pkg / "quality.json").get("coverage", {}).get("by_split", {})
    notes, counts = [], {}
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            ds = mlc.Dataset(jsonld=str(pkg / "croissant.json"))
            got = {}
            n = 0
            for rec in ds.records("split_assignment"):
                n += 1
                v = rec["split_assignment/split"]
                v = v.decode() if isinstance(v, bytes) else str(v)
                got[v] = got.get(v, 0) + 1
            splits = [r["splits/name"] for r in ds.records("splits")]
        counts = {"records": n, "per split": got, "coverage.by_split": want, "cr:Split values": len(splits)}
        if any(got.get(s, 0) != k for s, k in want.items()):
            notes.append(f"mlcroissant counts {got} differ from coverage.by_split {want}")
    except Exception as e:  # noqa: BLE001
        notes.append(f"mlcroissant: {type(e).__name__}: {str(e)[:300]}")
    return [item("2 Croissant splits", name, "croissant.json: evidence/splits.csv as cr:Split",
                 f"mlcroissant {ver('mlcroissant')}", LOADS if not notes else FAILS, notes, counts)]


# =============================================================== 3. model_bindings.csv, test_events.csv
def test_bindings(name, pkg: Path):
    import duckdb
    import pandas as pd
    out = []
    ev = pkg / "evidence"
    b = pd.read_csv(ev / "model_bindings.csv", dtype=str, keep_default_na=False)
    t = pd.read_csv(ev / "test_events.csv", dtype=str, keep_default_na=False)
    for rel, df, cols, times in (("evidence/model_bindings.csv", b, BINDINGS_COLS,
                                  ["training_started_at", "training_ended_at", "bound_at"]),
                                 ("evidence/test_events.csv", t, TEST_EVENTS_COLS, ["used_at"])):
        notes = []
        missing = [c for c in cols if c not in df.columns]
        if missing:
            notes.append(f"missing spec columns {missing}")
        bad = [f"{c}={v}" for c in times if c in df.columns for v in df[c] if parse_ts(v) is None]
        if bad:
            notes.append(f"time stamps without a real date-time and offset: {bad[:3]}")
        parsed = {c: str(pd.to_datetime(df[c], utc=True).dtype) for c in times if c in df.columns}
        out.append(item("3 bindings and test uses", name, rel, f"pandas {ver('pandas')}",
                        LOADS if not notes else FAILS, notes,
                        {"rows": len(df), "columns": list(df.columns), "pandas to_datetime(utc)": parsed}))
        con = duckdb.connect()
        try:
            r = con.sql(f"SELECT * FROM read_csv_auto('{duck_path(pkg / rel)}')")
            typed = {c: str(ty) for c, ty in zip(r.columns, r.types) if c in times}
            n = con.sql(f"SELECT count(*) FROM read_csv_auto('{duck_path(pkg / rel)}')").fetchall()[0][0]
            ok = n == len(df) and all("TIMESTAMP" in v for v in typed.values())
            out.append(item("3 bindings and test uses", name, rel, f"duckdb {ver('duckdb')}",
                            LOADS if ok else NOTES,
                            [] if ok else [f"read_csv_auto typed the time columns as {typed}"],
                            {"rows": n, "time column types (auto)": typed}))
        finally:
            con.close()
    # order: training ends before binding and before the first acceptance-test use (R6-37, R6-45a)
    notes = []
    ends = [parse_ts(v) for v in b["training_ended_at"]]
    for i, row in b.iterrows():
        if ends[i] and parse_ts(row["bound_at"]) and parse_ts(row["bound_at"]) < ends[i]:
            notes.append(f"{row['model_id']} {row['model_version']}: bound before training ended")
        uses = [parse_ts(u) for u, m, v in zip(t["used_at"], t["model_id"], t["model_version"])
                if m == row["model_id"] and v == row["model_version"]]
        if uses and ends[i] and min(uses) < ends[i]:
            notes.append(f"{row['model_id']} {row['model_version']}: test used before training ended")
    out.append(item("3 bindings and test uses", name, "model_bindings.csv x test_events.csv", f"pandas {ver('pandas')}",
                    LOADS if not notes else FAILS, notes, {"bindings": len(b), "test uses": len(t)}))
    return out


# =============================================================== 4. hitl_log.parquet
def test_hitl(name, pkg: Path):
    path = pkg / "evidence" / "hitl_log.parquet"
    if not path.exists():
        return [item("4 HITL log", name, "evidence/hitl_log.parquet", "-", NOTES, ["no HITL log (not declared)"])]
    import duckdb
    import pandas as pd
    import pyarrow.parquet as pq
    out = []
    t = pq.read_table(path)
    meta = pq.read_metadata(path)
    notes = [f"no column for the {k} ({c})" for k, c in HITL_NEEDS.items() if c not in t.column_names]
    rows = t.to_pylist()
    blank = [r.get("event_id") for r in rows if not r.get("reviewer") or not parse_ts(r.get("decided_at"))]
    if blank:
        notes.append(f"rows without a reviewer or a real time: {blank}")
    out.append(item("4 HITL log", name, "evidence/hitl_log.parquet", f"pyarrow {ver('pyarrow')}",
                    LOADS if not notes else FAILS, notes,
                    {"rows": t.num_rows, "columns": t.column_names, "schema": str(t.schema).replace("\n", "; "),
                     "created_by": meta.created_by}))
    df = pd.read_parquet(path)
    out.append(item("4 HITL log", name, "evidence/hitl_log.parquet", f"pandas {ver('pandas')}",
                    LOADS if len(df) == t.num_rows and list(df.columns) == t.column_names else FAILS, [],
                    {"rows": len(df)}))
    con = duckdb.connect()
    try:
        n = con.sql(f"SELECT count(*) FROM read_parquet('{duck_path(path)}')").fetchall()[0][0]
        changed = con.sql(f"SELECT count(*) FROM read_parquet('{duck_path(path)}') "
                          "WHERE coalesce(human_change, '') <> ''").fetchall()[0][0]
    finally:
        con.close()
    out.append(item("4 HITL log", name, "evidence/hitl_log.parquet", f"duckdb {ver('duckdb')}",
                    LOADS if n == t.num_rows else FAILS, [],
                    {"rows": n, "rows where the human changed something": changed}))
    return out


# =============================================================== 5. recomputed with pandas
def _close(a, b, tol=1e-3):
    return a is not None and b is not None and math.isclose(float(a), float(b), rel_tol=tol, abs_tol=tol)


def test_recompute(name, pkg: Path):
    import pandas as pd
    out = []
    so = pd.read_csv(pkg / "evidence" / "splits.csv", dtype=str, keep_default_na=False)
    frames = {}
    for t, rel, key in split_tables(pkg):
        df = pd.read_csv(pkg / rel, dtype=str, keep_default_na=False)
        m = so[so["table"] == t][["record_id", "split"]]
        frames[t] = df.merge(m, left_on=key, right_on="record_id", how="left")
    # (a) z-score columns fitted on train (R6-35)
    pre = jload(pkg / "evidence" / "preprocessing.json")
    notes, counts = [], {}
    for st in pre.get("steps", []):
        if st.get("kind") != "normalisation":
            continue
        for f in st.get("fields", []):
            t, c = f.split(".", 1)
            tr = pd.to_numeric(frames[t].loc[frames[t]["split"] == "train", c])
            mean, sd = tr.mean(), tr.std(ddof=0)
            counts[f] = {"train mean": round(mean, 6), "train SD": round(sd, 6)}
            if not (_close(mean, 0, 1e-3) and _close(sd, 1, 1e-3)):
                notes.append(f"{f}: on train mean {mean:.4f}, SD {sd:.4f}; a train-fitted z-score gives 0 and 1")
    out.append(item("5 recomputed", name, "preprocessing.json normalisation", f"pandas {ver('pandas')}",
                    LOADS if not notes and counts else NOTES if not notes else FAILS,
                    notes or ([] if counts else ["no normalisation step"]), counts))
    # (b) monitoring baseline (R6-36)
    mb = jload(pkg / "evidence" / "monitoring_baseline.json")
    use = mb.get("computed_from_splits", ["train"])
    notes, n_ok = [], 0
    for ft in mb.get("features", []):
        t, c = ft["field"].split(".", 1)
        x = pd.to_numeric(frames[t].loc[frames[t]["split"].isin(use), c])
        dist = ft["distribution"]
        mine = {"n": len(x), "mean": x.mean(), "sd": x.std(ddof=0), "min": x.min(), "max": x.max()}
        edges = dist["bins"]
        hist = [int(((x >= lo) & ((x < hi) if i < len(edges) - 2 else (x <= hi))).sum())
                for i, (lo, hi) in enumerate(zip(edges, edges[1:]))]
        diffs = [k for k, v in mine.items() if not _close(v, dist.get(k))]
        if hist != dist.get("counts"):
            diffs.append(f"counts {hist} vs {dist.get('counts')}")
        if diffs:
            notes.append(f"{ft['feature']}: {', '.join(map(str, diffs))} differ")
        else:
            n_ok += 1
    out.append(item("5 recomputed", name, "monitoring_baseline.json", f"pandas {ver('pandas')}",
                    LOADS if not notes else FAILS, notes,
                    {"features": len(mb.get("features", [])), "match n/mean/SD/min/max/histogram": n_ok}))
    # (c) subgroup coverage (R6-30)
    cov = jload(pkg / "quality.json").get("coverage", {})
    notes, n = [], 0
    for t, df in frames.items():
        cols = subgroup_cols(pkg, t)
        for row in cov.get("by_subgroup", []):
            col = cols.get(row["subgroup"])
            if col is None:
                continue
            n += 1
            mine = int(((df[col] == str(row["value"])) & (df["split"] == row["split"])).sum())
            if mine != row["n"]:
                notes.append(f"{row['subgroup']}={row['value']} {row['split']}: pandas {mine}, quality.json {row['n']}")
    out.append(item("5 recomputed", name, "quality.json coverage.by_subgroup", f"pandas {ver('pandas')}",
                    LOADS if not notes and n else FAILS, notes, {"subgroup cells compared": n}))
    out += leak_rows(name, pkg, frames)
    return out


def leak_rows(name, pkg, frames=None):
    """Test rows whose baseline input features equal (as written in the CSV) a train row's."""
    import pandas as pd
    if frames is None:
        so = pd.read_csv(pkg / "evidence" / "splits.csv", dtype=str, keep_default_na=False)
        frames = {}
        for t, rel, key in split_tables(pkg):
            df = pd.read_csv(pkg / rel, dtype=str, keep_default_na=False)
            frames[t] = df.merge(so[so["table"] == t][["record_id", "split"]], left_on=key, right_on="record_id")
    feats = {}
    for ft in jload(pkg / "evidence" / "monitoring_baseline.json").get("features", []):
        t, c = ft["field"].split(".", 1)
        feats.setdefault(t, []).append(c)
    same = 0
    for t, cols in feats.items():
        df = frames[t]
        tr = df[df["split"] == "train"][cols].drop_duplicates()
        te = df[df["split"] == "test"][cols]
        same += len(te.merge(tr, on=cols, how="inner"))
    return [item("5 recomputed", name, "test rows equal to a train row (input features)", f"pandas {ver('pandas')}",
                 LOADS, [], {"test rows with the features of a train row": same,
                             "features": sum(len(v) for v in feats.values())})]


# =============================================================== 6. jsonschema on the JSON evidence
def test_jsonschema(name, pkg: Path):
    import jsonschema
    from referencing import Registry, Resource
    reg = Registry()
    for p in SCHEMAS.glob("*.json"):
        s = jload(p)
        if "$id" in s:
            reg = reg.with_resource(s["$id"], Resource.from_contents(s))
    out = []
    for f in ("intended_use", "split", "labels", "preprocessing", "monitoring_baseline"):
        p = pkg / "evidence" / f"{f}.json"
        if not p.exists():
            continue
        doc = jload(p)
        schema = jload(SCHEMAS / f"{f}.schema.json")
        v = jsonschema.Draft202012Validator(schema, registry=reg, format_checker=jsonschema.FormatChecker())
        errs = sorted(v.iter_errors(doc), key=lambda e: list(e.path))
        out.append(item("6 JSON evidence", name, f"evidence/{f}.json", f"jsonschema {ver('jsonschema')}",
                        LOADS if not errs else FAILS,
                        [f"{'/'.join(map(str, e.path))}: {e.message[:160]}" for e in errs[:5]], {"errors": len(errs)}))
    return out


# =============================================================== run + report
def run_level3():
    res = []
    for name, pkg in PACKAGES.items():
        for fn in (test_splits, test_croissant, test_bindings, test_hitl, test_recompute, test_jsonschema):
            res += fn(name, pkg)
    res += leak_rows(*LEAK_FIXTURE)
    return res


def write_md(md: Path, res, vers):
    L = ["", "---", "", "# P39 outside tools test, Level 3 files", "",
         "Generated by `scripts/interop_l3.py`, offline. Each Level 3 file is read by an outside tool directly (no "
         "LUSMID code), and the tool's own numbers are compared with the package's claims. Result: **loads** (read as "
         "the spec intends, numbers agree), **loads with notes** (read, with gaps listed), **fails** (rejected, read "
         "wrongly, or the numbers disagree). Packages: the fictional tablet plant example (gmp_record, Level 3 "
         "claimed) and the good_full conformance fixture (research); the P3-LEAK-01 fixture for the leak count only. "
         "Airmid claims Level 2 and has no Level 3 files.", "",
         "Tool versions: " + ", ".join(f"{k} {v}" for k, v in vers.items()), "",
         "| # | Test | Package | File | Tool | Result | Main point |", "|---|---|---|---|---|---|---|"]
    for i, r in enumerate(res, 1):
        main = r["notes"][0] if r["notes"] else "; ".join(f"{k} = {v}" for k, v in r["counts"].items()
                                                         if not isinstance(v, (dict, list)) and k != "schema")
        L.append(f"| {i} | {r['test']} | {r['package']} | {r['file']} | {r['tool']} | {r['result']} | "
                 f"{main.replace('|', '/')[:220]} |")
    L += ["", "## Details", ""]
    for i, r in enumerate(res, 1):
        L.append(f"**{i}. {r['test']}, {r['package']}, `{r['file']}`** ({r['tool']}): {r['result']}")
        if r["counts"]:
            L.append("- counts: " + "; ".join(f"{k} = {v}" for k, v in r["counts"].items()))
        for n in r["notes"]:
            L.append(f"- note: {n}")
        L.append("")
    L += ["## Not tested", "",
          "- Image perceptual hashes (P3-LEAK-01 for image tables): owner choice 9 Dec, reported not-run, no imaging "
          "library downloaded. Neither package has an image table.",
          "- A model run: LUSMID records model bindings and test uses; no model is trained or scored here.", ""]
    with md.open("a", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")


def run(out_dir: Path, rerun_earlier=True):
    out_dir.mkdir(parents=True, exist_ok=True)
    earlier = L2.run(out_dir) if rerun_earlier else None  # rewrites INTEROP_RESULTS.md: Stage 1, then Level 2
    res = run_level3()
    vers = {d: ver(d) for d in ("pandas", "duckdb", "pyarrow", "mlcroissant", "jsonschema")}
    write_md(out_dir / "INTEROP_RESULTS.md", res, vers)
    jp = out_dir / "interop_results.json"
    data = jload(jp) if jp.exists() else {}
    data["level3"] = {"versions": vers, "results": res}
    jp.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
    return res, earlier


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "build"))
    a = ap.parse_args(argv)
    res, earlier = run(Path(a.out))
    for r in res:
        print(f"{r['test']:26} {r['package']:26} {r['file'][:44]:44} {r['result']}"
              + (f"  <- {r['notes'][0][:90]}" if r["notes"] else ""))
    if earlier:
        l2, _, cells = earlier
        print("Level 2 rerun:", {k: sum(1 for r in l2 if r["result"] == k) for k in (LOADS, NOTES, FAILS, L2.SKIP)})
    return 0


if __name__ == "__main__":
    sys.exit(main())
