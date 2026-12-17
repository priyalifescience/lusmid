"""Module C checks, builder A (P44): custody and separation. See build/STAGE4_DESIGN.md section 5 (Builder A).

- P3C-SEP-01  The development package contains no rows and no IDs of the sealed test package (custody run)
              (R6-43, R4-19): record IDs of the split tables, splits.csv, feature hashes of every data table (split
              or not) recomputed against the sealed test rows, evidence files row by row, FileSet index rows (which
              carry record metadata, R5-37), file paths and file bytes, and a search of every listed file
              (build/spec_issues_P49_A.md). CODE01-B: no test manifest in the development package (CC-21, P56b X3 b);
              findings give row numbers and counts, never test record IDs (CC-24, R15-07a)
- P3C-CUS-01  Custody pointers are present and reported as resolved, format-only or attested (R6-44, R6-13)
- P3C-IND-01  The test-access and training/tuning ID lists are access-log exports bound by access_log pointers with
              sha256; the lists do not intersect, or every overlap has a four-eyes pairing record and a QA-approved
              justification (R6-44, Annex 22 draft s.6.5)

Inputs are read through lusmid.level3c (and level2 / level3). The registry runs a P3C check only for a 3+C claim and
scoping only on a development package (R4-19). Only P3C-SEP-01 needs the sealed test package (a custody run,
--custody-env); CUS-01 and IND-01 are decided from the development package alone. Without a QMS index a pointer
cannot be checked: it is reported format-only (or attested) with a warning, never a silent pass. Decisions taken
where the spec or the design is silent: build/spec_issues_P44.md.
"""
import codecs
import io
import json
import os
import re
import zipfile

from .. import level2, level3, level3c
from ..canonical import sha256_bytes
from ..registry import Finding, check
from .l3_splits import _cell, _field, _is_missing, _missing_values, feature_hash, normalise_value, record_hashes
from .l3_use import _gmp_in_scope

CUSTODY = level3c.CUSTODY
SPLITS = level3.SPLITS
MAX_SHOWN = 10
# P3C-SEP-01: every resource listed in datapackage.json (and the descriptor itself) is searched for test record IDs
# (P49-A3): JSON by its string values and keys, Parquet by its cell values and column names, ZIP containers (xlsx,
# docx, ods ...) by their text members, every other file as text (UTF-8 with or without BOM, UTF-16 / UTF-32 with a
# BOM or BOM-less UTF-16, else 8-bit text when it has no NUL byte). A file that is none of these is searched as raw
# bytes and named in a W (compressed content cannot be searched); a file that cannot be read is an E. Never silent.
# A file that is not listed is not part of the package (P1-HASH-01 reports it); every file's path is checked.
JSON_EXT = (".json", ".jsonld")
PARQUET_EXT = (".parquet",)
ZIP_MEMBER_LIMIT = 64 * 1024 * 1024  # bytes of text members read from one ZIP container
# files read row by row with their record columns (reported there, not again by the text search)
STRUCTURED = (SPLITS, level2.EXCLUSIONS, level3.HITL_LOG, level3c.PREDICTIONS)
# JSON keys whose subtree is reported by its own rule: retention.json's physical test-object sets (P42-1); only
# in that file (P49-A3)
SKIP_KEYS = {level2.RETENTION: ("physical_test_object_sets",)}
TEXT_BOMS = ((codecs.BOM_UTF32_LE, "utf-32"), (codecs.BOM_UTF32_BE, "utf-32"), (codecs.BOM_UTF8, "utf-8-sig"),
             (codecs.BOM_UTF16_LE, "utf-16"), (codecs.BOM_UTF16_BE, "utf-16"))
CUSTODY_POINTERS = ("acl", "access_log", "change_log")
# CODE01-B CC-26 (R6-44, P3C-CUS-01): the kind each custody pointer must have. The text names access_log and
# audit_trail_export / change_control; it leaves the ACL kind open (Annex E.6 item 19), so the build names it
# access_control_list (a new refs.json kind).
ACL_KIND = "access_control_list"
CUSTODY_KINDS = {"acl": ACL_KIND, "access_log": "access_log", "change_log": ("audit_trail_export", "change_control")}


# ---- helpers (this module only) ---------------------------------------------------------------------------------

def _count(n, word, plural=None):
    """'1 test record' / '2 test records'."""
    return f"{n} {word if n == 1 else (plural or word + 's')}"


def _shown(items, n=MAX_SHOWN):
    items = list(items)
    more = f" and {len(items) - n} more" if len(items) > n else ""
    return ", ".join(str(x) for x in items[:n]) + more


def _show_key(key, several):
    table, rid = key
    return f"{table}/{rid}" if several else rid


def _rows_of(pkg, keys):
    """'table T data rows 1, 4' parts for development-package record keys (table, record_id): positions in the
    development package's own tables, so a finding names no test record ID (CC-24, R15-07a)."""
    ids = level3.record_ids(pkg)
    by_table = {}
    for table, rid in keys:
        col = ids.get(table) or []
        pos = [i + 1 for i, v in enumerate(col) if v == rid]
        by_table.setdefault(table, []).extend(pos or [0])
    parts = []
    for table, pos in sorted(by_table.items()):
        known = sorted(p for p in set(pos) if p)
        parts.append(f"table {table!r} data rows {_shown(known)}" if known else f"table {table!r}")
    return "; ".join(parts)


def _with_rule(problem, rule):
    """problem with `(rule)` appended unless it already cites a rule."""
    return problem if re.search(r"\(R\d", problem) else f"{problem} ({rule})"


def _note(opts, text):
    """A line in the report's level_notes (as l2_pointers does for P1-REF-01)."""
    notes = getattr(opts, "level_notes", None)
    if notes is None:
        try:
            opts.level_notes = notes = []
        except AttributeError:
            return
    if text not in notes:
        notes.append(text)


def _is_attested(p):
    return isinstance(p, dict) and p.get("attested") is True  # CC-09 (CODE01-A): no `attestation` alias


def _resolve(pkg, opts, refs_map, ref_id, label, rule, expect_kind=None):
    """(status, finding or None) for a pointer named by ref_id: status 'resolved', 'format-only' or 'attested' (no QMS
    index: not checked, the caller warns) or 'failed' (not listed, wrong kind, unresolved or mismatch: an E finding)."""
    if not (isinstance(ref_id, str) and ref_id.strip()):
        return "failed", f"{label}: no pointer given ({rule})"
    ref_id = ref_id.strip()
    p = refs_map.get(ref_id)
    if p is None:
        return "failed", f"{label}: pointer {ref_id!r} is not listed in {level2.REFS} ({rule}, R5-13)"
    status, probs = level2.resolve(opts, p, expect_kind=expect_kind)
    if status == "resolved":
        return "resolved", None
    if status == "no-index":
        return ("attested" if _is_attested(p) else "format-only"), None
    if status == "mismatch":
        return "failed", (f"{label}: pointer {ref_id!r} was checked against the QMS index and does not match: "
                          f"{'; '.join(probs[:3])} ({rule}, R13-10)")
    return "failed", f"{label}: pointer {ref_id!r} does not resolve: {'; '.join(probs[:3])} ({rule}, R13-10)"


def _format_only_warning(unchecked, rule):
    """One W finding for pointers that could not be checked (no QMS index): never a silent pass."""
    listed = "; ".join(f"{label} {rid} ({st})" for label, rid, st in unchecked)
    return Finding("W", f"{_count(len(unchecked), 'pointer')} not checked against a QMS index (no --qms-index "
                        f"given), reported format-only or attested: {listed} ({rule}, R13-10)", CUSTODY)


def _custody_or_finding(pkg, rule):
    data, problems = level3c.custody(pkg)
    if data is None:
        return None, problems, [Finding("E", f"{problems[0]}: a 3+C claim requires the custody record of the sealed "
                                             f"test package in the development package ({rule})", CUSTODY)]
    if not isinstance(data, dict):
        return None, problems, [Finding("E", f"{CUSTODY} is not a JSON object ({rule})", CUSTODY)]
    return data, problems, []


# ---- P3C-SEP-01 -------------------------------------------------------------------------------------------------

def _table_path(pkg, keys):
    """The path of the data table of the first (table, record_id) key, for a finding's `where`."""
    by_name = level2.resource_by_name(pkg)
    for table, _rid in keys:
        r = by_name.get(table)
        if isinstance(r, dict) and isinstance(r.get("path"), str):
            return r["path"]
    return SPLITS


def _split_keys(pkg):
    """{(table, record_id)} of the split tables (level3.record_ids restricted to the split tables)."""
    names = set(level3.split_table_names(pkg))
    return {(t, rid) for t, ids in level3.record_ids(pkg).items() if t in names for rid in ids if rid != ""}


class _TestIds:
    """The sealed test package's record IDs, and how to recognise them in the development package's files."""

    def __init__(self, test_keys, dev_keys):
        self.keys = set(test_keys)
        self.ids = {rid for _t, rid in self.keys}
        self.dev_ids = {rid for _t, rid in dev_keys}
        # IDs looked for as whole path segments (file names): every test ID that is not also a development ID
        self.unique = self.ids - self.dev_ids
        # an ID searched for in files without a record column (any text, P44-3): it contains a letter (a number such as
        # "17" is not distinctive) and it is not also a development record ID (another table, same ID), also not
        # when the case differs; the search ignores case (P49-A10) and '_' separates tokens (P49-A1)
        dev_folded = {i.casefold() for i in self.dev_ids}
        distinct = [i for i in self.unique if level3c.has_letter(i) and i.casefold() not in dev_folded]
        self.canon = {i.casefold(): i for i in sorted(distinct)}
        self.rx = level3c.id_token_pattern(distinct, ignore_case=True)

    def names(self, rid, table=""):
        """True when a record reference (table optional) names a test record."""
        rid = str(rid if rid is not None else "").strip()
        if not rid:
            return False
        if table:
            return (table, rid) in self.keys
        return rid in self.ids and rid not in self.dev_ids

    def found(self, text):
        if self.rx is None or not text:
            return set()
        return {self.canon.get(m.casefold(), m) for m in self.rx.findall(text)}

    def in_path(self, rel):
        """Test IDs a file path names: as a token (found) or as a whole path segment / file stem (numeric IDs too)."""
        parts = [p for p in str(rel).split("/") if p]
        segs = set(parts) | ({parts[-1].rsplit(".", 1)[0]} if parts and "." in parts[-1] else set())
        return self.found(rel) | (segs & self.unique)


def _strings(obj, out, skip=()):
    if isinstance(obj, str):
        out.append(obj)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if k in skip:
                continue
            out.append(str(k))
            _strings(v, out, skip)
    elif isinstance(obj, list):
        for v in obj:
            _strings(v, out, skip)
    elif obj is not None and not isinstance(obj, bool):
        out.append(str(obj))


def _as_text(raw):
    """The text of a file's bytes, or None when they are not text (P49-A10): a BOM (UTF-8, UTF-16, UTF-32) decides;
    else UTF-8; else BOM-less UTF-16 (a NUL in nearly every other byte); else 8-bit text (cp1252 / Latin-1) when
    there is no NUL byte."""
    for bom, enc in TEXT_BOMS:
        if raw.startswith(bom):
            try:
                return raw.decode(enc)
            except UnicodeDecodeError:
                return None
    if b"\x00" not in raw:
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError:
            return raw.decode("latin-1")
    if len(raw) >= 2 and len(raw) % 2 == 0:
        for enc, half in (("utf-16-le", raw[1::2]), ("utf-16-be", raw[0::2])):
            if half.count(0) >= 0.9 * len(half):
                try:
                    return raw.decode(enc)
                except UnicodeDecodeError:
                    continue
    return None


def _ids_in_text_or_json(raw, rel, tid):
    """(hits, readable) for bytes that may be JSON or text."""
    text = _as_text(raw)
    if text is None:
        return set(), False
    if rel.lower().endswith(JSON_EXT):
        try:
            data = json.loads(text)
        except ValueError:
            return tid.found(text), True  # not valid JSON (P1 checks report it): searched as text
        texts = []
        _strings(data, texts, SKIP_KEYS.get(rel, ()))
        return set().union(*(tid.found(t) for t in texts)) if texts else set(), True
    return tid.found(text), True


def _ids_in_file(pkg, rel, tid):
    """(set of test IDs found in a package file, problem, severity of the problem). Every listed file is read
    (module comment above): an unreadable file is an E, a binary file searched as raw bytes only a W."""
    low = rel.lower()
    try:
        if low.endswith(PARQUET_EXT):
            import pyarrow.parquet as pq
            t = pq.read_table(pkg.path(rel))
            hits = set()
            for name in t.column_names:
                hits |= tid.found(str(name))
            for col in t.columns:
                for v in col.to_pylist():
                    if v is not None:
                        hits |= tid.found(str(v))
            return hits, "", ""
        with open(pkg.path(rel), "rb") as f:
            raw = f.read()
        hits, readable = _ids_in_text_or_json(raw, rel, tid)
        if readable:
            return hits, "", ""
        if zipfile.is_zipfile(io.BytesIO(raw)):
            hits, unread, budget = set(), [], ZIP_MEMBER_LIMIT
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                for info in z.infolist():
                    if info.is_dir():
                        continue
                    hits |= tid.found(info.filename)
                    if info.file_size > budget:
                        unread.append(info.filename)
                        continue
                    data = z.read(info)
                    budget -= len(data)
                    h, ok = _ids_in_text_or_json(data, info.filename, tid)
                    hits |= h
                    if not ok:
                        hits |= tid.found(data.decode("latin-1"))
                        unread.append(info.filename)
            if unread:
                return hits, (f"{rel}: {_count(len(unread), 'member')} of this ZIP container are not text "
                              f"({_shown(unread, 3)}) and were searched for test record IDs as raw bytes only; "
                              f"compressed or encoded content in them cannot be searched"), "W"
            return hits, "", ""
        hits = tid.found(raw.decode("latin-1"))
        return hits, (f"{rel} is not a text, JSON, Parquet or ZIP format: it was searched for test record IDs as raw "
                      f"bytes only; compressed or encoded content cannot be searched"), "W"
    except Exception as e:  # noqa: BLE001 - an unreadable file is reported, never a crash
        return set(), f"{rel} cannot be read to search for test record IDs: {type(e).__name__}", "E"


def _evidence_rows(pkg, tid, several, default_table, rule):
    """E findings for the files that name records row by row: exclusions.csv, hitl_log.parquet, retention.json
    physical_test_object_sets, predictions.parquet (P42-1, P43-3)."""
    out = []
    rows, _ = level2.exclusions(pkg)
    hits = []
    for i, r in enumerate(rows or [], start=1):
        table = str(r.get("table", "") or "").strip() or default_table
        if tid.names(r.get("record_id"), table):
            hits.append(i)
    if hits:
        out.append(Finding("E", f"{level2.EXCLUSIONS} names test records of the sealed test package in "
                                f"{_count(len(hits), 'row')} (data rows {_shown(hits)}); exclusion rows of test "
                                f"records stay in the sealed test package ({rule})", level2.EXCLUSIONS))
    if pkg.exists(level3.HITL_LOG):
        hrows, _, _ = level3.hitl_log(pkg)
        hits = [i for i, r in enumerate(hrows or [], start=1) if tid.names(r.get("record_id"))]
        if hits:
            out.append(Finding("E", f"{level3.HITL_LOG} names test records of the sealed test package in "
                                    f"{_count(len(hits), 'row')} (rows {_shown(hits)}) ({rule})", level3.HITL_LOG))
    ret, _ = level2.retention(pkg)
    all_entries = [e for e in level3.as_list(ret.get("entries") if isinstance(ret, dict) else None)
                   if isinstance(e, dict)]
    with_sets = [i for i, e in enumerate(all_entries, start=1) if level3.as_list(e.get("physical_test_object_sets"))]
    if with_sets:
        out.append(Finding("E", f"{level2.RETENTION} entries {_shown(with_sets)} list physical_test_object_sets in the "
                                f"development package; their IDs identify test objects, so they are kept in the "
                                f"sealed test package's retention entry ({rule})", level2.RETENTION))
    if pkg.exists(level3c.PREDICTIONS):
        out.append(Finding("E", f"{level3c.PREDICTIONS} is in the development package; predictions carry test record "
                                f"IDs and are a test-run output kept in the sealed test package ({rule})",
                           level3c.PREDICTIONS))
    return out


def _splits_findings(pkg, sealed, tid, several, rule):
    out = []
    rows, header, probs = level3.splits_rows(pkg)
    if rows is None:
        return [Finding("E", f"{probs[0] if probs else SPLITS + ' cannot be read'}: the development package's split "
                             f"assignment cannot be checked for test records ({rule})", SPLITS)]
    default = level3.split_table_names(pkg)
    default = default[0] if len(default) == 1 else ""
    test_rows, test_ids = [], []
    for i, r in enumerate(rows, start=1):
        table = str(r.get("table", "") or "").strip() if "table" in header else ""
        rid = str(r.get("record_id", "") or "").strip()
        if str(r.get("split", "") or "").strip() == "test":
            test_rows.append(i)
        if tid.names(rid, table or default):
            test_ids.append(i)
    if test_rows:
        out.append(Finding("E", f"{SPLITS} of the development package has {_count(len(test_rows), 'row')} with "
                                f"split test (data rows {_shown(test_rows)}); test records are listed only in the "
                                f"sealed test package ({rule})", SPLITS))
    if test_ids:
        out.append(Finding("E", f"{SPLITS} of the development package names test records of the sealed test package "
                                f"in {_count(len(test_ids), 'row')} (data rows {_shown(test_ids)}) ({rule})", SPLITS))
    # split units and physical objects of the test records never reach the development package (R6-43, R6-28)
    srows, sheader, _ = level3.splits_rows(sealed)
    for col in ("split_unit_id", "physical_object_id"):
        if col not in header or col not in sheader:
            continue
        theirs = {str(r.get(col) or "").strip() for r in srows or []
                  if str(r.get("split", "") or "").strip() == "test"} - {""}
        shared = sorted({str(r.get(col) or "").strip() for r in rows} & theirs)
        at = [i for i, r in enumerate(rows, start=1) if str(r.get(col) or "").strip() in theirs]
        if shared:
            out.append(Finding("E", f"{SPLITS} of the development package uses "
                                    f"{_count(len(shared), col + ' value')} of test records of the sealed test "
                                    f"package (data rows {_shown(at)}); a unit or object is in one split only "
                                    f"({rule}, R6-28)", SPLITS))
    return out


def _other_table_hashes(pkg, features):
    """({(table, row label): feature hash}, [(table, problem)]) for the data tables that are not split tables and hold
    an input feature column: every row hashed as P3-LEAK-01 hashes a record (normalised feature values, missing
    columns as missing values). The label is the row's record key, else 'row N' (data row number)."""
    names = set(level3.split_table_names(pkg))
    out, problems = {}, []
    for r, s in level2.data_tables(pkg):
        name = str(r.get("name"))
        if name in names:
            continue
        t = level2.rows(pkg, r)
        if t.error:
            problems.append((name, f"it cannot be read ({t.error})"))
            continue
        cols = [(f, _field(s, f)) for f in features]
        if not any(f in t.header for f, _ in cols):
            continue
        key = t.column(level3.record_key_field(s))
        for i in range(len(t.rows)):
            parts = []
            for f, fd in cols:
                raw = _cell(t, i, f)
                if fd is not None and _is_missing(raw, _missing_values(s, fd)):
                    raw = None
                parts.append(normalise_value(raw, fd is not None and fd.get("type") in ("number", "integer"), fd))
            k = key[i] if key is not None else None
            out[(name, str(k) if k not in (None, "") else f"row {i + 1}")] = feature_hash(parts)
    return out, problems


def _fileset_findings(pkg, sealed, tid, test_keys, rule):
    """FileSet files of test records in the development package (R6-43, R5-37; P49-A1): index rows that name a test
    record (record column or file path), files whose path names a test record, and files whose bytes equal a test
    record's file in the sealed test package (index sha256, and every development file of the same size)."""
    out = []
    for member, m in (("", pkg), ("sealed:", sealed)):  # CC-23 (R5-37): every FileSet index carries record metadata
        for r, t in level3c.fileset_indexes(m):
            why = level3c.fileset_metadata_problem(m, r, t)
            if why:
                out.append(Finding("E", f"FileSet index {member}{r.get('path')}: {why} ({rule}, R5-37)",
                                   f"{member}{r.get('path')}"))
    for r, t in level3c.fileset_indexes(pkg):
        rel = str(r.get("path"))
        if t.error:
            out.append(Finding("E", f"FileSet index {rel} cannot be read ({t.error}): its rows cannot be checked for "
                                    f"files of test records ({rule})", rel))
            continue
        per_row = level3c.fileset_row_keys(pkg, r, t, test_keys, path_ids=tid.unique)
        hit = [i + 1 for i, k in enumerate(per_row) if k]
        if hit:
            out.append(Finding("E", f"FileSet index {rel} has {_count(len(hit), 'row')} for files of test records of "
                                    f"the sealed test package (data rows {_shown(hit)}); the files of test records "
                                    f"stay in the sealed test package ({rule})", rel))
    named = sorted(rel for rel in pkg.content_files if tid.in_path(rel))
    if named:
        out.append(Finding("E", f"{_count(len(named), 'file')} of the development package {'has' if len(named) == 1 else 'have'} a "
                                f"test record ID of the sealed test package in {'its' if len(named) == 1 else 'their'} "
                                f"path; the paths are not shown, as they carry test record IDs (R15-07a) ({rule})",
                           "datapackage.json"))
    # the sealed test package's files of test records, by sha256 and size
    test_files = {}
    for r, t in level3c.fileset_indexes(sealed):
        if t.error or t.column("path") is None:
            continue
        per_row = level3c.fileset_row_keys(sealed, r, t, test_keys)
        for p, k in zip(t.column("path"), per_row):
            if k and p is not None and sealed.exists(str(p)):
                fp = sealed.path(str(p))
                with open(fp, "rb") as f:
                    test_files[sha256_bytes(f.read())] = (str(p), os.path.getsize(fp))
    if test_files:
        sizes = {n for _p, n in test_files.values()} - {0}
        same = []
        for r, t in level3c.fileset_indexes(pkg):
            if t.error or t.column("sha256") is None:
                continue
            for p, h in zip(t.column("path") or [None] * len(t.rows), t.column("sha256")):
                h = str(h or "").strip().lower()
                h = h[7:] if h.startswith("sha256:") else h
                if h in test_files:
                    same.append((str(p), test_files[h][0]))
        for rel in pkg.content_files:
            fp = pkg.path(rel)
            if os.path.getsize(fp) in sizes:
                with open(fp, "rb") as f:
                    h = sha256_bytes(f.read())
                if h in test_files:
                    same.append((rel, test_files[h][0]))
        same = sorted(set(same))
        if same:
            shown = [a for a, _b in same if not tid.in_path(a)]  # development paths that name no test ID (CC-24)
            out.append(Finding("E", f"{_count(len(same), 'development file')} with the same bytes (sha256) as a test "
                                    f"record's file in the sealed test package"
                                    f"{': ' + _shown(sorted(set(shown))) if shown else ''}; the files of test "
                                    f"records stay in the sealed test package, also under another name ({rule})",
                               shown[0] if shown else "datapackage.json"))
    return out


def _hash_findings(pkg, sealed, test_keys, dev_keys, several, rule):
    """Feature-hash comparison of every development row with the sealed test rows, recomputed in the custody run
    (R6-43; P3-LEAK-01's hashing). The development package carries no test manifest (CC-21)."""
    out = []
    features = level3.input_features(pkg)
    if not features:
        return [Finding("E", f"{level3.INTENDED_USE} lists no input_features: the feature-hash comparison with the "
                             f"sealed test rows cannot be run ({rule})", level3.INTENDED_USE)]
    sealed_hashes, _ = record_hashes(sealed, features)
    test_hashes = {h for k, h in sealed_hashes.items() if k in test_keys}
    if test_keys and not test_hashes:
        out.append(Finding("E", "no feature hash could be computed for the sealed test rows (no split table holds "
                                f"an input feature, or the tables cannot be read): the comparison cannot be run "
                                f"({rule})", level3c.SPLIT))
        return out
    dev_hashes, _ = record_hashes(pkg, features)
    keys = sorted(k for k, h in dev_hashes.items() if h in test_hashes and k not in test_keys)
    if keys:
        out.append(Finding("E", f"{_count(len(keys), 'development row')} with the same normalised feature values as "
                                f"a row of the sealed test package: {_rows_of(pkg, keys)}. "
                                f"R6-43 allows no test rows in the development package whatever record ID they "
                                f"carry, so a row with a test row's feature values counts as a test row even under "
                                f"another ID; no justification can lift this (P44-1) ({rule})",
                           _table_path(pkg, keys)))
    # data tables that split.json does not name hold no test rows either (P49-A2): every row is hashed
    other, problems = _other_table_hashes(pkg, features)
    for table, problem in problems:
        out.append(Finding("E", f"data table {table!r} cannot be compared with the sealed test rows: {problem} "
                                f"({rule})", _table_path(pkg, [(table, "")])))
    by_table = {}
    for (table, label), h in other.items():
        if h in test_hashes:
            by_table.setdefault(table, []).append(label)
    for table, labels in sorted(by_table.items()):
        out.append(Finding("E", f"data table {table!r}, which split.json does not name, has "
                                f"{_count(len(labels), 'row')} with the same normalised feature values as a row of "
                                f"the sealed test package: {_shown(labels)}. R6-43 allows no test rows in the "
                                f"development package, in any table and under any record ID ({rule})",
                           _table_path(pkg, [(table, "")])))
    if pkg.exists(level3c.TEST_MANIFEST):  # CC-21 (P56b X3 b): no test manifest in the development package
        out.append(Finding("E", f"the development package carries a test manifest ({level3c.TEST_MANIFEST}): a list "
                                f"of feature hashes of the sealed test rows can reveal test records (membership "
                                f"inference); the comparison runs in the custody run, so the development package "
                                f"carries no test manifest ({rule}, 6.14.1)", level3c.TEST_MANIFEST))
    return out


@check("P3C-SEP-01", "The development package contains no rows and no IDs from the sealed test package: record IDs, "
       "feature hashes recomputed against the sealed test rows, evidence files, FileSet indexes; no test manifest; "
       "both members bound to the same split.json (R6-43, R4-19; custody run)", level=3)
def sep_01(pkg, opts):
    rule = "R6-43"
    sealed = level3c.sealed_package(opts)  # NotRun without --custody-env (R15-05)
    out = [Finding("E", _with_rule(p, "R4-19, R6-43"), level3c.SET)
           for p in level3c.set_binding_problems(pkg, sealed)]
    test_keys = level3c.test_records(sealed)
    if not test_keys:
        out.append(Finding("E", f"the sealed test package lists no test records in its {SPLITS}: the separation of "
                                f"the development package cannot be shown ({rule})", SPLITS))
        return out
    dev_keys = _split_keys(pkg)
    several = len({t for t, _ in dev_keys | test_keys}) > 1
    # 1. record IDs of the split tables (R6-43 "no test rows and no test IDs")
    held = sorted(dev_keys & test_keys)
    if held:
        out.append(Finding("E", f"the development package's split tables hold {_count(len(held), 'test record')} "
                                f"of the sealed test package: {_rows_of(pkg, held)} ({rule})",
                           _table_path(pkg, held)))
    both = sorted((dev_keys & _split_keys(sealed)) - test_keys)
    if both:
        out.append(Finding("E", f"{_count(len(both), 'record')} in the split tables of both members: "
                                f"{_rows_of(pkg, both)}; the sealed test package holds the test records only and the "
                                f"development package none of them ({rule})",
                           _table_path(pkg, both)))
    tid = _TestIds(test_keys, dev_keys)
    # 2. splits.csv
    out += _splits_findings(pkg, sealed, tid, several, rule)
    # 3. feature hashes recomputed from the sealed test rows (no test manifest, CC-21)
    out += _hash_findings(pkg, sealed, test_keys, dev_keys, several, rule)
    # 4. evidence files that name records row by row
    names = level3.split_table_names(pkg)
    out += _evidence_rows(pkg, tid, several, names[0] if len(names) == 1 else "", rule)
    # 5. FileSet files of test records: index rows, file paths, file bytes (P49-A1)
    out += _fileset_findings(pkg, sealed, tid, test_keys, rule)
    # 6. every other listed file and the descriptor: no test record ID anywhere (P44-3, P49-A3)
    rels = ["datapackage.json"] + sorted({str(r.get("path")) for r in pkg.resources
                                          if isinstance(r, dict) and isinstance(r.get("path"), str)})
    for rel in rels:
        if rel in STRUCTURED or not pkg.exists(rel):
            continue
        hits, problem, sev = _ids_in_file(pkg, rel, tid)
        if problem:
            out.append(Finding(sev, f"{problem} ({rule})", rel))
        if hits:
            out.append(Finding("E", f"{rel} names {_count(len(hits), 'test record ID')} of the sealed test package "
                                    f"(IDs not shown, R15-07a) ({rule})", rel))
    return out


# ---- P3C-CUS-01 -------------------------------------------------------------------------------------------------

@check("P3C-CUS-01", "custody.json is present and valid; the ACL, access-log, change-log and master pointers are "
       "listed and resolved (format-only or attested without a QMS index); the no-copies attestation has an "
       "individual attester and a date-time (R6-44, R6-13)", level=3)
def cus_01(pkg, opts):
    rule = "R6-44"
    cus, problems, out = _custody_or_finding(pkg, rule)
    if cus is None:
        return out
    out += level3.findings_from(problems, rule, CUSTODY)
    refs_map, _ = level2.refs(pkg)
    statuses, unchecked = [], []
    for key in CUSTODY_POINTERS:
        block = cus.get(key)
        rid = block.get("ref_id") if isinstance(block, dict) else None
        if rid is None:
            continue  # the schema problem above names the missing pointer
        st, problem = _resolve(pkg, opts, refs_map, rid, f"custody {key}", rule, expect_kind=CUSTODY_KINDS[key])
        if problem:
            out.append(Finding("E", problem, f"{CUSTODY}#{key}"))
        else:
            statuses.append(f"{key} {rid} ({st})")
            if st != "resolved":
                unchecked.append((key, rid, st))
    # the attestation's master (R6-13 b): a QMS pointer, or for a package outside in_gmp a published record
    m = cus.get("master")
    if isinstance(m, dict):
        rid = m.get("ref_id")
        if isinstance(rid, str) and rid.strip():
            st, problem = _resolve(pkg, opts, refs_map, rid, "custody master", "R6-44, R6-13")
            if problem:
                out.append(Finding("E", problem, f"{CUSTODY}#master"))
            else:
                statuses.append(f"master {rid} ({st})")
                if st != "resolved":
                    unchecked.append(("master", rid, st))
        elif _gmp_in_scope(pkg):
            out.append(Finding("E", "record_class gmp_record with GMP scope decision in_gmp: the custody master must "
                                    "be a QMS pointer (ref_id), a published record is not enough (R6-13, R4-16)",
                               f"{CUSTODY}#master"))
        elif m.get("document_id"):
            statuses.append(f"master {m.get('document_id')} (published record, format-only)")
            unchecked.append(("master", m.get("document_id"), "format-only"))
    # the no-copies attestation: an individual attester and a date-time with offset
    att = cus.get("no_copies_attestation")
    if isinstance(att, dict):
        who, at = att.get("attested_by"), att.get("attested_at")
        if isinstance(who, str):
            bad = level2.individual_id(pkg, who)
            why = {"empty": "is empty", "pattern": "does not match lusmid.actor_id_pattern",
                   "system": "is a system account the package declares, not an individual"}
            if bad:
                out.append(Finding("E", f"no_copies_attestation attested_by {who!r} {why[bad]}: the attestation needs "
                                        f"an individual (pseudonymous) ID ({rule})",
                                   f"{CUSTODY}#no_copies_attestation"))
        if isinstance(at, str) and level2.parse_datetime(at) is None:
            out.append(Finding("E", f"no_copies_attestation attested_at {at!r} is not a real RFC 3339 date-time with "
                                    f"offset ({rule})", f"{CUSTODY}#no_copies_attestation"))
        if isinstance(who, str) and isinstance(at, str):
            statuses.append(f"no-copies attestation attested by {who} at {at}")
    if unchecked:
        out.append(_format_only_warning(unchecked, rule))
    if statuses:
        _note(opts, f"P3C-CUS-01: custody record: {'; '.join(statuses)} ({rule})")
    return out


# ---- P3C-IND-01 -------------------------------------------------------------------------------------------------

LIST_LABELS = {"test_access_ids": "test-access ID list", "development_ids": "training/tuning ID list"}


def _id_list(pkg, opts, cus, key, refs_map, out, unchecked, rule):
    """The IDs of one list ([str] or None); E findings when the list is not a bound access-log export."""
    label, where = LIST_LABELS[key], f"{CUSTODY}#{key}"
    block = cus.get(key)
    if not isinstance(block, dict):
        out.append(Finding("E", f"{CUSTODY} has no {key} ({label}: ids and export_ref) ({rule})", where))
        return None
    ids = block.get("ids")
    if not isinstance(ids, list) or not all(isinstance(i, str) and i.strip() for i in ids):
        out.append(Finding("E", f"{key}.ids is not a list of IDs ({rule})", where))
        return None
    if not ids:
        # an empty export shows nobody, so independence cannot be shown from it (P49-A11)
        out.append(Finding("E", f"the {label} ({key}.ids) is empty: an access-log export that lists nobody does not "
                                f"show who had {'test' if key == 'test_access_ids' else 'training or tuning'} access, "
                                f"so the independence of the two groups cannot be shown ({rule})", where))
        return None
    # CODE01-B CC-37 (R6-44, 5.5): the lists hold individual IDs; a system account or a role name fails. Counts only,
    # never the IDs (R15-07a)
    why = {"empty": "empty", "pattern": "not matching lusmid.actor_id_pattern",
           "system": "declared system accounts, not individuals"}
    bad = {}
    for i in ids:
        k = level2.individual_id(pkg, i.strip())
        if k:
            bad[k] = bad.get(k, 0) + 1
    for k, n in sorted(bad.items()):
        out.append(Finding("E", f"the {label} ({key}.ids) holds {_count(n, 'ID')} that {'is' if n == 1 else 'are'} "
                                f"{why.get(k, k)}: the lists hold individual (pseudonymous) IDs (5.5); the IDs are "
                                f"not shown (R15-07a) ({rule})", where))
    rid = block.get("export_ref")
    p = refs_map.get(rid.strip()) if isinstance(rid, str) and rid.strip() else None
    hand = "so the list counts as hand-entered"
    if not (isinstance(rid, str) and rid.strip()):
        out.append(Finding("E", f"the {label} has no export_ref: it is not bound to an access-log export, {hand} "
                                f"({rule})", where))
    elif p is None:
        out.append(Finding("E", f"the {label}'s export_ref {rid!r} is not listed in {level2.REFS}, {hand} ({rule}, "
                                f"R5-13)", where))
    elif p.get("kind") != "access_log":
        out.append(Finding("E", f"the {label}'s export pointer {rid!r} is of kind {p.get('kind')!r}, not access_log: "
                                f"the list is not bound to an access-log export, {hand} ({rule})", where))
    elif not (isinstance(p.get("sha256"), str) and p["sha256"].strip()):
        out.append(Finding("E", f"the {label}'s export pointer {rid!r} carries no sha256: the list is not bound to the "
                                f"export, {hand} ({rule})", where))
    else:
        want, got = p["sha256"].strip().lower(), level3c.id_list_sha256(ids)
        if want != got:
            out.append(Finding("E", f"the {label} ({len(ids)} IDs) does not match the access-log export bound by "
                                    f"{rid!r}: the sha256 of the listed IDs (UTF-8, each followed by a line feed, in "
                                    f"the given order) is {got[:12]}..., the pointer binds {want[:12]}...; the list "
                                    f"was hand-entered or edited ({rule})", where))
        else:
            st, problem = _resolve(pkg, opts, refs_map, rid, f"{label} export", rule, expect_kind="access_log")
            if problem:
                out.append(Finding("E", problem, where))
            elif st != "resolved":
                unchecked.append((f"{key}.export_ref", rid, st))
    return [i.strip() for i in ids]


@check("P3C-IND-01", "The test-access and training/tuning ID lists are access-log exports bound by access_log "
       "pointers with sha256 (hand-entered lists fail); the lists do not intersect, or every shared ID has a four-eyes "
       "pairing record and a QA-approved justification (R6-44, Annex 22 draft s.6.5)", level=3)
def ind_01(pkg, opts):
    rule = "R6-44"
    cus, _problems, out = _custody_or_finding(pkg, rule)
    if cus is None:
        return out
    refs_map, _ = level2.refs(pkg)
    unchecked = []
    test_ids = _id_list(pkg, opts, cus, "test_access_ids", refs_map, out, unchecked, rule)
    dev_ids = _id_list(pkg, opts, cus, "development_ids", refs_map, out, unchecked, rule)
    overlaps = {}
    for o in level3.as_list(cus.get("overlaps")):
        if isinstance(o, dict) and isinstance(o.get("id"), str) and o["id"].strip():
            overlaps.setdefault(o["id"].strip(), o)
    if test_ids is not None and dev_ids is not None:
        shared = sorted(set(test_ids) & set(dev_ids))
        rule6 = "R6-44, Annex 22 draft s.6.5"
        for uid in shared:
            where = f"{CUSTODY}#overlaps"
            o = overlaps.get(uid)
            if o is None:
                out.append(Finding("E", f"ID {uid} is in both the test-access list and the training/tuning list, and "
                                        f"the overlaps list has no entry for it: independence needs a four-eyes "
                                        f"pairing record and a QA-approved justification that it was impossible "
                                        f"({rule6})", where))
                continue
            st, problem = _resolve(pkg, opts, refs_map, o.get("pairing_ref"), f"overlap {uid} pairing_ref", rule6)
            if problem:
                out.append(Finding("E", problem, where))
            elif st != "resolved":
                unchecked.append((f"overlap {uid} pairing_ref", o.get("pairing_ref"), st))
            st, problem = _resolve(pkg, opts, refs_map, o.get("justification_ref"),
                                   f"overlap {uid} justification_ref (QA-approved: kind approval)", rule6,
                                   expect_kind="approval")
            if problem:
                out.append(Finding("E", problem, where))
            elif st != "resolved":
                unchecked.append((f"overlap {uid} justification_ref", o.get("justification_ref"), st))
        stale = sorted(set(overlaps) - set(shared))
        if stale:
            out.append(Finding("W", f"the overlaps list has entries for IDs that are not in both lists: "
                                    f"{_shown(stale)} ({rule})", f"{CUSTODY}#overlaps"))
    if unchecked:
        out.append(_format_only_warning(unchecked, rule))
    return out
