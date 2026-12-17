"""Level 2 checks P1-VER-01 (R14-05, R14-06) and P1-DIC-01 (R5-31) (spec 4.5). Owner: P19.

P1-VER-01 compares the package with the previous frozen version: the folder given with --previous, or else the
frozen version with the same `name` and the latest earlier `lusmid.created_at` found next to the package folder
(R14-05). With no earlier version (a first version) there is nothing to compare and the check passes; the report
says so in level_notes. The comparison itself is lusmid.versions.compare (also behind `lusmid diff`).
"""
import csv
import io
import os

from .. import tables, versions
from ..hashing import DICTIONARY_COLUMNS
from ..registry import Finding, NotRun, check

MAX_FINDINGS = 25


# ---- P1-VER-01 ----------------------------------------------------------------------------------------------

def _frozen_candidates(pkg):
    """Folders next to the package that hold an earlier frozen version of the same package (R14-05)."""
    parent = os.path.dirname(pkg.root)
    name = (pkg.descriptor or {}).get("name")
    now = versions.parse_time(pkg.lusmid.get("created_at"))
    if not name or now is None or not os.path.isdir(parent):
        return []
    out = []
    for entry in sorted(os.listdir(parent)):
        full = os.path.join(parent, entry)
        if os.path.normcase(os.path.abspath(full)) == os.path.normcase(pkg.root):
            continue
        dp = os.path.join(full, "datapackage.json")
        if not os.path.isfile(dp):
            continue
        try:
            snap = versions.snapshot(full)
        except (ValueError, OSError):
            continue
        m = snap["meta"]
        t = versions.parse_time(m.get("created_at"))
        if m.get("name") == name and m.get("frozen") is True and t is not None and t < now:
            out.append((t, entry, full, snap))
    return out


def _previous(pkg, opts):
    """(snapshot, label, how) of the previous frozen version, or (None, None, None) when there is none."""
    given = getattr(opts, "previous", None)
    if given:
        # CC-02 (R15-08a): messages never carry the folder name; the report records it in options.previous
        label = "(--previous, folder in options.previous)"
        try:
            snap = versions.snapshot(given)
        except (ValueError, OSError) as e:
            raise NotRun(f"--previous: the folder given (options.previous) is not a readable LUSMID package: "
                         f"{versions.unreadable(given, e)}")
        return snap, label, "given"
    # P53-A5: a candidate found next to the package that does not match its own hashes is skipped with a note (it
    # is not a frozen version, R14-06), so an edited copy in the same folder cannot block the level. The folder
    # used and the folders skipped are recorded in the report's options (previous_found).
    found, skipped = [], []
    for cand in _frozen_candidates(pkg):
        problems = versions.integrity_problems(cand[3])
        if problems:
            skipped.append(cand[1])
            _note(opts, f"P1-VER-01 skipped a folder next to the package (listed in options.previous_found.skipped): "
                        f"it claims to be an earlier frozen version "
                        f"of {pkg.descriptor.get('name')!r} but does not match its own hashes, so it is no frozen "
                        f"version (R14-06): {'; '.join(problems[:3])}")
            continue
        found.append(cand)
    best = max(found, key=lambda x: (x[0], x[1])) if found else None
    try:
        opts.previous_found = {"searched": "the folder that holds the package folder (R14-05)",
                               "used": best[1] if best else None, "skipped": sorted(skipped)}
    except AttributeError:
        pass
    if best is None:
        return None, None, None
    t, entry, full, snap = best
    return snap, "(found next to the package, folder in options.previous_found.used)", "found"


def _note(opts, text):
    notes = getattr(opts, "level_notes", None)
    if isinstance(notes, list) and text not in notes:
        notes.append(text)


@check("P1-VER-01", "Schema diff against the previous frozen version: breaking changes need a MAJOR increase "
                    "(R14-05)", level=2)
def ver_01(pkg, opts):
    prev, label, how = _previous(pkg, opts)
    if prev is None:
        _note(opts, "P1-VER-01: no previous frozen version was given (--previous) or found next to the package "
                    "folder; nothing was compared (first version, R14-05)")
        return []
    pm = prev["meta"]
    if pm.get("frozen") is not True:
        raise NotRun(f"the previous version {label} is not a frozen version (lusmid.frozen is not true); P1-VER-01 compares "
                     "with the previous frozen version (R14-05)")
    problems = versions.integrity_problems(prev)
    if problems:
        raise NotRun(f"previous version {label} does not match its own hashes, so it cannot be the comparison "
                     f"base (frozen versions never change, R14-06): {'; '.join(problems[:5])}")
    cur = versions.snapshot(pkg.root)
    cm = cur["meta"]
    t_prev, t_cur = versions.parse_time(pm.get("created_at")), versions.parse_time(cm.get("created_at"))
    if t_prev is not None and t_cur is not None and not t_prev < t_cur:
        raise NotRun(f"previous version {label} has created_at {pm.get('created_at')}, not earlier than this "
                     f"package's {cm.get('created_at')}; give the previous frozen version (R14-05)")
    if how == "found":
        _note(opts, f"P1-VER-01 compared with the earlier frozen version found next to the package (folder in "
                    f"options.previous_found.used; dataset_version {pm.get('dataset_version')}, created_at "
                    f"{pm.get('created_at')}; R14-05)")
    out = []
    where = "datapackage.json lusmid.dataset_version"
    if pm.get("name") != cm.get("name"):
        out.append(Finding("W", f"previous version {label} has package name {pm.get('name')!r}, this package "
                                f"{cm.get('name')!r}: check that it is the previous version (R14-05)", where))
    old_v, new_v = pm.get("dataset_version"), cm.get("dataset_version")
    for v, who in ((old_v, f"previous version {label}"), (new_v, "this package")):
        if versions.parse_version(v) is None:
            out.append(Finding("E", f"dataset_version {v!r} of {who} is not SemVer, so the version step cannot be "
                                    "checked (R14-05)", where))
    if any(f.severity == "E" for f in out):
        return out
    c = versions.compare(prev, cur)
    step = c["version"]["step"]
    vtxt = f"{old_v} -> {new_v}"
    if step == "lower":
        out.append(Finding("E", f"dataset_version goes down from the previous frozen version ({vtxt}) (R14-05)",
                           where))
        return out
    major = [x["change"] for x in c["changes"] if x["level"] == "major"]
    minor = [x["change"] for x in c["changes"] if x["level"] == "minor"]
    review = [x["change"] for x in c["changes"] if x["level"] == "review"]
    if step != "major":
        for ch in major[:MAX_FINDINGS]:
            out.append(Finding("E", f"{ch} without a MAJOR version increase ({vtxt}) (R14-05)", where))
        if len(major) > MAX_FINDINGS:
            out.append(Finding("E", f"{len(major) - MAX_FINDINGS} more changes need a MAJOR version increase "
                                    "(R14-05)", where))
    if step not in ("major", "minor"):
        for ch in minor[:MAX_FINDINGS]:
            out.append(Finding("W", f"{ch} without at least a MINOR version increase ({vtxt}) (R14-05)", where))
    if step == "none" and c["content_changed"] and pm.get("frozen") is True and cm.get("frozen") is True:
        out.append(Finding("E", f"same dataset_version {new_v} as the previous frozen version {label}, but the "
                                "content differs: a frozen version never changes; give the new content a new "
                                "version (R14-06, R14-05)", where))
    for ch in review[:MAX_FINDINGS]:
        out.append(Finding("W", f"{ch}: R14-05 does not classify this change; a person decides whether it is "
                                f"breaking ({vtxt})", where))
    return out


# ---- P1-DIC-01 ----------------------------------------------------------------------------------------------

DICTIONARY = "dictionary.csv"


def _expected(pkg):
    """[(table, field)] in descriptor and schema order, over the tables dictionary.csv describes (R5-31)."""
    out = []
    for r, sch in tables.table_resources(pkg):
        for f in (sch or {}).get("fields") or []:
            if isinstance(f, dict):
                out.append((str(r.get("name", "")), str(f.get("name", ""))))
    return out


@check("P1-DIC-01", "dictionary.csv lists exactly the schema fields, in schema order (R5-31)", level=2)
def dic_01(pkg, opts):
    if not pkg.exists(DICTIONARY):
        return [Finding("E", "dictionary.csv not found: it is required from Level 2 and generated by lusmid build "
                             "(R5-31, L2-5)", DICTIONARY)]
    try:
        with open(pkg.path(DICTIONARY), "rb") as f:
            text = f.read().decode("utf-8-sig")
        rows = list(csv.reader(io.StringIO(text, newline=""), strict=True))
    except (UnicodeDecodeError, csv.Error) as e:
        return [Finding("E", f"dictionary.csv cannot be read as UTF-8 CSV: {e} (R5-31)", DICTIONARY)]
    if not rows:
        return [Finding("E", "dictionary.csv is empty (R5-31)", DICTIONARY)]
    header, body = rows[0], rows[1:]
    out = []
    if header != DICTIONARY_COLUMNS:
        out.append(Finding("E", "dictionary.csv columns must be exactly, in this order: "
                                f"{', '.join(DICTIONARY_COLUMNS)} (R5-31); found {', '.join(header)}", DICTIONARY))
    if "table" not in header or "field" not in header:
        return out
    ti, fi = header.index("table"), header.index("field")
    pi = header.index("position") if "position" in header else None
    actual = [(r[ti] if ti < len(r) else "", r[fi] if fi < len(r) else "") for r in body]
    expected = _expected(pkg)
    exp_set, act_set = set(expected), set(actual)
    n = 0
    for t, f in expected:
        if (t, f) not in act_set and n < MAX_FINDINGS:
            out.append(Finding("E", f"schema field {t}.{f} is missing from dictionary.csv (R5-31)", DICTIONARY))
            n += 1
    seen = set()
    for i, (t, f) in enumerate(actual, start=2):
        if (t, f) not in exp_set and n < MAX_FINDINGS:
            out.append(Finding("E", f"row {i} lists {t}.{f}, which is not a field of the schema (R5-31)", DICTIONARY))
            n += 1
        elif (t, f) in seen and n < MAX_FINDINGS:
            out.append(Finding("E", f"row {i} lists {t}.{f} a second time (R5-31)", DICTIONARY))
            n += 1
        seen.add((t, f))
    if n == 0 and actual != expected:  # same fields, once each: then the order differs
        k = next((i for i, (a, b) in enumerate(zip(actual, expected)) if a != b), None)
        if k is None:  # P50: the rows match the start of the schema order, but a table is listed twice in the descriptor
            out.append(Finding("E", f"dictionary.csv has {len(actual)} rows, the schemas have {len(expected)} fields: "
                                    "a table or field is listed more than once in datapackage.json (R5-31)",
                               DICTIONARY))
        else:
            a, b = actual[k], expected[k]
            out.append(Finding("E", f"dictionary.csv is not in schema order: row {k + 2} lists {a[0]}.{a[1]}, the "
                                        f"schema has {b[0]}.{b[1]} there (R5-31)", DICTIONARY))
    if pi is not None:
        pos, count = {}, {}
        for t, f in expected:
            count[t] = count.get(t, 0) + 1
            pos[(t, f)] = count[t]
        for i, r in enumerate(body, start=2):
            key = actual[i - 2]
            want = pos.get(key)
            got = r[pi] if pi < len(r) else ""
            if want is not None and got != str(want) and n < MAX_FINDINGS:
                out.append(Finding("E", f"row {i}: position of {key[0]}.{key[1]} is {got!r}, its place in the schema "
                                        f"is {want} (R5-31)", DICTIONARY))
                n += 1
    return out
