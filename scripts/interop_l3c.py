"""P48 outside tools test, Level 3+C (module C): do common outside tools read the module C files the way the spec
intends, and do their own numbers agree with what the self-check reports?

No LUSMID code is used to read or check the files: each part uses the outside tool directly (pandas, DuckDB,
pyarrow, jsonschema, Frictionless, hashlib). Packages: the good package set of conformance/level3c (development
package + sealed test package, in-house model), its outside-supplier variant, and the eleven broken copies.

1. evidence/predictions.parquet (R6-47; sealed test package): pyarrow (schema, types, nulls, file metadata), pandas
   and DuckDB read it; the spec columns are present; DuckDB joins it to the sealed splits.csv: every test record has
   one prediction row and no row names another record; attribution_ref is listed in refs.json; the decision
   follows the threshold.
2. evidence/test_usage_log.csv (R6-45; authoritative copy in the sealed package, byte-identical copy in the
   development package): pandas and DuckDB; header against the spec list; every used_at parses with its offset;
   chronological; one row per run_ref; hashlib compares the two copies; DuckDB reconciles the log with the loader's
   evidence/test_events.csv (EXCEPT ALL in both directions); every model (model_id, model_version pair) of the
   predictions is in the log (CODE01-B CC-25).
3. Separation in the custody run (R6-43; CODE01-B CC-21: the development package carries no test manifest): the
   feature hashes are recomputed with pandas + hashlib from the sealed test rows by the published rule
   (spec_issues_P34.md P34-1: numbers to 6 significant digits, repr, compact JSON array, sha256) and from the
   development rows, and compared; no development row has the hash of a sealed test row; DuckDB finds no test
   record ID in the development data, and no test record ID appears in the development descriptor.
4. The module C JSON files (set, custody, test_plan_ref, change_triggers, retention, supplier_evidence and
   intended_use with model_supplier): the `jsonschema` library (Draft 2020-12) validates each against its published
   LUSMID schema.
5. Bindings recomputed with hashlib: the custody ID lists against their access_log pointers' sha256 (P42-6); the
   configuration hashes of change_triggers.json against the files (R6-49); the sealed hash (P42-2: the canonical
   hash of the sealed descriptor without the test-run outputs, R5-08) recomputed and compared with set.json and
   test_plan_ref.json; split.json identical in both members and in set.json (R6-43).
6. Frictionless validates each member package as a whole and reads the module C CSV and Parquet files as resources.
7. The broken copies: for each P3C check an outside recomputation of its rule finds nothing in the good set and
   finds the broken rule in that check's fixture, so the outside count agrees with the check's failure.

Offline. Output: build/INTEROP_RESULTS_L3C.md and build/interop_results_l3c.json (new files; the Stage 1-3 results
in build/INTEROP_RESULTS.md and build/interop_results.json are not touched).

    .venv/Scripts/python scripts/interop_l3c.py [--out build]
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import interop_check as IC  # noqa: E402  (outside-tool helper only: frictionless_validate())
import interop_l2 as L2  # noqa: E402  (outside-tool helpers only: item(), ver(), sha256_file())

FX = ROOT / "conformance" / "level3c" / "fixtures"
GOOD = {"good (conformance)": FX / "good", "good_supplier (conformance)": FX / "good_supplier"}
CHECKS = ["P3C-SEP-01", "P3C-CUS-01", "P3C-IND-01", "P3C-LOG-01", "P3C-TPL-01", "P3C-TPL-02", "P3C-PRD-01",
          "P3C-DEV-01", "P3C-CHG-01", "P3C-RET-01", "P3C-SUP-01"]
SCHEMAS = ROOT / "src" / "lusmid" / "data" / "schemas"
LOADS, NOTES, FAILS = L2.LOADS, L2.NOTES, L2.FAILS
item, ver = L2.item, L2.ver

# Column lists named by the spec (R6-45, R6-47)
USAGE_COLS = ["used_at", "purpose", "model_id", "model_version", "user_id", "run_ref"]
PRED_COLS = ["record_id", "model_id", "model_version", "prediction", "confidence", "threshold", "decision",
             "attribution_ref"]
TEST_RUN_OUTPUTS = ("evidence/test_usage_log.csv", "evidence/predictions.parquet")  # left out of the sealed hash
LOG, PRED = TEST_RUN_OUTPUTS
MANIFEST = "evidence/test_manifest_hashes.csv"  # the development package must not carry it (CODE01-B CC-21)


def jload(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def duck_path(p: Path) -> str:
    return str(p).replace("\\", "/")


def parse_ts(v):
    try:
        t = dt.datetime.fromisoformat(str(v))
    except ValueError:
        return None
    return t if t.tzinfo else None


def refs(pkg: Path):
    return {r["ref_id"]: r for r in jload(pkg / "evidence" / "refs.json").get("refs", [])}


def split_table(pkg: Path):
    """(table name, path, key column) of the one split table split.json names (the fixtures have one)."""
    d, sp = jload(pkg / "datapackage.json"), jload(pkg / "evidence" / "split.json")
    r = next(r for r in d["resources"] if r.get("name") in sp.get("tables", []))
    pk = r["schema"]["primaryKey"]
    return r["name"], r["path"], pk[0] if isinstance(pk, list) else pk


def test_ids(test: Path):
    import pandas as pd
    so = pd.read_csv(test / "evidence" / "splits.csv", dtype=str, keep_default_na=False)
    return set(so.loc[so["split"] == "test", "record_id"])


# =============================================================== rules recomputed by outside code (used in 1-7)
def norm(value: str, numeric: bool) -> str:
    """The published normalisation of one feature value (spec_issues_P34.md P34-1), for CSV text: numbers rounded
    to 6 significant digits then Python repr (1 == 1.0, -0.0 -> 0.0); other text trimmed and case-folded."""
    if value == "":
        return ""
    if numeric:
        try:
            x = float(f"{float(value.strip()):.6g}")
            return repr(0.0 if x == 0 else x)
        except ValueError:
            pass
    return value.strip().casefold()


def feature_hashes(pkg: Path, only_split=None):
    """{record_id: hash} of the split table's rows (all, or those in `only_split` per the package's splits.csv)."""
    import pandas as pd
    name, rel, key = split_table(pkg)
    feats = jload(pkg / "evidence" / "intended_use.json")["input_features"]
    fields = {f["name"]: f for f in next(r for r in jload(pkg / "datapackage.json")["resources"]
                                         if r["name"] == name)["schema"]["fields"]}
    df = pd.read_csv(pkg / rel, dtype=str, keep_default_na=False)
    if only_split:
        so = pd.read_csv(pkg / "evidence" / "splits.csv", dtype=str, keep_default_na=False)
        df = df[df[key].isin(set(so.loc[so["split"] == only_split, "record_id"]))]
    out = {}
    for _, row in df.iterrows():
        parts = [norm(row[f], fields[f]["type"] in ("number", "integer")) for f in feats]
        text = json.dumps(parts, ensure_ascii=False, separators=(",", ":"))
        out[row[key]] = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return out


def jcs(obj) -> bytes:
    """JSON in sorted-key, compact form. Equals RFC 8785 for these descriptors (ASCII keys, integers, no
    exponent-form floats); no RFC 8785 library is installed, so this is the outside tool's approximation."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def sealed_hash(test: Path):
    """P42-2: canonical hash (R5-08: no lusmid.package_hash, no bytes/hash of view resources) of the sealed
    descriptor without the test-run output resources."""
    d = jload(test / "datapackage.json")
    d.get("lusmid", {}).pop("package_hash", None)
    res = []
    for r in d.get("resources", []):
        if r.get("path") in TEST_RUN_OUTPUTS:
            continue
        if r.get("lusmid:role") == "view":
            r.pop("bytes", None)
            r.pop("hash", None)
        res.append(r)
    d["resources"] = res
    return hashlib.sha256(jcs(d)).hexdigest()


def schema_errors(path: Path, schema_name: str):
    import jsonschema
    from referencing import Registry, Resource
    reg = Registry()
    for p in SCHEMAS.glob("*.json"):
        s = jload(p)
        if "$id" in s:
            reg = reg.with_resource(s["$id"], Resource.from_contents(s))
    v = jsonschema.Draft202012Validator(jload(SCHEMAS / schema_name), registry=reg,
                                        format_checker=jsonschema.FormatChecker())
    return [f"{'/'.join(map(str, e.path)) or '$'}: {e.message[:160]}"
            for e in sorted(v.iter_errors(jload(path)), key=lambda e: list(e.path))]


# One function per P3C rule: problems found by outside code in a set folder (dev/, test/). Used on the good sets
# (sections 1-5, expect none) and on the broken copies (section 7, expect the broken rule).
def r_sep(s: Path):
    import duckdb
    dev, test = s / "dev", s / "test"
    import pandas as pd
    rec = set(feature_hashes(test, "test").values())
    out = []
    if (dev / MANIFEST).exists():
        out.append(f"the development package carries {MANIFEST}")
    if not rec:
        out.append("no feature hash recomputed from the sealed test rows")
    shared = set(feature_hashes(dev).values()) & rec
    if shared:
        out.append(f"{len(shared)} development rows have the feature hash of a sealed test row")
    _, rel, key = split_table(dev)
    con = duckdb.connect()
    try:
        ids = sorted(test_ids(test))
        n = con.sql(f"SELECT count(*) FROM read_csv('{duck_path(dev / rel)}', all_varchar=true) "
                    f"WHERE \"{key}\" IN ({', '.join(repr(i) for i in ids)})").fetchall()[0][0]
    finally:
        con.close()
    if n:
        out.append(f"{n} test record IDs in the development data")
    text = (dev / "datapackage.json").read_text(encoding="utf-8").lower()
    named = [i for i in ids if i.lower() in text]
    if named:
        out.append(f"{len(named)} test record IDs in the development descriptor")
    return out


def r_cus(s: Path):
    c, prov = jload(s / "dev" / "evidence" / "custody.json"), jload(s / "dev" / "provenance.json")
    systems = {a["id"] for act in prov.get("activities", []) for a in act.get("agents", []) if a.get("kind") == "system"}
    att = c.get("no_copies_attestation", {})
    out = [f"attested_by {att.get('attested_by')!r} is a system agent of provenance.json"] \
        if att.get("attested_by") in systems else []
    if parse_ts(att.get("attested_at")) is None:
        out.append("attested_at is not a date-time with offset")
    r = refs(s / "dev")
    out += [f"{k} pointer {c[k]['ref_id']} not in refs.json" for k in ("acl", "access_log", "change_log", "master")
            if c.get(k, {}).get("ref_id") not in r]
    return out


def r_ind(s: Path):
    c, r = jload(s / "dev" / "evidence" / "custody.json"), refs(s / "dev")
    out = []
    for k in ("test_access_ids", "development_ids"):
        ids = c[k]["ids"]
        p = r.get(c[k]["export_ref"], {})
        h = hashlib.sha256("".join(f"{i}\n" for i in ids).encode("utf-8")).hexdigest()
        if p.get("kind") != "access_log" or p.get("sha256") != h:
            out.append(f"{k}: the list's sha256 {h[:12]}... is not the access_log pointer's "
                       f"{str(p.get('sha256'))[:12]}...")
    both = set(c["test_access_ids"]["ids"]) & set(c["development_ids"]["ids"])
    covered = {o.get("id") for o in c.get("overlaps", [])}
    if both - covered:
        out.append(f"{len(both - covered)} IDs in both lists without an overlap entry")
    return out


def r_log(s: Path):
    import duckdb
    import pandas as pd
    dev, test = s / "dev", s / "test"
    out = []
    if L2.sha256_file(dev / LOG) != L2.sha256_file(test / LOG):
        out.append("the development copy of the usage log differs from the authoritative export")
    log = pd.read_csv(test / LOG, dtype=str, keep_default_na=False)
    ts = [parse_ts(v) for v in log["used_at"]]
    if any(t is None for t in ts):
        out.append("used_at without a date-time and offset")
    elif ts != sorted(ts):
        out.append("not chronological")
    if log["run_ref"].duplicated().any() or (log["run_ref"] == "").any():
        out.append("run_ref empty or repeated")
    con = duckdb.connect()
    try:
        q = ("SELECT CAST(used_at AS TIMESTAMPTZ) AS t, model_id, model_version, purpose "
             "FROM read_csv('{}', all_varchar=true, header=true)")
        lq, eq = q.format(duck_path(test / LOG)), q.format(duck_path(dev / "evidence" / "test_events.csv"))
        a = con.sql(f"SELECT count(*) FROM ({lq} EXCEPT ALL {eq})").fetchall()[0][0]
        b = con.sql(f"SELECT count(*) FROM ({eq} EXCEPT ALL {lq})").fetchall()[0][0]
    finally:
        con.close()
    if a:
        out.append(f"{a} log rows without a loader event")
    if b:
        out.append(f"{b} loader events without a log row")
    pairs = set(zip(log["model_id"], log["model_version"]))
    pred = pd.read_parquet(test / PRED)
    pp = set(zip(pred["model_id"], pred["model_version"])) if "model_id" in pred.columns else set()
    if "model_id" not in pred.columns:
        out.append("predictions.parquet has no model_id column")
    if pp - pairs:
        out.append(f"models {sorted(pp - pairs)} of the predictions not in the log")
    return out


def r_tpl01(s: Path):
    plan = jload(s / "dev" / "evidence" / "test_plan_ref.json")
    h = sealed_hash(s / "test")
    return [] if plan["sealed_test_package_hash"] == h else \
        [f"the plan binds {plan['sealed_test_package_hash'][:12]}..., the sealed hash recomputed is {h[:12]}..."]


def r_tpl02(s: Path):
    plan, iu, r = (jload(s / "dev" / "evidence" / f) for f in ("test_plan_ref.json", "intended_use.json", "refs.json"))
    have = {c["subgroup"] for c in plan.get("acceptance_criteria", [])}
    out = [f"subgroup {g['id']!r} has no acceptance criterion" for g in iu.get("subgroups", []) if g["id"] not in have]
    import pandas as pd
    first = min(parse_ts(v) for v in pd.read_csv(s / "dev" / LOG, dtype=str)["used_at"])
    if not parse_ts(plan["approved_at"]) < first:
        out.append("the plan was approved after the first use")
    b = plan.get("baseline", {})
    if not ((b.get("performance") and b.get("data_ref")) or (b.get("not_applicable") and b.get("justification_ref"))):
        out.append("no baseline and no justified n/a")
    return out


def r_prd(s: Path):
    import duckdb
    test = s / "test"
    con = duckdb.connect()
    try:
        p, sp = duck_path(test / PRED), duck_path(test / "evidence" / "splits.csv")
        missing = con.sql(f"SELECT count(*) FROM read_csv('{sp}', all_varchar=true) s WHERE s.split = 'test' AND "
                          f"s.record_id NOT IN (SELECT record_id FROM read_parquet('{p}'))").fetchall()[0][0]
        extra = con.sql(f"SELECT count(*) FROM read_parquet('{p}') WHERE record_id NOT IN (SELECT record_id FROM "
                        f"read_csv('{sp}', all_varchar=true) WHERE split = 'test')").fetchall()[0][0]
        nulls = con.sql(f"SELECT count(*) FROM read_parquet('{p}') WHERE decision <> 'unused' AND (confidence IS NULL "
                        f"OR threshold IS NULL OR decision IS NULL OR attribution_ref IS NULL)").fetchall()[0][0]
    finally:
        con.close()
    out = [f"{n} {what}" for n, what in ((missing, "test records without a prediction row"),
                                         (extra, "prediction rows for records that are not test records"),
                                         (nulls, "prediction rows lacking confidence, threshold, decision or "
                                                 "attribution_ref")) if n]
    import pandas as pd
    unlisted = set(pd.read_parquet(test / PRED)["attribution_ref"].dropna()) - set(refs(s / "dev"))
    if unlisted:
        out.append(f"attribution_ref not in refs.json: {sorted(unlisted)}")
    return out


def r_dev(s: Path):
    import pandas as pd
    log = pd.read_csv(s / "test" / LOG, dtype=str, keep_default_na=False)
    pr = pd.read_parquet(s / "test" / PRED)
    r = refs(s / "dev")
    out = [f"run {x} failed without a deviation pointer" for x, o, d in zip(log["run_ref"], log["outcome"],
                                                                         log["deviation_ref"]) if o == "fail" and not d]
    out += [f"deviation_ref {d} is not a deviation pointer" for d in log["deviation_ref"]
            if d and r.get(d, {}).get("kind") != "deviation"]
    if "justification_ref" in pr.columns:
        out += [f"unused record {i} without a justification" for i, dcs, j in
                zip(pr["record_id"], pr["decision"], pr["justification_ref"]) if dcs == "unused" and not j]
    return out


def r_chg(s: Path):
    dev = s / "dev"
    ct = jload(dev / "evidence" / "change_triggers.json")
    out = [] if ct.get("triggers") else ["no triggers"]
    r = refs(dev)
    out += [f"trigger {t['id']} procedure {t['procedure_ref']} is not an SOP pointer" for t in ct.get("triggers", [])
            if r.get(t["procedure_ref"], {}).get("kind") != "sop"]
    for k in ("preprocessing", "dataset"):
        e = ct["configuration_hashes"][k]
        if L2.sha256_file(dev / e["path"]) != e["sha256"]:
            out.append(f"{k}: recorded {e['sha256'][:12]}..., file {L2.sha256_file(dev / e['path'])[:12]}...")
    m = ct["configuration_hashes"]["model"]
    if not any(p.get("sha256") == m["sha256"] for p in r.values()):
        out.append("no pointer carries the model sha256")
    return out


def r_ret(s: Path):
    dev = s / "dev"
    ref_day = dt.date.fromisoformat(jload(dev / "datapackage.json")["lusmid"]["created_at"][:10])
    out = []
    entries = [e for e in jload(dev / "evidence" / "retention.json").get("entries", [])
               if e.get("retention_class") == "ai_test_evidence"]
    if not entries:
        out.append("no ai_test_evidence entry")
    for e in entries:
        if e.get("read_only") is not True:
            out.append("read_only is not true")
        due = dt.date.fromisoformat(e["last_restore_test"]) + dt.timedelta(days=e.get("restore_test_interval_days", 0))
        if due < ref_day:
            out.append(f"restore test overdue: due {due}, package date {ref_day}")
    c = jload(dev / "evidence" / "custody.json")
    out += [f"custody {k} has no retain_until" for k in ("acl", "access_log", "change_log")
            if not c.get(k, {}).get("retain_until")]
    return out


def r_sup(s: Path):
    dev = s / "dev"
    ms = jload(dev / "evidence" / "intended_use.json").get("model_supplier", {})
    if ms.get("regulated_user") is True:
        return []  # in-house model: R6-50 does not apply
    p = dev / "evidence" / "supplier_evidence.json"
    if not p.exists():
        return ["no supplier_evidence.json for an outside supplier"]
    out = schema_errors(p, "supplier_evidence.schema.json")
    r = refs(dev)
    se = jload(p)
    out += [f"{k} {se[k]} not in refs.json" for k in se if k.endswith("_ref") and se[k] not in r]
    return out


RULES = {"P3C-SEP-01": r_sep, "P3C-CUS-01": r_cus, "P3C-IND-01": r_ind, "P3C-LOG-01": r_log,
         "P3C-TPL-01": r_tpl01, "P3C-TPL-02": r_tpl02, "P3C-PRD-01": r_prd, "P3C-DEV-01": r_dev,
         "P3C-CHG-01": r_chg, "P3C-RET-01": r_ret, "P3C-SUP-01": r_sup}
RULE_TOOLS = {"P3C-SEP-01": "pandas + hashlib + duckdb", "P3C-LOG-01": "pandas + duckdb + hashlib",
              "P3C-PRD-01": "duckdb + pandas", "P3C-SUP-01": "jsonschema", "P3C-TPL-01": "hashlib (JCS approx.)",
              "P3C-IND-01": "hashlib", "P3C-CHG-01": "hashlib", "P3C-DEV-01": "pandas", "P3C-TPL-02": "pandas"}


# =============================================================== 1. predictions.parquet
def test_predictions(name, s: Path):
    import duckdb
    import pandas as pd
    import pyarrow.parquet as pq
    path = s / "test" / PRED
    out = []
    t, meta = pq.read_table(path), pq.read_metadata(path)
    types = {f.name: str(f.type) for f in t.schema}
    notes = [f"missing spec column {c}" for c in PRED_COLS if c not in t.column_names]
    notes += [f"{c} is {types.get(c)}, not a floating-point number" for c in ("prediction", "confidence", "threshold")
              if not str(types.get(c, "")).startswith("double")]
    nulls = {c: t.column(c).null_count for c in PRED_COLS if c in t.column_names}
    out.append(item("1 predictions", name, "evidence/predictions.parquet (sealed)", f"pyarrow {ver('pyarrow')}",
                    LOADS if not notes else FAILS, notes,
                    {"rows": t.num_rows, "columns": t.column_names, "types": types, "nulls": nulls,
                     "created_by": meta.created_by, "compression": meta.row_group(0).column(0).compression}))
    df = pd.read_parquet(path)
    dec = df["decision"].value_counts().to_dict()
    decided = df[~df["decision"].isin(["undecided", "unused"])]
    follows = int(((decided["prediction"] >= decided["threshold"]) ==
                   (decided["decision"] == "run_dissolution_test")).sum())
    notes = [] if follows == len(decided) else [f"{len(decided) - follows} decisions do not follow the threshold"]
    out.append(item("1 predictions", name, "evidence/predictions.parquet (sealed)", f"pandas {ver('pandas')}",
                    LOADS if not notes and len(df) == t.num_rows else FAILS, notes,
                    {"rows": len(df), "decision counts": dec, "decided rows following the threshold": follows,
                     "decided rows": len(decided)}))
    con = duckdb.connect()
    try:
        n = con.sql(f"SELECT count(*) FROM read_parquet('{duck_path(path)}')").fetchall()[0][0]
        dtypes = {c: str(ty) for c, ty in zip(*[con.sql(f"SELECT * FROM read_parquet('{duck_path(path)}')").columns,
                                                 con.sql(f"SELECT * FROM read_parquet('{duck_path(path)}')").types])}
    finally:
        con.close()
    probs = r_prd(s)
    out.append(item("1 predictions", name, "predictions.parquet x sealed splits.csv (test rows)",
                    f"duckdb {ver('duckdb')}", LOADS if not probs and n == t.num_rows else FAILS, probs,
                    {"rows": n, "test records": len(test_ids(s / "test")), "types": dtypes}))
    return out


# =============================================================== 2. test_usage_log.csv
def test_usage(name, s: Path):
    import duckdb
    import pandas as pd
    out = []
    for member in ("test", "dev"):
        path = s / member / LOG
        df = pd.read_csv(path, dtype=str, keep_default_na=False)
        notes = [] if list(df.columns[:6]) == USAGE_COLS else [f"header {list(df.columns)} does not start with "
                                                               f"{USAGE_COLS}"]
        bad = [v for v in df["used_at"] if parse_ts(v) is None]
        if bad:
            notes.append(f"used_at without a date-time and offset: {bad[:3]}")
        label = "authoritative, sealed" if member == "test" else "copy, development"
        out.append(item("2 usage log", name, f"evidence/test_usage_log.csv ({label})", f"pandas {ver('pandas')}",
                        LOADS if not notes else FAILS, notes,
                        {"rows": len(df), "columns": list(df.columns),
                         "pandas to_datetime(utc)": str(pd.to_datetime(df["used_at"], utc=True).dtype),
                         "outcome values": sorted(set(df.get("outcome", [])))}))
        con = duckdb.connect()
        try:
            r = con.sql(f"SELECT * FROM read_csv_auto('{duck_path(path)}')")
            typed = {c: str(ty) for c, ty in zip(r.columns, r.types)}
        finally:
            con.close()
        ok = "TIMESTAMP" in typed.get("used_at", "")
        out.append(item("2 usage log", name, f"evidence/test_usage_log.csv ({label})", f"duckdb {ver('duckdb')}",
                        LOADS if ok else NOTES, [] if ok else [f"read_csv_auto typed used_at as {typed.get('used_at')}"],
                        {"column types (auto)": typed}))
    probs = r_log(s)
    out.append(item("2 usage log", name, "log copies (hashlib) + log x test_events.csv (EXCEPT ALL) + versions",
                    f"duckdb {ver('duckdb')} + pandas + hashlib", LOADS if not probs else FAILS, probs,
                    {"copies byte-identical": L2.sha256_file(s / "dev" / LOG) == L2.sha256_file(s / "test" / LOG),
                     "problems": len(probs)}))
    return out


# =============================================================== 3. separation (custody run)
def test_manifest(name, s: Path):
    """CODE01-B CC-21: no test manifest in the development package; the feature hashes of the sealed test rows are
    recomputed by outside code and compared with the development rows."""
    probs = r_sep(s)
    rec = feature_hashes(s / "test", "test")
    dev = feature_hashes(s / "dev")
    return [item("3 separation", name, "development rows vs hashes recomputed from the sealed test rows (P34-1)",
                 "pandas + hashlib + duckdb", LOADS if not probs else FAILS, probs,
                 {"sealed test rows": len(rec), "development rows": len(dev),
                  "development rows with a sealed test-row hash": len(set(dev.values()) & set(rec.values())),
                  "test manifest in the development package": (s / "dev" / MANIFEST).exists()})]


# =============================================================== 4. JSON files against their schemas
JSON_FILES = [("dev", "set.json", "set.schema.json"), ("dev", "custody.json", "custody.schema.json"),
              ("dev", "test_plan_ref.json", "test_plan_ref.schema.json"),
              ("dev", "change_triggers.json", "change_triggers.schema.json"),
              ("dev", "retention.json", "retention.schema.json"),
              ("dev", "supplier_evidence.json", "supplier_evidence.schema.json"),
              ("dev", "intended_use.json", "intended_use.schema.json"),
              ("test", "intended_use.json", "intended_use.schema.json")]


def test_jsonschema(name, s: Path):
    out = []
    for member, f, schema in JSON_FILES:
        p = s / member / "evidence" / f
        if not p.exists():
            continue
        errs = schema_errors(p, schema)
        out.append(item("4 JSON evidence", name, f"evidence/{f} ({member})", f"jsonschema {ver('jsonschema')}",
                        LOADS if not errs else FAILS, errs[:5], {"errors": len(errs)}))
    return out


# =============================================================== 5. bindings recomputed with hashlib
def test_bindings(name, s: Path):
    dev, test = s / "dev", s / "test"
    out = []
    probs = r_ind(s)
    out.append(item("5 bindings", name, "custody.json ID lists vs access_log pointers (P42-6)",
                    "hashlib", LOADS if not probs else FAILS, probs, {"lists": 2}))
    probs = r_chg(s)
    out.append(item("5 bindings", name, "change_triggers.json configuration hashes vs files (R6-49)",
                    "hashlib", LOADS if not probs else FAILS, probs,
                    {"triggers": len(jload(dev / "evidence" / "change_triggers.json")["triggers"])}))
    h = sealed_hash(test)
    st = jload(dev / "evidence" / "set.json")
    plan = jload(dev / "evidence" / "test_plan_ref.json")
    notes = [f"{what} {v[:12]}... differs from the recomputed sealed hash {h[:12]}..."
             for what, v in (("set.json", st["sealed_test_package"]["canonical_hash"]),
                             ("test_plan_ref.json", plan["sealed_test_package_hash"])) if v != h]
    out.append(item("5 bindings", name, "sealed hash recomputed (P42-2) vs set.json and test_plan_ref.json",
                    "hashlib + json (RFC 8785 approximated)", LOADS if not notes else FAILS, notes,
                    {"recomputed": h[:16] + "...", "resources left out": list(TEST_RUN_OUTPUTS)}))
    a, b = L2.sha256_file(dev / "evidence" / "split.json"), L2.sha256_file(test / "evidence" / "split.json")
    notes = [] if a == b == st["split_json_sha256"] else ["split.json differs between the members or set.json"]
    out.append(item("5 bindings", name, "split.json sha256 in both members and set.json (R6-43)", "hashlib",
                    LOADS if not notes else FAILS, notes, {"sha256": a[:16] + "..."}))
    return out


# =============================================================== 6. Frictionless
def test_frictionless(name, s: Path):
    from frictionless import Resource
    out = []
    for member in ("dev", "test"):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            r = IC.frictionless_validate(s / member)
        out.append(item("6 Frictionless", name, f"{member}/datapackage.json (whole package)",
                        f"frictionless {ver('frictionless')}", LOADS if r["valid"] and not r.get("tool_limitations")
                        else NOTES if r["valid"] else FAILS,
                        r["errors"][:5] + [f"tool limitation: {m}" for m in r.get("tool_limitations", [])],
                        {"valid": r["valid"]}))
    for member, rel in (("test", LOG), ("dev", LOG), ("test", PRED)):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            try:
                res = Resource(path=rel, basepath=str(s / member))
                rows = res.read_rows()
                cnt = {"rows": len(rows), "fields": [f.name for f in res.schema.fields],
                       "types": {f.name: f.type for f in res.schema.fields}}
                notes = []
            except Exception as e:  # noqa: BLE001
                cnt, notes = {}, [f"frictionless: {type(e).__name__}: {str(e)[:200]}"]
        out.append(item("6 Frictionless", name, f"{rel} ({member}) as a resource", f"frictionless {ver('frictionless')}",
                        LOADS if not notes else FAILS, notes, cnt))
    return out


# =============================================================== 7. broken copies
def test_broken():
    out = []
    for cid in CHECKS:
        fn = RULES[cid]
        base = GOOD["good_supplier (conformance)"] if cid == "P3C-SUP-01" else GOOD["good (conformance)"]
        good, broken = fn(base), fn(FX / cid)
        ok = not good and broken
        out.append(item("7 broken copies", f"{cid} (conformance)", f"outside recomputation of the {cid} rule",
                        RULE_TOOLS.get(cid, "python"), LOADS if ok else FAILS,
                        broken if ok else [f"good set: {good}", f"broken copy: {broken}"],
                        {"good set problems": len(good), "broken copy problems": len(broken)}))
    return out


# =============================================================== run + report
def run_l3c():
    res = []
    for name, s in GOOD.items():
        for fn in (test_predictions, test_usage, test_manifest, test_jsonschema, test_bindings):
            res += fn(name, s)
        # the rules not already recomputed in sections 1-3 and 5 find nothing in the good sets either
        for cid in ("P3C-CUS-01", "P3C-TPL-02", "P3C-DEV-01", "P3C-RET-01", "P3C-SUP-01"):
            probs = RULES[cid](s)
            res.append(item("5 bindings", name, f"outside recomputation of the {cid} rule",
                            RULE_TOOLS.get(cid, "python"), LOADS if not probs else FAILS, probs,
                            {"problems": len(probs)}))
    res += test_frictionless("good (conformance)", GOOD["good (conformance)"])
    res += test_broken()
    return res


def write_md(md: Path, res, vers):
    L = ["# P48 outside tools test, Level 3+C (module C) files", "",
         "Generated by `scripts/interop_l3c.py`, offline. Each module C file is read by an outside tool directly (no "
         "LUSMID code), and the tool's own numbers are compared with the package's claims. Result: **loads** (read as "
         "the spec intends, numbers agree), **loads with notes** (read, with gaps listed), **fails** (rejected, read "
         "wrongly, or the numbers disagree). Packages: the good package set of `conformance/level3c` (development "
         "package + sealed test package, in-house model), its outside-supplier variant, and the eleven broken copies "
         "(section 7: an outside recomputation of each P3C rule finds nothing in the good set and finds the broken "
         "rule in that check's fixture). Everything is FICTIONAL. A self-check result, not a certification.", "",
         "Tool versions: " + ", ".join(f"{k} {v}" for k, v in vers.items()), "",
         "| # | Test | Package | File | Tool | Result | Main point |", "|---|---|---|---|---|---|---|"]
    for i, r in enumerate(res, 1):
        main = r["notes"][0] if r["notes"] else "; ".join(f"{k} = {v}" for k, v in r["counts"].items()
                                                         if not isinstance(v, (dict, list)))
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
    L += ["## Tool limitations and what is not tested", "",
          "- Frictionless reads Parquet through its parquet plugin, which never measures a file's bytes or hash, so "
          "the declared `bytes` of evidence/predictions.parquet (R5-05) is compared with None. Recorded as a tool "
          "limitation (as in P13/P39); the file re-read without bytes/hash is valid with 16 rows.",
          "- The sealed hash is recomputed with Python's json module in sorted-key compact form, not a full RFC 8785 "
          "implementation (none is installed). It equals RFC 8785 for these descriptors (ASCII keys, integer "
          "numbers); a descriptor with exponent-form floats or non-ASCII keys would need a real RFC 8785 library.",
          "- The feature-hash recomputation covers the rules these fixtures use (numbers and text, spec_issues_P34.md "
          "P34-1); date-time and boolean normalisation are not exercised.",
          "- QMS pointers are not resolved here (no outside tool reads the fictional QMS index the way the self-check "
          "does); section 7 checks pointer kinds and listing in refs.json only.",
          "- The P47 worked example (fictional tablet plant, package set) was built in parallel and is not read here; "
          "the P54 wrap-up rerun can add it.", ""]
    md.write_text("\n".join(L) + "\n", encoding="utf-8")


def run(out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    res = run_l3c()
    vers = {d: ver(d) for d in ("pandas", "duckdb", "pyarrow", "jsonschema", "frictionless")}
    write_md(out_dir / "INTEROP_RESULTS_L3C.md", res, vers)
    (out_dir / "interop_results_l3c.json").write_text(
        json.dumps({"level3c": {"versions": vers, "results": res}}, indent=2, default=str) + "\n", encoding="utf-8")
    return res


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "build"))
    a = ap.parse_args(argv)
    res = run(Path(a.out))
    for r in res:
        print(f"{r['test']:18} {r['package']:28} {r['file'][:56]:56} {r['result']}"
              + (f"  <- {r['notes'][0][:90]}" if r["notes"] else ""))
    print({k: sum(1 for r in res if r["result"] == k) for k in (LOADS, NOTES, FAILS)})
    return 0


if __name__ == "__main__":
    sys.exit(main())
