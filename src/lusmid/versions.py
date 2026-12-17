"""Version comparison: `lusmid diff` (spec 6.10 R6-17) and the comparison behind P1-VER-01 (R14-05, R14-06). Owner: P19.

diff(old_root, new_root) compares two package folders and returns a JSON-able dict for filing in change
control: package metadata, schemas (tables and fields), file hashes, evidence pointers, the version step and the
version step the changes call for under R14-05. Deterministic: no run time and no absolute paths in the output.

R14-05 classification used here (build decisions in build/spec_issues_P19.md):
  major   a table removed or renamed; a field removed or renamed; fields reordered or a new field inserted before
          existing ones; an incompatible type change; a primary-key change
  minor   a new table; new trailing fields; a new non-table file; a compatible type tightening (string -> any
          type, number -> integer) where every value of the previous version parses under the new type
  build   a content change (data or metadata hashes) with no schema change
  review  changes R14-05 does not classify but a person should look at: a unit or currency change, a
          foreign-key change, a removed non-table file
ADS-1 alias keys (x_unit, x_currency, x_vocabulary, x_entity) count as their lusmid: keys (R5-10, R14-03).
"""
import datetime as dt
import json
import os
import re

from . import __version__, hashing, tables, values
from .canonical import sha256_file
from .package import load

SEMVER = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
                    r"(?:-((?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*)(?:\.(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*))*))?"
                    r"(?:\+([0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*))?$")
ALIASES = {"lusmid:unit": "x_unit", "lusmid:currency": "x_currency", "lusmid:vocabulary": "x_vocabulary",
           "lusmid:entity": "x_entity"}
LEVELS = ("major", "minor", "build", "review")


# ---- SemVer (R14-05) -------------------------------------------------------------------------------------

def parse_version(s):
    """{major, minor, patch, pre, build} or None when `s` is not SemVer 2.0.0."""
    m = SEMVER.match(str(s)) if isinstance(s, str) else None
    if not m:
        return None
    return {"major": int(m.group(1)), "minor": int(m.group(2)), "patch": int(m.group(3)),
            "pre": m.group(4) or "", "build": m.group(5) or ""}


def _pre_key(pre):
    if not pre:
        return (1,)  # a version without pre-release ranks higher (SemVer item 11)
    parts = []
    for p in pre.split("."):
        parts.append((0, int(p), "") if p.isdigit() else (1, 0, p))
    return (0, tuple(parts), len(parts))


def precedence(v):
    """Sort key; build metadata is ignored (SemVer item 10)."""
    return (v["major"], v["minor"], v["patch"], _pre_key(v["pre"]))


def version_step(old, new):
    """'major', 'minor', 'patch', 'pre-release', 'build', 'none', 'lower' or 'invalid'."""
    a, b = parse_version(old), parse_version(new)
    if a is None or b is None:
        return "invalid"
    if precedence(b) < precedence(a):
        return "lower"
    if b["major"] > a["major"]:
        return "major"
    if b["minor"] > a["minor"]:
        return "minor"
    if b["patch"] > a["patch"]:
        return "patch"
    if precedence(b) > precedence(a):
        return "pre-release"
    return "build" if str(new) != str(old) else "none"


def parse_time(s):
    if not isinstance(s, str):
        return None
    try:
        t = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else None


# ---- package snapshot -------------------------------------------------------------------------------------

def _key(f, k):
    """Value of a lusmid: field key, or of its ADS-1 alias (R14-03)."""
    if k in f:
        return f[k]
    return f.get(ALIASES.get(k, ""), None)


def _norm_pk(pk):
    if isinstance(pk, str):
        return [pk]
    return [str(x) for x in pk] if isinstance(pk, list) else []


def _fields(sch):
    out = []
    fields = sch.get("fields")
    for f in fields if isinstance(fields, list) else []:  # P50: a wrong type is P1-DP-01's finding
        if not isinstance(f, dict):
            continue
        out.append({"name": str(f.get("name")), "type": str(f.get("type") or "any"),
                    "format": f.get("format") or "default", "unit": _key(f, "lusmid:unit"),
                    "currency": _key(f, "lusmid:currency"), "constraints": f.get("constraints") or {},
                    "categories": f.get("categories"), "def": f})
    return out


def _refs(pkg):
    if not pkg.exists("evidence/refs.json"):
        return {}
    try:
        with open(pkg.path("evidence/refs.json"), encoding="utf-8") as f:
            d = json.load(f)
    except (ValueError, UnicodeDecodeError):
        return {}
    out = {}
    items = d.get("refs") if isinstance(d, dict) else None
    for p in items if isinstance(items, list) else []:  # P50: `refs: 3.5` is a schema error, not a crash
        if isinstance(p, dict) and p.get("ref_id"):
            out[str(p["ref_id"])] = p
    return out


def unreadable(root, e):
    """Why snapshot(root) failed, without the folder name or path (R15-08a: no report message carries it)."""
    if isinstance(e, OSError):
        return type(e).__name__
    return str(e).removeprefix(os.path.basename(os.path.abspath(root)) + ": ")


def snapshot(root):
    """Everything the comparison needs from one package folder. Raises ValueError for a folder that is not a
    readable LUSMID package."""
    pkg = load(root)
    if pkg.descriptor is None:
        raise ValueError(f"{os.path.basename(os.path.abspath(root))}: {pkg.descriptor_error}")
    desc, lb = pkg.descriptor, pkg.lusmid
    tabs, files, views = {}, {}, {}
    for r in pkg.resources:
        path = str(r.get("path", ""))
        if r.get("lusmid:role") == "view":
            views[path] = str(r.get("hash", ""))
            continue
        files[path] = {"hash": str(r.get("hash", "")), "role": r.get("lusmid:role")}
        if tables.is_table(r):
            sch = tables.table_schema(pkg, r) or {}
            tabs[str(r.get("name"))] = {"path": path, "resource": r, "fields": _fields(sch),
                                        "primary_key": _norm_pk(sch.get("primaryKey")),
                                        "foreign_keys": sch.get("foreignKeys") if isinstance(
                                            sch.get("foreignKeys"), list) else [],
                                        "missing": sch.get("missingValues", [""])}
    try:
        canon = hashing.canonical_hash(desc)
    except (ValueError, TypeError):
        canon = None
    meta = {k: lb.get(k) for k in ("dataset_version", "created_at", "frozen", "package_hash", "level_claimed",
                                    "profiles", "record_class", "access", "spec", "regulatory_baseline",
                                    "personal_data")}
    meta.update(name=desc.get("name"), title=desc.get("title"), canonical_hash=canon)
    return {"pkg": pkg, "meta": meta, "tables": tabs, "files": files, "views": views, "refs": _refs(pkg)}


def integrity_problems(snap):
    """R14-06: a frozen version never changes. Problems when the folder no longer matches its own hashes."""
    out = []
    m, pkg = snap["meta"], snap["pkg"]
    if m.get("package_hash") and m.get("canonical_hash") and m["package_hash"] != m["canonical_hash"]:
        out.append("lusmid.package_hash does not match the canonical hash of its datapackage.json")
    for path, f in sorted(snap["files"].items()):
        h = f["hash"]
        if not h.startswith("sha256:"):
            continue
        if not pkg.exists(path):
            out.append(f"{path} is missing")
        elif sha256_file(pkg.path(path)) != h[7:].lower():
            out.append(f"{path} no longer matches its sha256")
    return out


# ---- comparison --------------------------------------------------------------------------------------------

def _values_parse(old_snap, table, field_name, new_field):
    """True when every non-missing value of the old column parses under the new field definition."""
    t = old_snap["tables"][table]
    data = tables.read(old_snap["pkg"], t["resource"])
    if data.error:
        return False
    col = data.column(field_name)
    if col is None:
        return False
    missing = set(str(x) for x in (t["missing"] if isinstance(t["missing"], list) else [""]))
    for v in col:
        if v is None or (isinstance(v, str) and v in missing):
            continue
        ok, _, _ = values.parse(new_field, v)
        if not ok:
            return False
    return True


def _tightening(old_type, new_type):
    return old_type == "string" or (old_type == "number" and new_type == "integer")


def _compare_table(name, a, b, old_snap, changes):
    out = {}
    old_names = [f["name"] for f in a["fields"]]
    new_names = [f["name"] for f in b["fields"]]
    removed = [n for n in old_names if n not in new_names]
    added = [n for n in new_names if n not in old_names]
    if removed:
        out["fields_removed"] = removed
    if added:
        out["fields_added"] = added
    if len(removed) == 1 and len(added) == 1 and old_names.index(removed[0]) == new_names.index(added[0]):
        out["likely_renamed"] = {"from": removed[0], "to": added[0]}
        changes.append(("major", f"field {name}.{removed[0]} renamed to {name}.{added[0]}"))
    else:
        for n in removed:
            changes.append(("major", f"field {name}.{n} removed or renamed"))
    common_old = [n for n in old_names if n in new_names]
    common_new = [n for n in new_names if n in old_names]
    if common_old != common_new:
        out["fields_reordered"] = {"from": common_old, "to": common_new}
        changes.append(("major", f"fields of table {name} reordered"))
    if added and "likely_renamed" not in out:
        last_common = max((new_names.index(n) for n in common_new), default=-1)
        for n in added:
            if new_names.index(n) < last_common:
                changes.append(("major", f"field {name}.{n} inserted before existing fields (not trailing)"))
            else:
                changes.append(("minor", f"trailing field {name}.{n} added"))
    fa = {f["name"]: f for f in a["fields"]}
    fb = {f["name"]: f for f in b["fields"]}
    retyped, units, other = [], [], []
    for n in common_new:
        x, y = fa[n], fb[n]
        if x["type"] != y["type"]:
            compatible = _tightening(x["type"], y["type"]) and _values_parse(old_snap, name, n, y["def"])
            retyped.append({"field": n, "from": x["type"], "to": y["type"], "compatible": compatible})
            if compatible:
                changes.append(("minor", f"field {name}.{n} type tightened from {x['type']} to {y['type']}; every "
                                         "previous value parses"))
            else:
                changes.append(("major", f"field {name}.{n} type changed from {x['type']} to {y['type']} "
                                         "(incompatible)"))
        for k in ("unit", "currency"):
            if x[k] != y[k]:
                units.append({"field": n, "key": k, "from": x[k], "to": y[k]})
                changes.append(("review", f"{k} of field {name}.{n} changed from {x[k]!r} to {y[k]!r}"))
        for k in ("format", "constraints", "categories"):
            if x[k] != y[k]:
                other.append({"field": n, "key": k, "from": x[k], "to": y[k]})
    if retyped:
        out["fields_retyped"] = retyped
    if units:
        out["units_changed"] = units
    if other:
        out["field_definitions_changed"] = other
    if a["primary_key"] != b["primary_key"]:
        out["primary_key"] = {"from": a["primary_key"], "to": b["primary_key"]}
        changes.append(("major", f"primary key of table {name} changed from {a['primary_key']} to "
                                 f"{b['primary_key']}"))
    if a["foreign_keys"] != b["foreign_keys"]:
        out["foreign_keys"] = {"from": a["foreign_keys"], "to": b["foreign_keys"]}
        changes.append(("review", f"foreign keys of table {name} changed"))
    if a["path"] != b["path"]:
        out["path"] = {"from": a["path"], "to": b["path"]}
    return out


def compare(old_snap, new_snap):
    """The full comparison (dict) plus the R14-05 classification."""
    changes = []
    ta, tb = old_snap["tables"], new_snap["tables"]
    schema = {"tables_removed": [n for n in ta if n not in tb], "tables_added": [n for n in tb if n not in ta],
              "tables_changed": {}}
    for n in schema["tables_removed"]:
        changes.append(("major", f"table {n} removed or renamed"))
    for n in schema["tables_added"]:
        changes.append(("minor", f"table {n} added"))
    for n in ta:
        if n in tb:
            d = _compare_table(n, ta[n], tb[n], old_snap, changes)
            if d:
                schema["tables_changed"][n] = d
    fa, fb = old_snap["files"], new_snap["files"]
    files = {"added": sorted(p for p in fb if p not in fa), "removed": sorted(p for p in fa if p not in fb),
             "changed": sorted(p for p in fb if p in fa and fa[p]["hash"] != fb[p]["hash"]),
             "unchanged": len([p for p in fb if p in fa and fa[p]["hash"] == fb[p]["hash"]])}
    table_paths = {t["path"] for t in tb.values()} | {t["path"] for t in ta.values()}
    for p in files["added"]:
        if p not in table_paths:
            changes.append(("minor", f"new file {p}"))
    for p in files["removed"]:
        if p not in table_paths:
            changes.append(("review", f"file {p} removed"))
    ra, rb = old_snap["refs"], new_snap["refs"]
    pointers = {"added": sorted(r for r in rb if r not in ra), "removed": sorted(r for r in ra if r not in rb),
                "changed": []}
    for r in sorted(rb):
        if r in ra and ra[r] != rb[r]:
            keys = sorted(k for k in set(ra[r]) | set(rb[r]) if ra[r].get(k) != rb[r].get(k))
            pointers["changed"].append({"ref_id": r, "fields": {k: {"from": ra[r].get(k), "to": rb[r].get(k)}
                                                                for k in keys}})
    ma, mb = old_snap["meta"], new_snap["meta"]
    metadata = {k: {"from": ma.get(k), "to": mb.get(k)} for k in
                ("name", "title", "dataset_version", "created_at", "frozen", "level_claimed", "profiles",
                 "record_class", "access", "spec", "regulatory_baseline", "personal_data")
                if ma.get(k) != mb.get(k)}
    content_changed = (ma.get("canonical_hash") != mb.get("canonical_hash")) or bool(
        files["added"] or files["removed"] or files["changed"])
    if content_changed and not any(lv in ("major", "minor") for lv, _ in changes):
        changes.append(("build", "content changed with no schema change (data refresh or fix)"))
    rank = {"major": 3, "minor": 2, "build": 1}
    required = max((rank.get(lv, 0) for lv, _ in changes), default=0)
    step = version_step(ma.get("dataset_version"), mb.get("dataset_version"))
    return {
        "schema": schema, "files": files, "pointers": pointers, "metadata_changed": metadata,
        "content_changed": content_changed,
        "version": {"from": ma.get("dataset_version"), "to": mb.get("dataset_version"), "step": step},
        "required_step": {3: "major", 2: "minor", 1: "build", 0: "none"}[required],
        "changes": [{"level": lv, "change": c} for lv, c in changes],
    }


def diff(old_root, new_root):
    """`lusmid diff OLD NEW` (R6-17): JSON-able comparison of two versions, for filing in change control."""
    a, b = snapshot(old_root), snapshot(new_root)
    c = compare(a, b)

    def ident(s):
        m = s["meta"]
        return {"name": m.get("name"), "dataset_version": m.get("dataset_version"), "created_at": m.get("created_at"),
                "frozen": m.get("frozen"), "package_hash": m.get("package_hash"),
                "canonical_hash": m.get("canonical_hash"), "integrity_problems": integrity_problems(s)}
    out = {"lusmid_diff": "0.1", "tool": f"lusmid {__version__}",
           "statement": "Self-check comparison produced by software for change control; a person assesses the "
                        "changes. Classification follows spec R14-05.",
           "old": ident(a), "new": ident(b)}
    out.update(c)
    return out
