"""P50 input sweep (Stage 4): mutate every JSON, CSV and Parquet input of the good packages at every level and check
that every run ends with a report and an exit code, never a crash. Everything here is FICTIONAL test data.

For every good package (Level 1, 2, 3, 3+C conformance fixtures and the two fictional examples) the sweep copies the
package (both members of a package set, and its QMS index) to a temp folder, applies ONE input mutation to ONE file,
and runs `lusmid validate` in-process (lusmid.cli.validate, about one in ten through lusmid.cli.main). Full Level 3
packages are also sealed with `lusmid seal` (seal.seal_set), which must end with a SealError or a sealed set.

A run is a crash when:
  * an exception escapes validate/main/seal (a Python traceback for the user), or
  * a check ends "not-run: internal error in check" (exit 3, R15-06), or the package-set block has an internal error,
  * an exception is swallowed by a blanket handler of the runner (the pointer list), found by instrumenting it, or
  * the exit code is 3 for anything other than a descriptor-parse error, or is 4.
Exit 3 with `descriptor_error` set and level_confirmed 0 is the R15-06 "descriptor-parse error" code: it is counted
apart ("descriptor-parse (exit 3, R15-06)") and is not a crash (build/spec_issues_P50.md P50-1).

The console summary is printed into a cp1252 stream with errors="strict" (what a redirected `lusmid validate > x`
gets on Windows), and the report is written to disk, so encoding problems in either are found too.

Mutation kinds (each is a family; the variant names the parameter):
  every file      empty, truncated_half, truncated_tail, garbled, invalid_utf8, invalid_utf8_surrogate, nul_byte,
                  bom, crlf, cr, lf, missing_file
  JSON            json_root_{list,list_wrapped,null,string,number,true}, json_wrong_type (a value replaced by
                  another type at a sampled path, recursively), json_missing_key, json_extra_key,
                  json_unicode_{nfc,nfd,zero_width,rtl,emoji}, json_surrogate_escape, json_long_value (1 MB),
                  json_num_{huge,bigint,negative,nan,inf,neginf,tiny}
  datapackage     dp_missing_listed (a listed file deleted), dp_path_odd (resource path ../x, absolute, empty,
                  folder, backslash), dp_listed_nonexistent, dp_duplicate_resource
  CSV             csv_ragged_long, csv_ragged_short, csv_blank_line, csv_dup_header, csv_missing_header,
                  csv_header_only, csv_blank_header, csv_quoted_newline, csv_unbalanced_quote,
                  csv_unicode_{nfc,nfd,zero_width,rtl,emoji}, csv_long_value (1 MB), csv_num_{huge,bigint,negative,
                  nan,inf}, csv_wrong_type, csv_empty_cell, csv_missing_column, csv_extra_column, csv_semicolon
  Parquet         pq_col_to_string, pq_col_to_int, pq_col_all_null, pq_col_nested, pq_missing_column,
                  pq_extra_column, pq_dup_column, pq_zero_rows, pq_num_extreme, pq_long_value, pq_unicode,
                  pq_non_parquet, pq_csv_bytes

Hash modes: "rehash" (default) rebuilds every hash that binds the mutated file so the mutation reaches the checks:
the file's sha256 is replaced wherever it is written (descriptor `hash`, QMS index `bound_sha256`, ...), the
descriptor `bytes` is updated, and the changed canonical and sealed hashes are replaced in the other files
(package_hash, set.json, test_plan_ref.json), repeated until nothing changes. "raw" leaves every hash as it was.
Every case runs in rehash mode; a seeded 6 % sample (quick: 20 %) also runs raw.

Sampling (deterministic, seed SEED): in a "primary" package (one per level and kind) every "every file" kind runs
on every file and the descriptor gets its whole BUDGET["descriptor"] of paths; for every other file the type-specific
cases (JSON root, wrong-type, missing and extra keys, unicode and number paths; CSV rows and columns; Parquet
columns) are generated within BUDGET[tier] and a seeded SPECIFIC[tier] of them is kept per file (a package may set
its own "specific"). Every simple Parquet kind runs on every Parquet file. "Secondary" packages (near copies: Level 3
test/monitoring/full, the outside-supplier set, the tablet plant, the Level 2 release run, the seal runs) also keep
only a sample of the "every file" kinds. Every kind runs at least once in the full sweep. --quick runs one case per
(package, kind) with a random file and variant.

Usage:
  python scripts/input_sweep.py --quick            # a few minutes
  python scripts/input_sweep.py                    # full sweep (about 36 minutes on 7 workers)
  python scripts/input_sweep.py --workers 4 --limit 200 --only l3c_good
Writes build/INPUT_SWEEP_RESULTS.md and build/input_sweep_results.json (--no-write to skip). Exit 1 when a crash
was found.
"""
import argparse
import contextlib
import copy
import csv
import hashlib
import io
import json
import os
import random
import re
import shutil
import sys
import tempfile
import time
import traceback
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

SEED = 50
LONG = 1_000_000  # "very long value": a 1 MB string

# --------------------------------------------------------------------------------------------------------------------
# The good packages
# --------------------------------------------------------------------------------------------------------------------
# members: {member name: folder relative to ROOT}; validate: member checked; custody: member given as --custody-env;
# qms: QMS index relative to ROOT (copied with its .meta.json); tier: sampling budget.
PACKAGES = [
    dict(id="l1_good", level="1", members={"pkg": "conformance/fixtures/good"}, validate="pkg",
         qms="conformance/qms_index.csv", tier="primary"),
    dict(id="l2_good_gmp", level="2", members={"pkg": "conformance/level2/fixtures/good_gmp"}, validate="pkg",
         qms="conformance/level2/qms_index.csv", tier="primary", specific=9),
    dict(id="l2_good_gmp_release", level="2", members={"pkg": "conformance/level2/fixtures/good_gmp"},
         validate="pkg", qms="conformance/level2/qms_index.csv", verify_release=True, tier="secondary"),
    dict(id="l2_good_public", level="2", members={"pkg": "conformance/level2/fixtures/good_public"}, validate="pkg",
         tier="primary"),
    dict(id="l3_good_development", level="3", members={"pkg": "conformance/level3/fixtures/good_development"},
         validate="pkg", qms="conformance/level3/qms/good_development_qms_index.csv", tier="primary"),
    dict(id="l3_good_gmp", level="3", members={"pkg": "conformance/level3/fixtures/good_gmp"}, validate="pkg",
         qms="conformance/level3/qms/good_gmp_qms_index.csv", tier="primary", specific=6, descriptor_scale=0.5),
    dict(id="l3_good_test", level="3", members={"pkg": "conformance/level3/fixtures/good_test"}, validate="pkg",
         qms="conformance/level3/qms/good_test_qms_index.csv", tier="secondary"),
    dict(id="l3_good_monitoring", level="3", members={"pkg": "conformance/level3/fixtures/good_monitoring"},
         validate="pkg", qms="conformance/level3/qms/good_monitoring_qms_index.csv", tier="secondary"),
    dict(id="l3_good_full", level="3", members={"pkg": "conformance/level3/fixtures/good_full"}, validate="pkg",
         qms="conformance/level3/qms/good_full_qms_index.csv", tier="secondary"),
    dict(id="l3c_good", level="3+C", members={"dev": "conformance/level3c/fixtures/good/dev",
                                              "test": "conformance/level3c/fixtures/good/test"},
         validate="dev", custody="test", qms="conformance/level3c/qms/good_qms_index.csv", tier="primary"),
    dict(id="l3c_good_no_custody", level="3+C", members={"dev": "conformance/level3c/fixtures/good/dev"},
         validate="dev", qms="conformance/level3c/qms/good_qms_index.csv", tier="secondary"),
    dict(id="l3c_good_supplier", level="3+C", members={"dev": "conformance/level3c/fixtures/good_supplier/dev",
                                                       "test": "conformance/level3c/fixtures/good_supplier/test"},
         validate="dev", custody="test", qms="conformance/level3c/qms/good_supplier_qms_index.csv",
         tier="secondary"),
    dict(id="ex_tablet_plant", level="3", members={"pkg": "examples/fictional_tablet_plant"}, validate="pkg",
         qms="examples/fictional_tablet_plant_qms_index.csv", tier="secondary", specific=2),
    dict(id="ex_tablet_plant_set", level="3+C", members={"dev": "examples/fictional_tablet_plant_set/dev",
                                                         "test": "examples/fictional_tablet_plant_set/test"},
         validate="dev", custody="test", qms="examples/fictional_tablet_plant_set/set_qms_index.csv",
         tier="primary", specific=4, descriptor_scale=0.4),
    # `lusmid seal` on mutated full Level 3 packages: must end with a SealError message or a sealed set
    dict(id="seal_l3_good_full", level="seal", members={"pkg": "conformance/level3/fixtures/good_full"},
         validate="pkg", seal=True, tier="secondary"),
    dict(id="seal_ex_tablet_plant", level="seal", members={"pkg": "examples/fictional_tablet_plant"},
         validate="pkg", seal=True, tier="secondary", specific=2),
]
PKG = {p["id"]: p for p in PACKAGES}

JSON_EXT = (".json", ".jsonld")
CSV_EXT = (".csv",)
PQ_EXT = (".parquet",)

# per-file budgets: wrong-type paths, missing keys, unicode paths per kind, number paths per kind, CSV/Parquet columns
BUDGET = {
    "descriptor": dict(wrong=45, missing=20, uni=1, num=1, cols=0, long=1),
    "primary": dict(wrong=10, missing=5, uni=1, num=1, cols=2, long=1),
    "secondary": dict(wrong=3, missing=2, uni=1, num=1, cols=1, long=1),
}
SPECIFIC = {"primary": 12, "secondary": 4}  # type-specific (secondary: also generic) cases kept per file, seeded

# --------------------------------------------------------------------------------------------------------------------
# Kinds
# --------------------------------------------------------------------------------------------------------------------
GENERIC = ["empty", "truncated_half", "truncated_tail", "garbled", "invalid_utf8", "invalid_utf8_surrogate",
           "nul_byte", "bom", "crlf", "cr", "lf", "missing_file"]
GENERIC_BINARY_SKIP = {"invalid_utf8", "invalid_utf8_surrogate", "nul_byte", "crlf", "cr", "lf"}
JSON_ROOT = ["json_root_list", "json_root_list_wrapped", "json_root_null", "json_root_string", "json_root_number",
             "json_root_true"]
UNI = ["nfc", "nfd", "zero_width", "rtl", "emoji"]
JSON_NUM = ["huge", "bigint", "negative", "nan", "inf", "neginf", "tiny"]
CSV_SIMPLE = ["csv_ragged_long", "csv_ragged_short", "csv_blank_line", "csv_dup_header", "csv_missing_header",
              "csv_header_only", "csv_blank_header", "csv_quoted_newline", "csv_unbalanced_quote", "csv_long_value",
              "csv_wrong_type", "csv_empty_cell", "csv_extra_column", "csv_semicolon"]
CSV_NUM = ["huge", "bigint", "negative", "nan", "inf"]
PQ_COL = ["pq_col_to_string", "pq_col_to_int", "pq_col_all_null", "pq_col_nested", "pq_missing_column"]
PQ_SIMPLE = ["pq_extra_column", "pq_dup_column", "pq_zero_rows", "pq_num_extreme", "pq_long_value", "pq_unicode",
             "pq_non_parquet", "pq_csv_bytes"]
DP_KINDS = ["dp_missing_listed", "dp_path_odd", "dp_listed_nonexistent", "dp_duplicate_resource"]
ODD_PATHS = ["../outside.csv", "/abs/data.csv", "C:/abs/data.csv", "", "data", "data\\batch.csv",
             "data/../../escape.csv", "data/./x.csv", "data//x.csv", "\u00e9t\u00e9/\U0001F600.csv"]

ALT_VALUES = [None, True, 0, -1.5, "sweep", [], {}, ["sweep"], {"sweep": 1}]
NUM_TOKENS = {"huge": "1e400", "bigint": "1" + "0" * 60, "negative": "-1", "nan": "NaN", "inf": "Infinity",
              "neginf": "-Infinity", "tiny": "1e-400"}
CSV_NUM_TOKENS = {"huge": "1e400", "bigint": "1" + "0" * 60, "negative": "-1", "nan": "NaN", "inf": "inf"}
PLACEHOLDER = "__LUSMID_SWEEP_TOKEN__"


def uni_text(kind, value):
    v = value if isinstance(value, str) else str(value)
    if kind == "nfc":
        return unicodedata.normalize("NFC", v + " \u00c9ire caf\u00e9")
    if kind == "nfd":
        return unicodedata.normalize("NFD", v + " \u00c9ire caf\u00e9")
    if kind == "zero_width":
        mid = len(v) // 2
        return v[:mid] + "\u200b\u200d\ufeff" + v[mid:]
    if kind == "rtl":
        return "\u202e" + v + "\u200f\u2066x\u2069"
    if kind == "emoji":
        return v + " \U0001F600\U0001F44D\U0001F3FD\u2764\ufe0f"
    raise ValueError(kind)


def _type_name(v):
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "bool"
    if isinstance(v, (int, float)):
        return "number"
    return type(v).__name__


# --------------------------------------------------------------------------------------------------------------------
# JSON helpers
# --------------------------------------------------------------------------------------------------------------------
def walk(obj, path=()):
    """Every (path, value) below the root, depth first."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield path + (k,), v
            yield from walk(v, path + (k,))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield path + (i,), v
            yield from walk(v, path + (i,))


def get_at(obj, path):
    for p in path:
        obj = obj[p]
    return obj


def set_at(obj, path, value):
    get_at(obj, path[:-1])[path[-1]] = value


def json_dump(obj):
    return (json.dumps(obj, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def json_with_token(obj, path, token_text):
    """Serialise obj with the value at path replaced by raw JSON text (NaN, 1e400, a surrogate escape...)."""
    o = copy.deepcopy(obj)
    set_at(o, path, PLACEHOLDER)
    return json_dump(o).replace(json.dumps(PLACEHOLDER).encode(), token_text.encode("utf-8"))


def _path_key(path):
    return "/".join(str(p) for p in path)


def _path_from_key(key, obj):
    """A path as a tuple: from a list of keys (what the generator stores, so a key may hold '/'), or from the 'a/b/0'
    string form against the pristine object (list indices are ints; used by the tests)."""
    if isinstance(key, list):
        return tuple(key)
    path, cur = [], obj
    for part in key.split("/") if key else []:
        if isinstance(cur, list):
            part = int(part)
        path.append(part)
        cur = cur[part]
    return tuple(path)


# --------------------------------------------------------------------------------------------------------------------
# CSV helpers
# --------------------------------------------------------------------------------------------------------------------
def csv_parse(data):
    text = data.decode("utf-8-sig")
    return list(csv.reader(io.StringIO(text, newline="")))


def csv_dump(rows, data, delimiter=","):
    term = "\r\n" if b"\r\n" in data else "\n"
    buf = io.StringIO(newline="")
    w = csv.writer(buf, lineterminator=term, delimiter=delimiter)
    for r in rows:
        w.writerow(r)
    return buf.getvalue().encode("utf-8")


def _is_num(s):
    try:
        float(s)
        return True
    except (TypeError, ValueError):
        return False


def numeric_columns(rows):
    if len(rows) < 2:
        return []
    out = []
    for j in range(len(rows[0])):
        vals = [r[j] for r in rows[1:] if j < len(r) and r[j] != ""]
        if vals and all(_is_num(v) for v in vals):
            out.append(j)
    return out


# --------------------------------------------------------------------------------------------------------------------
# Case generation (main process): a case is a dict of plain values; the worker applies it
# --------------------------------------------------------------------------------------------------------------------
def target_files(pkg):
    """[(member, relpath)] of every JSON, CSV and Parquet input of the package (members and the QMS index)."""
    out = []
    for m, folder in pkg["members"].items():
        base = os.path.join(ROOT, folder)
        for dp, dns, fns in os.walk(base):
            dns.sort()
            for fn in sorted(fns):
                rel = os.path.relpath(os.path.join(dp, fn), base).replace(os.sep, "/")
                if rel.lower().endswith(JSON_EXT + CSV_EXT + PQ_EXT):
                    out.append((m, rel))
    if pkg.get("qms"):
        for rel in qms_files(pkg["qms"]):
            if rel.lower().endswith(JSON_EXT + CSV_EXT):
                out.append(("qms", rel))
    return out


def qms_files(qms):
    """The QMS index and its export record(s) beside it, relative to the index folder."""
    d = os.path.dirname(os.path.join(ROOT, qms))
    name = os.path.basename(qms)
    files = [name]
    for meta in (os.path.splitext(name)[0] + ".meta.json", "qms_index.meta.json"):
        if os.path.isfile(os.path.join(d, meta)) and meta not in files:
            files.append(meta)
    return files


def member_dir(pkg, member):
    if member == "qms":
        return os.path.dirname(os.path.join(ROOT, pkg["qms"]))
    return os.path.join(ROOT, pkg["members"][member])


def read_pristine(pkg, member, rel):
    with open(os.path.join(member_dir(pkg, member), *rel.split("/")), "rb") as f:
        return f.read()


def _sample(rng, items, n):
    items = list(items)
    if len(items) <= n:
        return items
    return rng.sample(items, n)


def gen_cases(pkg, quick=False):
    tier = pkg["tier"]
    cases = []

    def add(member, rel, kind, variant="", **params):
        cases.append(dict(pkg=pkg["id"], member=member, file=rel, kind=kind, variant=str(variant), params=params))

    for member, rel in target_files(pkg):
        data = read_pristine(pkg, member, rel)
        low = rel.lower()
        is_pq = low.endswith(PQ_EXT)
        is_desc = rel == "datapackage.json" and member != "qms"
        b = dict(BUDGET["descriptor" if is_desc and tier == "primary" else tier])
        if is_desc and pkg.get("descriptor_scale"):  # slow packages: a smaller descriptor sample
            b.update(wrong=int(b["wrong"] * pkg["descriptor_scale"]), missing=int(b["missing"] * pkg["descriptor_scale"]))
        rng = random.Random(f"{SEED}|{pkg['id']}|{member}|{rel}")
        for k in GENERIC:
            if is_pq and k in GENERIC_BINARY_SKIP:
                continue
            if k == "lf" and b"\r" not in data:
                continue
            add(member, rel, k)
        if low.endswith(JSON_EXT):
            try:
                obj = json.loads(data.decode("utf-8"))
            except ValueError:
                continue
            for k in JSON_ROOT:
                add(member, rel, k)
            paths = [p for p, _ in walk(obj)]
            top = [p for p in paths if len(p) == 1]
            if is_desc:  # every key of the lusmid block and of the first resource, then a sample
                top += [p for p in paths if len(p) == 2 and p[0] in ("lusmid", "resources")]
                top += [p for p in paths if len(p) == 3 and p[0] == "resources" and p[1] == 0]
            rest = [p for p in paths if p not in top]
            wrong = (top + _sample(rng, rest, max(0, b["wrong"] - len(top))))[:max(b["wrong"], 1)]
            for i, p in enumerate(wrong):
                orig = get_at(obj, p)
                alts = [a for a in ALT_VALUES if _type_name(a) != _type_name(orig)]
                alt = alts[(i + rng.randrange(len(alts))) % len(alts)]
                add(member, rel, "json_wrong_type", _path_key(p) + "=" + _type_name(alt), path=list(p),
                    value=alt)
            dict_keys = [p for p in paths if isinstance(get_at(obj, p[:-1]), dict)]
            dk_top = [p for p in dict_keys if len(p) <= (2 if is_desc else 1)]
            dk_rest = [p for p in dict_keys if p not in dk_top]
            miss = (dk_top + _sample(rng, dk_rest, max(0, b["missing"] - len(dk_top))))[:max(b["missing"], 1)]
            for p in miss:
                add(member, rel, "json_missing_key", _path_key(p), path=list(p))
            dicts = [()] if isinstance(obj, dict) else []
            dicts += _sample(rng, [p for p in paths if isinstance(get_at(obj, p), dict)], 1)
            for p in dicts:
                add(member, rel, "json_extra_key", _path_key(p) or "<root>", path=list(p))
            strs = [p for p in paths if isinstance(get_at(obj, p), str)] or paths
            if strs:
                for u in UNI:
                    for p in _sample(rng, strs, b["uni"]):
                        add(member, rel, "json_unicode_" + u, _path_key(p), path=list(p))
                for p in _sample(rng, strs, b["uni"]):
                    add(member, rel, "json_surrogate_escape", _path_key(p), path=list(p))
                for p in _sample(rng, strs, b["long"]):
                    add(member, rel, "json_long_value", _path_key(p), path=list(p))
            nums = [p for p in paths if isinstance(get_at(obj, p), (int, float))
                    and not isinstance(get_at(obj, p), bool)] or [p for p in paths if not isinstance(
                        get_at(obj, p), (dict, list))]
            if nums:
                for nk in JSON_NUM:
                    for p in _sample(rng, nums, b["num"]):
                        add(member, rel, "json_num_" + nk, _path_key(p), path=list(p))
            if is_desc:
                res = obj.get("resources") if isinstance(obj, dict) else None
                res = res if isinstance(res, list) else []
                listed = [r.get("path") for r in res if isinstance(r, dict) and isinstance(r.get("path"), str)]
                for lp in listed:
                    add(member, rel, "dp_missing_listed", lp, listed=lp)
                idx = list(range(len(res)))
                for j, op in enumerate(ODD_PATHS):
                    i = idx[(j * 7 + rng.randrange(max(len(idx), 1))) % len(idx)] if idx else 0
                    add(member, rel, "dp_path_odd", f"{i}={op!r}", index=i, odd=op)
                add(member, rel, "dp_listed_nonexistent", "data/not_there.csv")
                if idx:
                    add(member, rel, "dp_duplicate_resource", str(idx[rng.randrange(len(idx))]),
                        index=idx[rng.randrange(len(idx))])
        elif low.endswith(CSV_EXT):
            try:
                rows = csv_parse(data)
            except (UnicodeDecodeError, csv.Error):
                continue
            if not rows:
                continue
            ncol = len(rows[0])
            nrow = len(rows) - 1
            for k in CSV_SIMPLE:
                r = 1 + rng.randrange(nrow) if nrow else 0
                c = rng.randrange(ncol) if ncol else 0
                add(member, rel, k, f"r{r}c{c}", row=r, col=c)
            for u in UNI:
                c = rng.randrange(ncol) if ncol else 0
                add(member, rel, "csv_unicode_" + u, f"col{c}", col=c)
            numc = numeric_columns(rows)
            for nk in CSV_NUM:
                if numc:
                    c = numc[rng.randrange(len(numc))]
                    r = 1 + rng.randrange(nrow) if nrow else 0
                    add(member, rel, "csv_num_" + nk, f"r{r}c{c}", row=r, col=c)
            for c in _sample(rng, range(ncol), b["cols"]):
                add(member, rel, "csv_missing_column", f"col{c}", col=c)
        elif is_pq:
            import pyarrow.parquet as pq
            try:
                t = pq.read_table(io.BytesIO(data))
            except Exception:  # noqa: BLE001
                continue
            names = t.column_names
            for k in PQ_COL:
                for c in _sample(rng, range(len(names)), max(b["cols"], 2) if tier == "primary" else 1):
                    add(member, rel, k, names[c], col=c)
            for k in PQ_SIMPLE:
                add(member, rel, k)
    # every "every file" kind on every file, plus a seeded sample of the type-specific ones (the descriptor of a
    # primary package keeps all of its own budget)
    keep, by_file = [], {}
    gen_by_file = {}
    for c in cases:
        desc = c["file"] == "datapackage.json" and c["member"] != "qms" and tier == "primary"
        if desc or (c["kind"] in GENERIC and tier == "primary") or c["kind"] in PQ_SIMPLE:  # few Parquet files
            keep.append(c)
        elif c["kind"] in GENERIC:
            gen_by_file.setdefault((c["member"], c["file"]), []).append(c)
        else:
            by_file.setdefault((c["member"], c["file"]), []).append(c)
    for (m, f), lst in sorted(by_file.items()):
        keep += _sample(random.Random(f"{SEED}|specific|{pkg['id']}|{m}|{f}"), lst, pkg.get("specific", SPECIFIC[tier]))
    for (m, f), lst in sorted(gen_by_file.items()):  # secondary packages: a sample of the "every file" kinds too
        keep += _sample(random.Random(f"{SEED}|generic|{pkg['id']}|{m}|{f}"), lst, pkg.get("specific", SPECIFIC[tier]))
    cases = sorted(keep, key=lambda c: (c["member"], c["file"]))
    if quick:
        by = {}
        for c in cases:
            by.setdefault(c["kind"], []).append(c)
        rng = random.Random(f"{SEED}|quick|{pkg['id']}")
        cases = [lst[rng.randrange(len(lst))] for k, lst in sorted(by.items())]
    return cases


def all_cases(quick=False, only=None, raw_share=None):
    raw_share = (0.20 if quick else 0.06) if raw_share is None else raw_share
    out = []
    for p in PACKAGES:
        if only and p["id"] not in only:
            continue
        for c in gen_cases(p, quick=quick):
            c["mode"] = "rehash"
            out.append(c)
            rng = random.Random(f"{SEED}|raw|{c['pkg']}|{c['member']}|{c['file']}|{c['kind']}|{c['variant']}")
            if rng.random() < raw_share:
                out.append(dict(c, mode="raw"))
    for i, c in enumerate(out):
        c["case"] = i
        c["id"] = f"{c['pkg']}|{c['member']}/{c['file']}|{c['kind']}|{c['variant']}|{c['mode']}"
    return out


# --------------------------------------------------------------------------------------------------------------------
# Applying a case (worker)
# --------------------------------------------------------------------------------------------------------------------
def mutate_bytes(case, data):
    """The mutated bytes of the file, or None to delete it."""
    k, prm = case["kind"], case["params"]
    rng = random.Random(f"{SEED}|apply|{case['pkg']}|{case['member']}|{case['file']}|{k}|{case['variant']}")
    if k == "empty":
        return b""
    if k == "truncated_half":
        return data[: len(data) // 2]
    if k == "truncated_tail":
        return data[:-2] if len(data) > 2 else b""
    if k == "garbled":
        b = bytearray(data)
        for _ in range(max(8, len(b) // 200)):
            if b:
                b[rng.randrange(len(b))] = rng.randrange(256)
        return bytes(b)
    if k in ("invalid_utf8", "invalid_utf8_surrogate", "nul_byte"):
        ins = {"invalid_utf8": b"\xff\xfe\xc3(", "invalid_utf8_surrogate": b"\xed\xa0\x80", "nul_byte": b"\x00"}[k]
        pos = _inside_value(data, rng)
        return data[:pos] + ins + data[pos:]
    if k == "bom":
        return b"\xef\xbb\xbf" + data
    if k == "crlf":
        return data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    if k == "cr":
        return data.replace(b"\r\n", b"\n").replace(b"\n", b"\r")
    if k == "lf":
        return data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    if k == "missing_file":
        return None
    if k.startswith("json_") or k.startswith("dp_"):
        return mutate_json(case, data, rng)
    if k.startswith("csv_"):
        return mutate_csv(case, data, rng)
    if k.startswith("pq_"):
        return mutate_parquet(case, data, rng)
    raise ValueError(f"unknown kind {k}")


def _inside_value(data, rng):
    """A byte position inside the text (after the first third), on a character boundary."""
    if not data:
        return 0
    pos = len(data) // 3 + rng.randrange(max(1, len(data) // 3))
    while pos < len(data) and (data[pos] & 0xC0) == 0x80:
        pos += 1
    return min(pos, len(data))


def mutate_json(case, data, rng):
    k, prm = case["kind"], case["params"]
    obj = json.loads(data.decode("utf-8"))
    if k == "json_root_list":
        return b"[]\n"
    if k == "json_root_list_wrapped":
        return json_dump([obj])
    if k == "json_root_null":
        return b"null\n"
    if k == "json_root_string":
        return b'"datapackage"\n'
    if k == "json_root_number":
        return b"42\n"
    if k == "json_root_true":
        return b"true\n"
    path = _path_from_key(prm.get("path", ""), obj) if "path" in prm else None
    if k == "json_wrong_type":
        set_at(obj, path, copy.deepcopy(prm["value"]))
        return json_dump(obj)
    if k == "json_missing_key":
        del get_at(obj, path[:-1])[path[-1]]
        return json_dump(obj)
    if k == "json_extra_key":
        get_at(obj, path)["sweep_extra_key"] = {"note": "added by the P50 input sweep", "n": 1}
        return json_dump(obj)
    if k.startswith("json_unicode_"):
        set_at(obj, path, uni_text(k[len("json_unicode_"):], get_at(obj, path)))
        return json_dump(obj)
    if k == "json_surrogate_escape":
        v = get_at(obj, path)
        esc = json.dumps(v if isinstance(v, str) else str(v))[1:-1]
        return json_with_token(obj, path, '"' + esc + '\\udc00\\ud800 lone"')
    if k == "json_long_value":
        set_at(obj, path, "L" * LONG)
        return json_dump(obj)
    if k.startswith("json_num_"):
        return json_with_token(obj, path, NUM_TOKENS[k[len("json_num_"):]])
    res = obj.get("resources") if isinstance(obj, dict) else None
    if k == "dp_missing_listed":
        return data  # the listed file is deleted in apply_case
    if k == "dp_path_odd":
        if isinstance(res, list) and res and isinstance(res[prm["index"]], dict):
            res[prm["index"]]["path"] = prm["odd"]
        return json_dump(obj)
    if k == "dp_listed_nonexistent":
        if isinstance(res, list):
            res.append({"name": "not_there", "path": "data/not_there.csv", "type": "table", "format": "csv",
                        "mediatype": "text/csv", "lusmid:role": "data", "bytes": 10,
                        "hash": "sha256:" + "0" * 64})
        return json_dump(obj)
    if k == "dp_duplicate_resource":
        if isinstance(res, list) and res:
            res.append(copy.deepcopy(res[prm["index"]]))
        return json_dump(obj)
    raise ValueError(k)


def mutate_csv(case, data, rng):
    k, prm = case["kind"], case["params"]
    rows = csv_parse(data)
    r, c = prm.get("row", 0), prm.get("col", 0)
    ncol = len(rows[0]) if rows else 0

    def cell(rr, cc, v):
        while len(rows[rr]) <= cc:
            rows[rr].append("")
        rows[rr][cc] = v

    if k == "csv_ragged_long":
        rows[r].append("extra_cell")
    elif k == "csv_ragged_short":
        if rows[r]:
            rows[r].pop()
    elif k == "csv_blank_line":
        rows.insert(max(1, r), [])
    elif k == "csv_dup_header":
        if ncol >= 2:
            rows[0][c if c > 0 else 1] = rows[0][0]
        else:
            rows[0].append(rows[0][0] if rows[0] else "x")
    elif k == "csv_missing_header":
        rows = rows[1:]
    elif k == "csv_header_only":
        rows = rows[:1]
    elif k == "csv_blank_header":
        if ncol:
            rows[0][c] = ""
    elif k == "csv_quoted_newline":
        cell(r, c, "line one\nline two, with \"quotes\"")
    elif k == "csv_unbalanced_quote":
        text = csv_dump(rows, data).decode("utf-8")
        lines = text.splitlines(keepends=True)
        lines[min(r, len(lines) - 1)] = '"' + lines[min(r, len(lines) - 1)]
        return "".join(lines).encode("utf-8")
    elif k == "csv_long_value":
        cell(r, c, "L" * LONG)
    elif k == "csv_wrong_type":
        numc = numeric_columns(rows)
        if numc:
            c = numc[c % len(numc)]
            cell(r, c, "not-a-number")
        else:
            cell(r, c, "12345.678")
    elif k == "csv_empty_cell":
        cell(r, c, "")
    elif k == "csv_extra_column":
        for i, row in enumerate(rows):
            row.append("sweep_extra" if i == 0 else str(i))
    elif k == "csv_semicolon":
        return csv_dump(rows, data, delimiter=";")
    elif k.startswith("csv_unicode_"):
        u = k[len("csv_unicode_"):]
        for row in rows[1:]:
            if c < len(row):
                row[c] = uni_text(u, row[c])
    elif k.startswith("csv_num_"):
        cell(r, c, CSV_NUM_TOKENS[k[len("csv_num_"):]])
    elif k == "csv_missing_column":
        for row in rows:
            if c < len(row):
                del row[c]
    else:
        raise ValueError(k)
    return csv_dump(rows, data)


def mutate_parquet(case, data, rng):
    import pyarrow as pa
    import pyarrow.parquet as pq
    k, prm = case["kind"], case["params"]
    if k == "pq_non_parquet":
        return b"PAR1 this is not a Parquet file, written by the P50 input sweep\n"
    if k == "pq_csv_bytes":
        return b"record_id,value\nR1,1\nR2,2\n"
    t = pq.read_table(io.BytesIO(data))
    n = t.num_rows
    names = t.column_names
    c = prm.get("col", 0)
    if k == "pq_col_to_string":
        t = t.set_column(c, names[c], pa.array([None if v is None else str(v) + "_s" for v in
                                                t.column(c).to_pylist()], pa.string()))
    elif k == "pq_col_to_int":
        typ = t.schema.field(c).type
        if pa.types.is_integer(typ):
            t = t.set_column(c, names[c], pa.array([str(v) for v in t.column(c).to_pylist()], pa.string()))
        else:
            t = t.set_column(c, names[c], pa.array(list(range(n)), pa.int64()))
    elif k == "pq_col_all_null":
        t = t.set_column(c, names[c], pa.nulls(n, t.schema.field(c).type))
    elif k == "pq_col_nested":
        t = t.set_column(c, names[c], pa.array([[i, i + 1] for i in range(n)], pa.list_(pa.int64())))
    elif k == "pq_missing_column":
        t = t.remove_column(c)
    elif k == "pq_extra_column":
        t = t.append_column("sweep_extra", pa.array([f"x{i}" for i in range(n)], pa.string()))
    elif k == "pq_dup_column":
        t = pa.Table.from_arrays(t.columns + [t.column(0)], names=names + [names[0]])
    elif k == "pq_zero_rows":
        t = t.slice(0, 0)
    elif k in ("pq_num_extreme", "pq_long_value", "pq_unicode"):
        done = False
        for j, f in enumerate(t.schema):
            vals = t.column(j).to_pylist()
            if not vals:
                break
            if k == "pq_num_extreme" and pa.types.is_floating(f.type):
                vals[0], vals[-1] = float("nan"), float("inf")
            elif k == "pq_num_extreme" and pa.types.is_integer(f.type):
                vals[0] = -1 if pa.types.is_unsigned_integer(f.type) is False else 0
                vals[-1] = 2 ** 62
            elif k in ("pq_long_value", "pq_unicode") and pa.types.is_string(f.type):
                vals[0] = "L" * LONG if k == "pq_long_value" else uni_text("emoji", uni_text("zero_width", vals[0]))
            else:
                continue
            t = t.set_column(j, f.name, pa.array(vals, f.type))
            done = True
            if k != "pq_num_extreme":
                break
        if not done:
            t = t.append_column("sweep_extra", pa.array([float("nan")] * n, pa.float64()))
    else:
        raise ValueError(k)
    buf = io.BytesIO()
    pq.write_table(t, buf)
    return buf.getvalue()


def _sha(data):
    return hashlib.sha256(data).hexdigest()


_PRISTINE = {}


def pristine(pkg):
    """({(member, relpath): bytes} of every file of the package members and the QMS index, {member: (canonical hash,
    sealed hash)}), read once per worker."""
    if pkg["id"] not in _PRISTINE:
        content = {}
        for m in pkg["members"]:
            base = member_dir(pkg, m)
            for dp, dns, fns in os.walk(base):
                for fn in fns:
                    full = os.path.join(dp, fn)
                    with open(full, "rb") as f:
                        content[(m, os.path.relpath(full, base).replace(os.sep, "/"))] = f.read()
        if pkg.get("qms"):
            for rel in qms_files(pkg["qms"]):
                with open(os.path.join(member_dir(pkg, "qms"), rel), "rb") as f:
                    content[("qms", rel)] = f.read()
        _PRISTINE[pkg["id"]] = (content, _member_hashes(content, pkg["members"]))
    return _PRISTINE[pkg["id"]]


def _member_hashes(content, members):
    """{member: (canonical hash, sealed hash)} from the datapackage.json bytes (None when not computable)."""
    from types import SimpleNamespace
    from lusmid import hashing, level3c
    out = {}
    for m in members:
        canon = sealed = None
        try:
            desc = json.loads(content[(m, "datapackage.json")].decode("utf-8"))
            if isinstance(desc, dict):
                canon = hashing.canonical_hash(desc)
                sealed = level3c.sealed_hash(SimpleNamespace(descriptor=desc))
        except Exception:  # noqa: BLE001  (a broken descriptor has no canonical hash: nothing to rebind)
            pass
        out[m] = (canon, sealed)
    return out


def rehash(content, known, known_h, members, mutated):
    """Rebind every hash that names a changed file or a changed descriptor, by replacing the old hex digest with the
    new one in every other text file, and fix the descriptor `bytes` next to a rebound `hash`. Repeat until stable.
    content: {key: bytes}, changed in place; known: {key: sha256 the other files name}; known_h: {member: (canonical
    hash, sealed hash) they name}; mutated: keys of the mutated files (never rewritten here)."""
    for _ in range(10):
        subs = {}
        for key, data in content.items():
            old = known.get(key)
            if old is None:
                continue
            new = _sha(data)
            if new != old:
                subs[old] = (new, len(data))
                known[key] = new
        for m, (canon, sealed) in _member_hashes(content, members).items():
            pc, ps = known_h.get(m, (None, None))
            if pc and canon and canon != pc:
                subs[pc] = (canon, None)
            if ps and sealed and sealed != ps:
                subs[ps] = (sealed, None)
            known_h[m] = (canon or pc, sealed or ps)
        if not subs:
            return
        for key, data in list(content.items()):
            if key in mutated or key[1].lower().endswith(".parquet"):
                continue
            new_data = data
            for old, (new, size) in subs.items():
                if old.encode() in new_data:
                    new_data = new_data.replace(old.encode(), new.encode())
                if size is not None and key[1] == "datapackage.json":
                    new_data = re.sub(rb'("bytes":\s*)(\d+)(,\s*"hash":\s*"sha256:' + new.encode() + rb'")',
                                      lambda mo: mo.group(1) + str(size).encode() + mo.group(3), new_data)
            content[key] = new_data


def apply_cases(cases, base):
    """Copy the package (members and QMS index) into base with every case's mutation applied, each to its own file,
    and the hashes rebound when the (first) case's mode is rehash. Returns ({member: folder}, qms index path)."""
    pkg = PKG[cases[0]["pkg"]]
    pristine_content, pristine_h = pristine(pkg)
    content = dict(pristine_content)
    known = {k: _sha(v) for k, v in content.items()}
    known_h = dict(pristine_h)
    mutated = set()
    for case in cases:
        key = (case["member"], case["file"])
        if key in mutated:
            raise ValueError(f"two mutations of one file in a batch: {key}")
        mutated.add(key)
        new = mutate_bytes(case, content[key])
        if case["kind"] == "dp_missing_listed":
            content.pop((case["member"], case["params"]["listed"]), None)
        elif new is None:
            content.pop(key)
        else:
            content[key] = new
    if cases[0]["mode"] == "rehash":
        rehash(content, known, known_h, list(pkg["members"]), mutated)
    dirs = {m: (os.path.join(base, "set", m) if len(pkg["members"]) > 1 else os.path.join(base, "pkg"))
            for m in pkg["members"]}
    for m in pkg["members"]:
        os.makedirs(dirs[m])
    qms = None
    if pkg.get("qms"):
        dirs["qms"] = os.path.join(base, "qms")
        os.makedirs(dirs["qms"])
        qms = os.path.join(dirs["qms"], os.path.basename(pkg["qms"]))
    for (m, rel), data in content.items():
        full = os.path.join(dirs[m], *rel.split("/"))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as f:
            f.write(data)
    return dirs, qms


# ---- instrumentation (worker): record exceptions that the runner catches ---------------------------------------
CAUGHT = []
_STATE = {}


def _frame_loc(tb):
    """The innermost frame inside src/lusmid as 'lusmid/x.py:line (function)'."""
    loc = None
    for fr in traceback.extract_tb(tb):
        fn = fr.filename.replace("\\", "/")
        if "/lusmid/" in fn and "/scripts/" not in fn:
            loc = f"{fn[fn.rindex('/lusmid/') + 1:]}:{fr.lineno} ({fr.name})"
    return loc


def _wrap(fn, where):
    from lusmid.registry import NotApplicable, NotRun

    def w(*a, **k):
        try:
            return fn(*a, **k)
        except (NotRun, NotApplicable):
            raise
        except Exception as e:
            CAUGHT.append(dict(where=where, exc=type(e).__name__, msg=str(e)[:300], loc=_frame_loc(e.__traceback__)))
            raise
    return w


def instrument():
    """Wrap every check (and its `applies`), the pointer list and the set block so that an exception the runner
    catches is recorded with its file:line; memoise the SHACL run (speed only). uninstrument() undoes it."""
    if _STATE.get("orig"):
        return
    from lusmid import cli, level3c
    from lusmid.checks import l2_catalogue, p2_gmp_l1
    from lusmid.registry import REGISTRY
    cli._load_checks()
    orig = {"checks": {cid: (chk.func, chk.applies) for cid, chk in REGISTRY.items()},
            "pointer_report": p2_gmp_l1.pointer_report, "set_block": level3c.set_block,
            "shacl": l2_catalogue._shacl_findings}
    for cid, chk in REGISTRY.items():
        chk.func = _wrap(chk.func, cid)
        if chk.applies is not None:
            chk.applies = _wrap(chk.applies, cid + " (applies)")
    p2_gmp_l1.pointer_report = _wrap(p2_gmp_l1.pointer_report, "pointer_report (cli)")
    level3c.set_block = _wrap(level3c.set_block, "level3c.set_block (cli)")
    _memoise_shacl()
    _STATE["orig"] = orig


def uninstrument():
    orig = _STATE.pop("orig", None)
    if not orig:
        return
    from lusmid import level3c
    from lusmid.checks import l2_catalogue, p2_gmp_l1
    from lusmid.registry import REGISTRY
    for cid, (func, applies) in orig["checks"].items():
        REGISTRY[cid].func, REGISTRY[cid].applies = func, applies
    p2_gmp_l1.pointer_report = orig["pointer_report"]
    level3c.set_block = orig["set_block"]
    l2_catalogue._shacl_findings = orig["shacl"]


def _memoise_shacl():
    """Speed only: the DCAT-AP SHACL run of P1-CAT-01 takes about 1-2 s per graph and most runs change dcat.jsonld
    only in the hash values that the rehash mode rebinds, so its findings are cached per worker by the canonical
    (blank-node independent) digest of the data graph with every 64-hex digest written as one placeholder. A cached
    result is used only when no finding quotes a digest. Every other distinct graph goes through pyshacl."""
    import rdflib
    from rdflib.compare import to_isomorphic
    from lusmid.checks import l2_catalogue
    real = l2_catalogue._shacl_findings
    cache = {}
    hexre = re.compile(r"[0-9a-f]{64}")

    def memo(data, shapes, ont, set_name, fail):
        try:
            g = rdflib.Graph()
            for s, p, o in data:
                if isinstance(o, rdflib.Literal) and hexre.search(str(o)):
                    o = rdflib.Literal(hexre.sub("H" * 64, str(o)), datatype=o.datatype, lang=o.language)
                g.add((s, p, o))
            key = (to_isomorphic(g).graph_digest(), id(shapes), set_name, fail)
        except Exception:  # noqa: BLE001  (no digest, e.g. a lone surrogate: run pyshacl itself, uncached)
            return real(data, shapes, ont, set_name, fail)
        hit = cache.get(key)
        if hit is None or any(hexre.search(t) for _, t in hit):
            hit = cache[key] = real(data, shapes, ont, set_name, fail)
        return list(hit)
    l2_catalogue._shacl_findings = memo


def run_case(case, keep_report=False):
    """Run one case. Returns a result dict (never raises)."""
    return run_cases([case], keep_report=keep_report)


def run_cases(cases, keep_report=False, via=None):
    """Apply every case (one file each) to one copy of the package and run validate (or seal) once. Returns a result
    dict (never raises); keep_report=True adds the report as `report`. via: 'validate', 'main' or None (seeded)."""
    instrument()
    from lusmid.cli import main, validate
    case = cases[0]
    pkg = PKG[case["pkg"]]
    base = tempfile.mkdtemp(prefix="lusmid_p50_")
    one = len(cases) == 1
    res = dict(id=case["id"] if one else " + ".join(c["id"] for c in cases), case=case.get("case", 0),
               pkg=case["pkg"], level=pkg["level"], member=case["member"] if one else "*",
               file=case["file"] if one else "*", kind=case["kind"] if one else "batch",
               family=family(case["kind"]) if one else "batch", variant=case["variant"] if one else "",
               mode=case["mode"])
    t0 = time.time()
    del CAUGHT[:]
    stdout = io.TextIOWrapper(io.BytesIO(), encoding="cp1252", errors="strict")
    stderr = io.TextIOWrapper(io.BytesIO(), encoding="cp1252", errors="strict")
    try:
        try:
            dirs, qms = apply_cases(cases, base)
        except Exception as e:  # noqa: BLE001  (a sweep bug, not a lusmid crash)
            res.update(outcome="sweep_error", error=f"{type(e).__name__}: {e}")
            return res
        target = dirs[pkg["validate"]]
        custody = dirs.get(pkg.get("custody")) if pkg.get("custody") else None
        out_dir = os.path.join(base, "report")
        via_main = via == "main" or (via is None and random.Random(f"{SEED}|main|{res['id']}").random() < 0.1)
        res["via"] = "seal" if pkg.get("seal") else ("main" if via_main else "validate")
        try:
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                if pkg.get("seal"):
                    from lusmid.seal import SealError, seal_set
                    try:
                        seal_set(target, os.path.join(base, "dev_out"), os.path.join(base, "test_out"))
                        res.update(outcome="ok", exit=0, seal="sealed")
                    except SealError as e:
                        res.update(outcome="ok", exit=3, seal="SealError", message=str(e)[:300])
                    if CAUGHT:
                        res.update(outcome="internal_error", **{k: CAUGHT[0][k] for k in ("where", "exc", "msg", "loc")})
                    return res
                if via_main:
                    argv = ["validate", target, "--out", out_dir]
                    if qms:
                        argv += ["--qms-index", qms]
                    if custody:
                        argv += ["--custody-env", custody]
                    if pkg.get("verify_release"):
                        argv += ["--verify-release"]
                    code = main(argv)
                    with open(os.path.join(out_dir, "conformance_report.json"), encoding="utf-8") as f:
                        rep = json.load(f)
                else:
                    rep, code = validate(target, qms_index=qms, custody_env=custody, out=out_dir,
                                         verify_release=bool(pkg.get("verify_release")))
                stdout.flush()
        except Exception as e:  # noqa: BLE001  (a traceback the user would see)
            res.update(outcome="crash_traceback", exc=type(e).__name__, msg=str(e)[:300],
                       loc=_frame_loc(e.__traceback__))
            return res
        res["exit"] = code
        statuses = {}
        internal = []
        for c in rep.get("checks", []):
            statuses[c["status"]] = statuses.get(c["status"], 0) + 1
            if str(c.get("reason", "")).startswith("internal error"):
                internal.append(c["id"])
        res["statuses"] = statuses
        res["level_confirmed"] = rep.get("level_confirmed")
        res["descriptor_error"] = bool(rep.get("descriptor_error"))
        res["fails"] = sorted(c["id"] for c in rep.get("checks", []) if c["status"] == "fail")
        if one:
            name = case["file"].rsplit("/", 1)[-1]
            res["named"] = any(name in (f.get("where", "") + " " + f.get("message", ""))
                               for c in rep.get("checks", []) for f in c.get("findings", [])
                               if f["severity"] in "EW") \
                or (res["descriptor_error"] and case["file"] == "datapackage.json")
        st = rep.get("set") or {}
        bp = [p for p in (st.get("binding_problems") or []) if "internal error" in str(p)]
        if CAUGHT:
            first = CAUGHT[0]
            res.update(outcome="internal_error", where=first["where"], exc=first["exc"], msg=first["msg"],
                       loc=first["loc"], caught=CAUGHT[:5])
        elif internal or bp:
            res.update(outcome="internal_error", where=",".join(internal) or "set block", msg=(bp or [""])[0])
        elif code == 3 and res["descriptor_error"] and rep.get("level_confirmed") == 0:
            res["outcome"] = "descriptor_parse_exit3"
        elif code not in (0, 1, 2):
            res.update(outcome="bad_exit", msg=f"exit {code} without a descriptor-parse error")
        else:
            res["outcome"] = "ok"
        if keep_report:
            res["report"] = rep
        return res
    finally:
        res["seconds"] = round(time.time() - t0, 2)
        shutil.rmtree(base, ignore_errors=True)


def family(kind):
    for pre in ("json_root_", "json_unicode_", "json_num_", "csv_unicode_", "csv_num_"):
        if kind.startswith(pre):
            return pre.rstrip("_")
    return kind


# --------------------------------------------------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------------------------------------------------
# Crashes the sweep found, fixed in P50 (the final sweep shows none of them). Kept here so the results file lists them.
def _fx(area, where, inp, crash, fix, test):
    return dict(area=area, where=where, input=inp, crash=crash, fix=fix, test=test)


T = "tests/test_p50_input_sweep.py::"
FIXED = [
    _fx("CLI console", "cli.py:135 print_summary", "any finding quoting an emoji, a combining accent or a lone "
        "surrogate, printed to a cp1252 stream (`lusmid validate ... > file` on Windows)", "traceback "
        "UnicodeEncodeError (31 runs of the first quick sweep)", "every CLI line goes through cli._print, which "
        "writes unencodable characters as backslash escapes", T + "test_console_summary_survives_text_the_console_"
        "cannot_encode"),
    _fx("report", "canonical.py:14 es_number / canonical.py:75 canonical_bytes, from report.build_report",
        "NaN, Infinity or a lone surrogate in qms_index.meta.json (echoed into the report)", "traceback ValueError "
        "/ UnicodeEncodeError while hashing the report (report_sha256)", "report.report_safe writes such values as "
        "text before the report is hashed and written", T + "test_report_is_written_when_the_qms_meta_holds_nan_or_"
        "a_lone_surrogate"),
    _fx("Level 1 hashes", "checks/p1_hashes.py:107 hash_01, :128 view_01; checks/l2_catalogue.py:443 odcs_01",
        "datapackage.json holding -Infinity, 1e400 (read as Infinity) or a lone surrogate",
        "internal error ValueError / UnicodeEncodeError in P1-HASH-01, P1-VIEW-01, P1-ODCS-01 (exit 3)",
        "E finding \"datapackage.json has no RFC 8785 canonical form ... (R5-08)\"; canonical._check names a lone "
        "surrogate", T + "test_descriptor_without_rfc8785_form_fails_hash_checks, test_odcs_packagehash_without_"
        "rfc8785_form_is_a_finding"),
    _fx("Croissant", "checks/p1_croissant.py:158 crs_01", "a Table Schema field name that is an object",
        "internal error TypeError (unhashable dict) in P1-CRS-01", "only string field names are compared "
        "(P1-DP-01 reports the type)", T + "test_croissant_check_with_a_non_string_schema_field_name"),
    _fx("Croissant", "checks/p1_croissant.py:165 crs_01 (also :78 ids, :126 fids)", "croissant.json extract.column "
        "NaN, or a list/object @id", "internal error TypeError (float < str, unhashable) in P1-CRS-01",
        "E \"extract.column must be a column name\"; a non-string @id is an E; _ref_id returns strings only",
        T + "test_croissant_extract_column_that_is_not_a_string"),
    _fx("Level 2 dictionary", "checks/l2_versions.py:191 dic_01", "datapackage.json listing one table twice",
        "internal error StopIteration in P1-DIC-01", "E \"dictionary.csv has N rows, the schemas have M fields: a "
        "table or field is listed more than once\"", T + "test_dictionary_check_with_a_table_listed_twice"),
    _fx("evidence JSON reader", "checks/l2_catalogue.py:474 _r5_21_content; checks/l2_gmp_records.py:823 rel_01; "
        "views_l2.py:429 provenance_source_systems", "quality.json, release_ref.json or provenance.json whose root "
        "is an array, a number or a string", "internal error AttributeError (.get) in P1-ODCS-01, P2-REL-01, "
        "P1-ODCS-02", "level2.read_json returns no object and the problem \"<file> holds a JSON array, not a JSON "
        "object\" for every evidence file (one reader, all levels)", T + "test_evidence_json_that_is_not_an_object"),
    _fx("release", "checks/l2_gmp_records.py:854 rel_01 (content_sha256)", "the bound pre-release "
        "conformance_report.json holding -Infinity", "internal error ValueError in P2-REL-01", "E \"the pre-release "
        "report ... has no RFC 8785 canonical form\"", T + "test_release_check_with_nan_in_the_bound_report"),
    _fx("CSV reader", "tables.py:129 _read_csv (and every csv.reader)", "a CSV cell of 1 MB", "no crash, but every "
        "table check reported the valid file unreadable (\"field larger than field limit (131072)\")",
        "csv.field_size_limit(2**31 - 1) set once in tables.py", T + "test_csv_cell_of_one_megabyte_is_read"),
    _fx("Croissant view", "croissant.py:100 and :107 all_licences (also :116, :139, :175, :184)", "`lusmid` that is "
        "a string, `lusmid.licences` or `contributors` that is a number", "internal error AttributeError / "
        "TypeError in P1-CRS-01", "croissant._lusmid and _items ignore values of the wrong type (P1-DP-01 fails)",
        T + "test_descriptor_value_of_the_wrong_type_is_a_finding_not_a_crash"),
    _fx("Level 1 package", "checks/p1_package.py:197 role_01", "a resource `lusmid:role` that is a list",
        "internal error TypeError (unhashable list) in P1-ROLE-01", "a non-string role is reported as not one of "
        "the roles", T + "test_descriptor_value_of_the_wrong_type_is_a_finding_not_a_crash"),
    _fx("Level 1 licences", "checks/p1_package.py:128 and :130 _licence_entries", "`lusmid.licences` or `licenses` "
        "that is a number", "internal error TypeError (not iterable) in P1-LIC-01", "only arrays are iterated "
        "(P1-DP-01 reports the type)", T + "test_descriptor_value_of_the_wrong_type_is_a_finding_not_a_crash"),
    _fx("Level 1 tables", "checks/p1_tables.py:113, :171 dp_02, :269 _foreign_keys; checks/l2_catalogue.py:467 "
        "_r5_21_content", "a resource name (or ODCS schema object name) that is an object or array",
        "internal error TypeError (unhashable dict) in P1-DP-02 and P1-ODCS-01", "p1_tables._rname keys a "
        "non-string name by its JSON text (a foreign key never resolves to it); the ODCS check matches string "
        "names only and iterates arrays only", T + "test_descriptor_value_of_the_wrong_type_is_a_finding_not_a_crash"),
    _fx("lineage (ALCOA+)", "checks/l2_gmp_alcoa.py:147 lineage_sources", "provenance.json with an object as a "
        "generated entity's sha256", "internal error TypeError (unhashable dict) in P2-MAN-01 (applies)",
        "entities and hashes that are not strings link nothing; used/generated that are not arrays are skipped",
        T + "test_provenance_entity_hash_of_the_wrong_type"),
    _fx("canonical hash", "hashing.py:27 hash_form (called from cli.validate)", "`resources: true` in "
        "datapackage.json", "traceback TypeError (not iterable), no report", "hash_form and every "
        "`desc.get(\"resources\") or []` use package.resource_list (a list or [])", T + "test_descriptor_"
        "resources_that_is_not_a_list"),
    _fx("evidence JSON reader", "level3c.py:149 id_list_sha256 (P3C-IND-01)", "custody.json with a lone "
        "\\udc00 escape in an ID", "internal error UnicodeEncodeError in P3C-IND-01", "level2.read_json treats a "
        "lone surrogate anywhere in an evidence JSON file as not valid UTF-8 JSON and names the path",
        T + "test_evidence_json_with_a_lone_surrogate_is_unreadable_not_a_crash"),
    _fx("versions", "versions.py:123 _refs (P1-VER-01)", "evidence/refs.json with `refs` a number", "internal error "
        "TypeError (not iterable) in P1-VER-01", "only arrays are iterated; fields, foreignKeys and missingValues "
        "of the wrong type are skipped in the snapshot", T + "test_version_snapshot_with_refs_of_the_wrong_type"),
]


def _pool_init(src):
    if src not in sys.path:
        sys.path.insert(0, src)
    os.environ.setdefault("PYTHONHASHSEED", "0")


def run_all(cases, workers):
    if workers <= 1:
        return [run_case(c) for c in cases]
    import multiprocessing as mp
    ctx = mp.get_context("spawn")
    out = []
    with ctx.Pool(workers, initializer=_pool_init, initargs=(SRC,), maxtasksperchild=200) as pool:
        seen = set()
        for i, r in enumerate(pool.imap_unordered(run_case, cases, chunksize=2)):
            out.append(r)
            if r["outcome"] not in ("ok", "descriptor_parse_exit3"):
                g = (r["outcome"], r.get("exc"), r.get("loc"), r.get("where"))
                if g not in seen:
                    seen.add(g)
                    print(f"  CRASH {r['outcome']} {r.get('exc')} at {r.get('loc')} in {r.get('where')}: {r['id']}: "
                          f"{r.get('msg') or r.get('error')}", flush=True)
            if (i + 1) % 250 == 0:
                bad = sum(1 for x in out if x["outcome"] not in ("ok", "descriptor_parse_exit3"))
                print(f"  {i + 1}/{len(cases)} cases, {bad} crash(es)", flush=True)
    return sorted(out, key=lambda r: r["case"])


def summarise(results, seconds, args, n_cases):
    def count(key):
        d = {}
        for r in results:
            k = r[key]
            e = d.setdefault(k, {"cases": 0, "ok": 0, "descriptor_parse_exit3": 0, "crash": 0, "exit": {},
                                 "named": 0})
            e["cases"] += 1
            if r["outcome"] in ("ok", "descriptor_parse_exit3"):
                e[r["outcome"]] += 1
            else:
                e["crash"] += 1
            if "exit" in r:
                e["exit"][str(r["exit"])] = e["exit"].get(str(r["exit"]), 0) + 1
            e["named"] += 1 if r.get("named") else 0
        return dict(sorted(d.items()))

    crashes = [r for r in results if r["outcome"] not in ("ok", "descriptor_parse_exit3")]
    groups = {}
    for r in crashes:
        g = groups.setdefault(f"{r['outcome']} {r.get('exc', '')} at {r.get('loc')} in {r.get('where')}",
                              {"count": 0, "examples": []})
        g["count"] += 1
        if len(g["examples"]) < 3:
            g["examples"].append({k: r.get(k) for k in ("id", "where", "msg")})
    statuses = {}
    for r in results:
        for s, n in (r.get("statuses") or {}).items():
            statuses[s] = statuses.get(s, 0) + n
    return {
        "suite": "LUSMID P50 input sweep (FICTIONAL packages; a self-check robustness test, not a certification)",
        "mode": "quick" if args.quick else "full",
        "seed": SEED,
        "workers": args.workers,
        "cases": n_cases,
        "seconds": round(seconds, 1),
        "outcomes": {o: sum(1 for r in results if r["outcome"] == o) for o in sorted({r["outcome"] for r in results})},
        "check_statuses_total": dict(sorted(statuses.items())),
        "by_level": count("level"),
        "by_package": count("pkg"),
        "by_family": count("family"),
        "by_mode": count("mode"),
        "crash_groups": groups,
        "fixed_in_p50": FIXED,
        "slowest": sorted(({"id": r["id"], "seconds": r["seconds"]} for r in results),
                          key=lambda x: -x["seconds"])[:10],
        "results": results,
    }


def write_md(s, path):
    L = []
    L.append("# P50 input sweep results")
    L.append("")
    L.append("FICTIONAL packages only. Made by `scripts/input_sweep.py` "
             f"({'--quick' if s['mode'] == 'quick' else 'full sweep'}, seed {s['seed']}, {s['workers']} workers): "
             f"{s['cases']} runs in {s['seconds'] / 60:.1f} minutes. A run is one input mutation of one file of a "
             "good package, then `lusmid validate` (or `lusmid seal`). A robustness test of the self-check tool, "
             "not a certification. The raw data is `build/input_sweep_results.json`.")
    L.append("")
    L.append("**Outcomes.** " + ", ".join(f"{k}: {v}" for k, v in s["outcomes"].items()) +
             ". `ok` = the run ended with a report and exit 0, 1 or 2 (seal: a sealed set or a SealError message); "
             "`descriptor_parse_exit3` = datapackage.json could not be read as a JSON object, so the report has a "
             "`descriptor_error` and the R15-06 exit code 3 for a descriptor-parse error (spec_issues_P50.md P50-1); "
             "anything else is a crash.")
    L.append("")
    L.append("Check statuses over all runs: " + ", ".join(f"{k} {v}" for k, v in s["check_statuses_total"].items())
             + ".")
    L.append("")
    for title, key, col in (("Per level", "by_level", "Level"), ("Per package", "by_package", "Package"),
                            ("Per mutation kind", "by_family", "Kind"), ("Per hash mode", "by_mode", "Mode")):
        L.append(f"## {title}")
        L.append("")
        L.append(f"| {col} | Runs | ok | descriptor-parse exit 3 | Crashes | Exit codes | Mutated file named in a finding |")
        L.append("|---|---|---|---|---|---|---|")
        for k, e in s[key].items():
            ex = ", ".join(f"{c}: {n}" for c, n in sorted(e["exit"].items()))
            L.append(f"| {k} | {e['cases']} | {e['ok']} | {e['descriptor_parse_exit3']} | {e['crash']} | {ex} | "
                     f"{e['named']} |")
        L.append("")
    L.append("## Crashes in this run")
    L.append("")
    if not s["crash_groups"]:
        L.append("None: every run ended with a report and an exit code (or a SealError message).")
    else:
        L.append("| Crash | Runs | Example |")
        L.append("|---|---|---|")
        for g, e in s["crash_groups"].items():
            L.append(f"| {g} | {e['count']} | {e['examples'][0]['id']}: {e['examples'][0].get('msg') or ''} |")
    L.append("")
    L.append("## Crashes found and fixed in P50")
    L.append("")
    L.append("| # | Area | Where (file:line before the fix) | Input | Crash | Fix | Regression test |")
    L.append("|---|---|---|---|---|---|---|")
    for i, f in enumerate(s["fixed_in_p50"], 1):
        L.append(f"| {i} | {f['area']} | {f['where']} | {f['input']} | {f['crash']} | {f['fix']} | {f['test']} |")
    L.append("")
    L.append("## How the sweep samples")
    L.append("")
    L.append(__doc__.split("Sampling (deterministic", 1)[1].split("Usage:", 1)[0].strip().replace("\n", " ")
             .join(["Sampling (deterministic", ""]))
    L.append("")
    L.append("Slowest runs: " + "; ".join(f"{x['id']} {x['seconds']} s" for x in s["slowest"][:5]) + ".")
    L.append("")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(L))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--quick", action="store_true", help="one case per package and mutation kind")
    ap.add_argument("--workers", type=int, default=min(6, os.cpu_count() or 1))
    ap.add_argument("--only", nargs="*", help="package ids")
    ap.add_argument("--kind", nargs="*", help="only these mutation kinds (prefix match)")
    ap.add_argument("--limit", type=int, default=0, help="run only the first N cases")
    ap.add_argument("--list", action="store_true", help="count the cases and stop")
    ap.add_argument("--no-write", action="store_true", help="do not write the results files")
    a = ap.parse_args(argv)
    cases = all_cases(quick=a.quick, only=set(a.only) if a.only else None)
    if a.kind:
        cases = [c for c in cases if any(c["kind"].startswith(k) for k in a.kind)]
    if a.limit:
        cases = cases[: a.limit]
    if a.list:
        by = {}
        for c in cases:
            by[c["pkg"]] = by.get(c["pkg"], 0) + 1
        print(json.dumps(by, indent=1), len(cases))
        return 0
    print(f"P50 input sweep: {len(cases)} runs on {a.workers} worker(s)", flush=True)
    t0 = time.time()
    results = run_all(cases, a.workers)
    secs = time.time() - t0
    s = summarise(results, secs, a, len(cases))
    print(f"done in {secs / 60:.1f} min: " + ", ".join(f"{k} {v}" for k, v in s["outcomes"].items()))
    for g, e in s["crash_groups"].items():
        print(f"  {e['count']:5d}  {g}\n         e.g. {e['examples'][0]['id']}: {e['examples'][0].get('msg')}")
    if not a.no_write:
        with open(os.path.join(ROOT, "build", "input_sweep_results.json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(s, f, indent=1, ensure_ascii=True)
            f.write("\n")
        write_md(s, os.path.join(ROOT, "build", "INPUT_SWEEP_RESULTS.md"))
    return 1 if s["crash_groups"] else 0


if __name__ == "__main__":
    sys.exit(main())
