"""Level 1 integrity checks: P1-HASH-01 (R5-05, R5-08, R5-37, R14-06) and P1-VIEW-01 (R5-14)."""
import os
import posixpath
import re

from .. import hashing, tables
from ..canonical import sha256_file
from ..registry import Finding, check
from .p1_tables import Capped


def _fileset_indexes(pkg, c):
    """{path: (bytes, sha256)} from every fileset-index table (R5-37). The index must be Parquet."""
    out = {}
    for r in pkg.resources:
        if r.get("lusmid:role") != "fileset-index":
            continue
        where = str(r.get("path", ""))
        if not where.lower().endswith(".parquet"):
            c.add("E", "a FileSet index table is Parquet (R5-37)", where, "fs-format")
        t = tables.read(pkg, r)
        if t.error:
            c.add("E", f"FileSet index cannot be read: {t.error}", where, "fs-read")
            continue
        cols = {k: t.column(k) for k in ("path", "bytes", "sha256")}
        if any(v is None for v in cols.values()):
            c.add("E", "FileSet index needs the columns path, bytes and sha256 (R5-37)", where, "fs-cols")
            continue
        for p, b, h in zip(cols["path"], cols["bytes"], cols["sha256"]):
            p = str(p or "")
            if "/" not in p:
                c.add("E", f"FileSet file {p!r} is not inside a folder", where, "fs-folder")
                continue
            if _escapes(p):
                c.add("E", f"FileSet path {p!r} leaves the package folder", where, "fs-path")
                continue
            out[p] = (b, str(h or ""))
    return out


def _escapes(p: str) -> bool:
    """True for absolute paths, drive letters, backslashes or '..' segments (outside the package root)."""
    return (p.startswith("/") or "\\" in p or bool(re.match(r"^[A-Za-z]:", p))
            or ".." in p.split("/") or posixpath.normpath(p) != p)


def _hex(h) -> str:
    h = str(h or "")
    return h[7:].lower() if h.startswith("sha256:") else ""


@check("P1-HASH-01", "Listed files exist and match their bytes and sha256; no unlisted files; canonical hash matches")
def hash_01(pkg, opts):
    c = Capped()
    listed = set()
    live = pkg.lusmid.get("frozen") is False  # R14-06: a live copy MAY omit hashes; those present are checked
    seen = {}
    names = {}
    for r in pkg.resources:  # R5-05 (CC-06): resource names are unique, as Data Package v2 requires
        n = r.get("name")
        if isinstance(n, str):
            if n in names:
                c.add("E", f"resource name {n!r} is used twice (paths {names[n]!r} and {r.get('path')!r}); resource "
                           f"names are unique (R5-05)", n, "name-twice")
            else:
                names[n] = r.get("path")
    for r in pkg.resources:
        p = r.get("path")
        if not isinstance(p, str):
            c.add("E", "resource path must be one relative file path", str(r.get("name", "")), "path")
            continue
        if _escapes(p):
            c.add("E", "resource path leaves the package folder or is not a plain relative path", p, "escape")
            continue
        key = p.casefold()
        if key in seen:
            c.add("E", f"the same file is listed twice (also as resource {seen[key]!r}); resource paths are unique "
                       f"(R5-05)", p, "twice")
        seen[key] = r.get("name")
        listed.add(p)
        if not pkg.exists(p):
            c.add("E", "listed file does not exist", p, "missing")
            continue
        size = os.path.getsize(pkg.path(p))
        if r.get("bytes") is None and live:
            pass
        elif r.get("bytes") != size:
            c.add("E", f"bytes {r.get('bytes')} in the descriptor, {size} on disk", p, "bytes")
        h = r.get("hash")
        if h is None and live:
            continue
        if not _hex(h):
            c.add("E", "hash is missing or not sha256 (R5-05)", p, "hash")
        elif _hex(h) != sha256_file(pkg.path(p)):
            c.add("E", "sha256 on disk differs from the descriptor", p, "hash")
    indexed = _fileset_indexes(pkg, c)
    for p, (b, h) in sorted(indexed.items()):
        if not pkg.exists(p):
            c.add("E", "file in the FileSet index does not exist", p, "fs-missing")
            continue
        size = os.path.getsize(pkg.path(p))
        if b != size and str(b) != str(size):
            c.add("E", f"bytes {b} in the index, {size} on disk", p, "fs-bytes")
        if h.removeprefix("sha256:").lower() != sha256_file(pkg.path(p)):
            c.add("E", "sha256 on disk differs from the FileSet index", p, "fs-hash")
    fs_folders = {p.split("/", 1)[0] for p in indexed} - {"data", "evidence"}
    for f in pkg.content_files:
        if f == "datapackage.json" or f in listed or f in indexed:
            continue  # only the exact paths in a FileSet index are exempt (R5-37), never whole folders
        top = f.split("/", 1)[0] if "/" in f else ""
        if top in fs_folders:
            c.add("E", f"file under FileSet folder {top}/ is not in its index (R5-37)", f, "fs-unlisted")
            continue
        c.add("E", "file is not listed in datapackage.json (R5-05); validator outputs are the only exception. Add a "
              "resource with its path and lusmid:role (evidence for provenance.json, quality.json and evidence/ "
              "files), then run `lusmid build`", f, "unlisted")
    lb = pkg.lusmid
    try:
        canon = hashing.canonical_hash(pkg.descriptor)
    except ValueError as e:  # P50: NaN, Infinity, an integer beyond the double range or a lone surrogate
        c.add("E", f"datapackage.json has no RFC 8785 canonical form, so its canonical hash cannot be computed: {e} "
                   "(R5-08)", "datapackage.json", "canon")
        return c.done()
    want = getattr(opts, "expect_hash", None)
    if want and want != canon:  # R5-39: the fingerprint that the site kept outside the package
        c.add("E", f"this is not the package you expected: its fingerprint is {canon}, you expected {want} (R5-39)",
              "datapackage.json", "expected")
    if "package_hash" in lb:
        if str(lb["package_hash"]).lower() != canon:
            c.add("E", f"lusmid.package_hash {lb['package_hash']} differs from the canonical hash {canon} (R5-08)",
                  "datapackage.json", "canon")
    elif lb.get("frozen") is True:
        c.add("E", "frozen version without lusmid.package_hash (R5-08, R14-06)", "datapackage.json", "canon")
    return c.done()


# ---- P1-VIEW-01 ---------------------------------------------------------------------------------

def _has_views(pkg):
    has = any(r.get("lusmid:role") == "view" for r in pkg.resources) or any(
        hashing.is_view_name(f) for f in pkg.content_files)
    return (True, "") if has else (False, "the package has no generated views")


@check("P1-VIEW-01", "Generated views carry the canonical hash or regenerate byte-identical (R5-14)", applies=_has_views)
def view_01(pkg, opts):
    out = []
    try:
        canon = hashing.canonical_hash(pkg.descriptor)
    except ValueError as e:  # P50: reported by P1-HASH-01 as well; the views cannot be compared with no hash
        return [Finding("E", f"datapackage.json has no RFC 8785 canonical form, so no view can be checked against "
                             f"its canonical hash: {e} (R5-08, R5-14)", "datapackage.json")]
    listed = {r.get("path"): r for r in pkg.resources}
    for f in pkg.content_files:
        if hashing.is_view_name(f) and f in listed and listed[f].get("lusmid:role") != "view":
            out.append(Finding("E", f"generated view is listed with lusmid:role {listed[f].get('lusmid:role')!r}, "
                                    "not 'view' (R5-06)", f))
    for r in pkg.resources:
        if r.get("lusmid:role") != "view":
            continue
        p = str(r.get("path", ""))
        if not pkg.exists(p):
            out.append(Finding("E", "view file does not exist", p))
            continue
        with open(pkg.path(p), "rb") as fh:
            data = fh.read()
        name = p.rsplit("/", 1)[-1]
        if name.endswith((".json", ".jsonld", ".yaml", ".yml")):
            h, err = hashing.embedded_hash(name, data)
            if err:
                out.append(Finding("E", err + " (R5-14)", p))
            elif h != canon:
                out.append(Finding("E", f"view carries package hash {h}, canonical hash is {canon}: the view is out of "
                                        "step with datapackage.json (drift)", p))
            continue
        want = hashing.regenerate(name, pkg.descriptor, lambda res: tables.table_schema(pkg, res))
        if want is None:
            out.append(Finding("W", "this validator version has no generator for this CSV or text view, so drift is "
                                    "not checked", p))
        elif want != data:
            out.append(Finding("E", "view does not regenerate byte-identical from datapackage.json (drift)", p))
    return out
