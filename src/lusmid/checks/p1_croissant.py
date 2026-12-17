"""Level 1 Croissant checks: P1-CRS-01, P1-CRS-02, P1-CRS-03 (spec 5.8.1, R5-15 to R5-19).

Offline: the JSON-LD context must be inline (no remote context is fetched); contentUrl values are package paths.
mlcroissant 1.1.1 is used as a cross-check in the tests, not inside the validator (spec 15.2 note).
"""
import json
import re

from .. import croissant, tables
from ..registry import Finding, check

REQUIRED = ["@context", "@type", "conformsTo", "name", "description", "license", "url", "creator", "datePublished"]
PREFIXES = {"cr": "http://mlcommons.org/croissant/", "rai": "http://mlcommons.org/croissant/RAI/",
            "dct": "http://purl.org/dc/terms/", "prov": "http://www.w3.org/ns/prov#"}


def _expected_files(pkg):
    return croissant.croissant_files(pkg.descriptor)


def _load(pkg, path):
    if not pkg.exists(path):
        return None, "file not found"
    try:
        with open(pkg.path(path), encoding="utf-8") as f:
            d = json.load(f)
    except (ValueError, UnicodeDecodeError) as e:
        return None, f"not valid UTF-8 JSON: {e}"
    if not isinstance(d, dict):
        return None, "not a JSON object"
    return d, ""


def _as_list(v):
    return v if isinstance(v, list) else ([] if v is None else [v])


def _ref_id(v):
    """The @id a reference names, or None when it is not a string (a list or number is not an id; P50)."""
    v = v.get("@id") if isinstance(v, dict) else v
    return v if isinstance(v, str) else None


@check("P1-CRS-01", "croissant.json has the Croissant 1.1 required properties and every RecordSet yields records")
def crs_01(pkg, opts):
    out = []
    listed = {r.get("path"): r for r in pkg.resources}
    by_path = {r.get("path"): r for r in pkg.resources if tables.is_table(r)}
    files = _expected_files(pkg)
    for path, lic in files.items():
        d, err = _load(pkg, path)
        if d is None:
            out.append(Finding("E", f"{err}; generate it with `lusmid build` (R5-15)", path))
            continue
        if listed.get(path, {}).get("lusmid:role") != "view":
            out.append(Finding("E", "croissant file is not listed as a resource with lusmid:role 'view'", path))
        ctx = d.get("@context")
        if not isinstance(ctx, dict):
            out.append(Finding("E", "@context must be an inline object: no remote context is fetched (offline, 15.3)",
                               path))
            ctx = {}
        for k, iri in PREFIXES.items():
            if ctx.get(k) != iri:
                out.append(Finding("E", f"@context does not declare prefix {k}: {iri}", path))
        if ctx.get("@vocab") != "https://schema.org/" and ctx.get("sc") != "https://schema.org/":
            out.append(Finding("E", "@context does not map schema.org", path))
        for k in REQUIRED:
            if d.get(k) in (None, "", [], {}):
                out.append(Finding("E", f"required property {k} is missing or empty (Croissant 1.1)", path))
        if d.get("@type") not in ("sc:Dataset", "https://schema.org/Dataset", "Dataset"):
            out.append(Finding("E", "@type is not sc:Dataset", path))
        if croissant.CROISSANT_11 not in _as_list(d.get("conformsTo")):
            out.append(Finding("E", f"conformsTo does not list {croissant.CROISSANT_11}", path))
        ids, mapped, filesets = {}, {}, []
        for item in _as_list(d.get("distribution")):
            if not isinstance(item, dict):
                out.append(Finding("E", "distribution entry is not an object", path))
                continue
            iid = item.get("@id")
            if not isinstance(iid, str):  # P50: a list or object @id cannot name a FileObject
                out.append(Finding("E", f"distribution entry @id must be a string, not {iid!r}", path))
                continue
            ids[iid] = item
            t = item.get("@type")
            where = f"{path} {iid}"
            if t == "cr:FileObject":
                for k in ("@id", "name", "contentUrl", "encodingFormat", "sha256"):
                    if not item.get(k):
                        out.append(Finding("E", f"FileObject has no {k}", where))
                cu = str(item.get("contentUrl", ""))
                local = cu
                if re.match(r"^[a-z][a-z0-9+.-]*://", cu):
                    # R5-20 allows an internal-storage URL; the validator maps it to the package file through
                    # the FileObject name, offline (4.4: internal files are mapped to local paths)
                    local = str(item.get("name", ""))
                r = listed.get(local)
                if r is None:
                    out.append(Finding("E", f"contentUrl {cu!r} cannot be mapped to a file listed in datapackage.json "
                                            "(a URL needs a FileObject name equal to the package path)", where))
                    continue
                mapped[iid] = local
                if str(r.get("hash", "")).removeprefix("sha256:").lower() != str(item.get("sha256", "")).lower():
                    out.append(Finding("E", "sha256 differs from the descriptor's hash for that file", where))
            elif t == "cr:FileSet":
                for k in ("@id", "includes", "encodingFormat"):
                    if not item.get(k):
                        out.append(Finding("E", f"FileSet has no {k}", where))
                filesets.append(item)
            else:
                out.append(Finding("E", f"distribution entry type {t!r} is not cr:FileObject or cr:FileSet", where))
        here = [r for r in by_path.values() if r.get("lusmid:role") not in ("view", "card")
                and (len(files) == 1 or croissant.effective_licence(r, pkg.descriptor) == lic)]
        for r in here:
            if r.get("path") not in mapped.values():
                out.append(Finding("E", "table has no FileObject in the Croissant distribution", f"{path} {r.get('path')}"))
            if r.get("lusmid:role") == "fileset-index" and not filesets:
                out.append(Finding("E", "FileSet index table but no cr:FileSet in the distribution (R5-19)",
                                   f"{path} {r.get('path')}"))
        record_sets = _as_list(d.get("recordSet"))
        if not record_sets:
            out.append(Finding("E", "no recordSet", path))
        for rs in record_sets:
            if not isinstance(rs, dict):
                out.append(Finding("E", "recordSet entry is not an object", path))
                continue
            where = f"{path} recordSet {rs.get('@id')}"
            fields = _as_list(rs.get("field"))
            if not rs.get("@id") or not fields:
                out.append(Finding("E", "RecordSet needs @id and at least one field", where))
                continue
            fids = {f.get("@id") for f in fields if isinstance(f, dict) and isinstance(f.get("@id"), str)}
            for k in _as_list(rs.get("key")):
                if _ref_id(k) not in fids:
                    out.append(Finding("E", f"key {_ref_id(k)!r} is not a field of the RecordSet", where))
            used = set()
            for f in fields:
                if not isinstance(f, dict):
                    continue
                fw = f"{where} field {f.get('@id')}"
                if not f.get("dataType"):
                    out.append(Finding("E", "field has no dataType", fw))
                src = f.get("source") if isinstance(f.get("source"), dict) else {}
                if not src and isinstance(rs.get("data"), list):
                    continue  # inline data (the splits RecordSet of R5-20c) has no file source
                fo = _ref_id(src.get("fileObject")) or _ref_id(src.get("fileSet"))
                col = (src.get("extract") or {}).get("column") if isinstance(src.get("extract"), dict) else None
                if fo not in ids:
                    out.append(Finding("E", f"field source {fo!r} is not in distribution", fw))
                    continue
                if col is None:
                    if ids[fo].get("@type") == "cr:FileSet":
                        continue  # file-property extracts (FileSet content, file name) need no column
                    out.append(Finding("E", "field over a table FileObject has no extract.column, so it yields no "
                                            "values from the file", fw))
                    continue
                if not isinstance(col, str):  # P50: a number or list here crashed the column comparison
                    out.append(Finding("E", f"extract.column must be a column name (a string), not {col!r}", fw))
                    continue
                used.add((fo, col))
            for fo in sorted({fo for fo, _ in used}):
                target = by_path.get(mapped.get(fo))
                if target is None:
                    continue
                declared = [f.get("name") for f in (tables.table_schema(pkg, target) or {}).get("fields") or []
                            if isinstance(f, dict) and isinstance(f.get("name"), str)]  # else P1-DP-01 fails (P50)
                cols = {c for f_, c in used if f_ == fo}
                for name in declared:
                    if name not in cols:
                        out.append(Finding("E", f"descriptor field {name!r} of {target.get('path')} is not mapped by "
                                                "any Croissant field", where))
                t = tables.read(pkg, target)
                if t.error:
                    out.append(Finding("E", f"RecordSet source cannot be read: {t.error}", where))
                    continue
                for _, col in sorted(x for x in used if x[0] == fo):
                    if col not in t.header:
                        out.append(Finding("E", f"column {col!r} not in {target.get('path')}", where))
                if not t.rows:
                    out.append(Finding("E", "RecordSet yields no records: the table is empty", where))
    out += _split_findings(pkg, opts, files)
    return out


def _split_findings(pkg, opts, files):
    """R5-20c (CODE01-B CC-19, owner decision U1): at Level 3 a Croissant file declares the splits of
    evidence/splits.csv: its FileObject, a `splits` RecordSet of dataType cr:Split mapping train, tune and test to
    cr:TrainingSplit, cr:ValidationSplit and cr:TestSplit, and a `split_assignment` RecordSet with the fields table
    (when splits.csv has that column), record_id and split, split referencing splits/name."""
    if int(getattr(opts, "level", 1) or 1) < 3:
        return []
    r = croissant.splits_resource(pkg.descriptor)
    if r is None:
        return []  # no splits.csv: the Level 3 checks report the missing artefact
    want_cols = ["record_id", "split"] + (["table"] if "table" in croissant._splits_header(pkg) else [])
    problems = {}
    for path in files:
        d, _err = _load(pkg, path)
        if d is None:
            continue
        miss = []
        fos = [x for x in _as_list(d.get("distribution")) if isinstance(x, dict) and x.get("@type") == "cr:FileObject"
               and x.get("contentUrl") == croissant.SPLITS_PATH]
        if not fos:
            miss.append(f"no cr:FileObject for {croissant.SPLITS_PATH}")
        rss = {x.get("@id"): x for x in _as_list(d.get("recordSet")) if isinstance(x, dict)}
        sp = rss.get(croissant.SPLIT_RS)
        if not sp or sp.get("dataType") not in ("cr:Split", "http://mlcommons.org/croissant/Split"):
            miss.append(f"no {croissant.SPLIT_RS!r} RecordSet with dataType cr:Split")
        else:
            got = {str(x.get("splits/name")): x.get("splits/url") for x in _as_list(sp.get("data"))
                   if isinstance(x, dict)}
            for name, url in croissant.SPLIT_URLS:
                if got.get(name) != url:
                    miss.append(f"the {croissant.SPLIT_RS!r} RecordSet does not map {name} to {url}")
        asg = rss.get(croissant.ASSIGN_RS)
        if not asg:
            miss.append(f"no {croissant.ASSIGN_RS!r} RecordSet")
        else:
            fids = {f.get("@id"): f for f in _as_list(asg.get("field")) if isinstance(f, dict)}
            fo_ids = {x.get("@id") for x in fos}
            for c in want_cols:
                f = fids.get(f"{croissant.ASSIGN_RS}/{c}")
                src = f.get("source") if isinstance(f, dict) and isinstance(f.get("source"), dict) else {}
                col = src.get("extract", {}).get("column") if isinstance(src.get("extract"), dict) else None
                if f is None or _ref_id(src.get("fileObject")) not in fo_ids or col != c:
                    miss.append(f"the {croissant.ASSIGN_RS!r} RecordSet has no field {c} read from column {c} of "
                                f"{croissant.SPLITS_PATH}")
                elif c == "split":
                    ref = f.get("references") if isinstance(f.get("references"), dict) else {}
                    if _ref_id(ref.get("field")) != "splits/name":
                        miss.append(f"the {croissant.ASSIGN_RS!r} field split does not reference splits/name")
        if not miss:
            return []
        problems[path] = miss
    return [Finding("E", f"the Croissant view does not declare the splits of {croissant.SPLITS_PATH} at Level 3: "
                         f"{'; '.join(m[:4])}; rebuild it with `lusmid build` (R5-20c)", path)
            for path, m in problems.items()]


@check("P1-CRS-02", "conformsTo lists Croissant 1.1, RAI 1.0 and the LUSMID IRI; minimal RAI and provenance fields")
def crs_02(pkg, opts):
    out = []
    spec = pkg.lusmid.get("spec", "https://w3id.org/lusmid/spec/0.1")
    for path in _expected_files(pkg):
        d, err = _load(pkg, path)
        if d is None:
            out.append(Finding("E", err, path))
            continue
        ct = _as_list(d.get("conformsTo"))
        for iri in (croissant.CROISSANT_11, croissant.RAI_10, spec):
            if iri not in ct:
                out.append(Finding("E", f"conformsTo does not list {iri} (R5-15)", path))
        ctx = d.get("@context") if isinstance(d.get("@context"), dict) else {}
        if not str(ctx.get("lusmid", "")).startswith("https://w3id.org/lusmid/"):
            out.append(Finding("E", "LUSMID terms are not declared under one prefix 'lusmid' in @context (R5-15)", path))
        if "sdVersion" in d and str(d["sdVersion"]) in (spec, "0.1"):
            out.append(Finding("E", "sdVersion holds the LUSMID version; it is for the metadata version only (R5-16)",
                               path))
        for k in croissant.RAI_KEYS:
            v = d.get(k)
            if k == "rai:hasSyntheticData":
                if not isinstance(v, bool):
                    out.append(Finding("E", f"{k} must be true or false (R5-17)", path))
            elif not (isinstance(v, str) and v.strip()) and not (
                    isinstance(v, list) and v and all(isinstance(x, str) and x.strip() for x in v)):
                out.append(Finding("E", f"{k} is missing or empty (R5-17)", path))
        st = d.get("lusmid:syntheticDataStatus")
        if st not in croissant.SYNTHETIC_STATUS:
            out.append(Finding("E", "lusmid:syntheticDataStatus must be none, train_tune_only or includes_test (R5-17)",
                               path))
        elif isinstance(d.get("rai:hasSyntheticData"), bool) and d["rai:hasSyntheticData"] != (st != "none"):
            out.append(Finding("E", "rai:hasSyntheticData and lusmid:syntheticDataStatus disagree", path))
    return out


def _many_licences(pkg):
    lics = croissant.all_licences(pkg.descriptor)  # package and resource-level licences (R5-18)
    return (True, "") if len(lics) > 1 else (False, "the package has one licence")


@check("P1-CRS-03", "One Croissant file per licence, each listing only its resources (R5-18)", applies=_many_licences)
def crs_03(pkg, opts):
    out = []
    files = _expected_files(pkg)
    if pkg.exists("croissant.json"):
        out.append(Finding("E", "a package with more than one licence has no single croissant.json; it has "
                                f"{', '.join(sorted(files))} (R5-18)", "croissant.json"))
    by_path = {r.get("path"): r for r in pkg.resources}
    tables_seen = {}
    for path, lic in files.items():
        d, err = _load(pkg, path)
        if d is None:
            out.append(Finding("E", f"{err}: one Croissant file per licence (R5-18)", path))
            continue
        want = croissant.licence_url(croissant.all_licences(pkg.descriptor).get(lic, {"name": lic or ""}))
        if d.get("license") != want:
            out.append(Finding("E", f"license is {d.get('license')!r}, expected {want!r}", path))
        for item in _as_list(d.get("distribution")):
            cu = item.get("contentUrl") if isinstance(item, dict) else None
            r = by_path.get(cu)
            if r is None:
                continue
            got = croissant.effective_licence(r, pkg.descriptor)
            if got != lic:
                out.append(Finding("E", f"lists {cu} whose licence is {got!r}, not {lic!r}", path))
            tables_seen.setdefault(cu, []).append(path)
    for r in pkg.resources:
        if r.get("type") != "table" or r.get("lusmid:role") in ("view", "card"):
            continue
        if croissant.effective_licence(r, pkg.descriptor) is None:
            out.append(Finding("E", "table has no resource-level `licenses`, so it cannot be placed in a per-licence "
                                    "Croissant file", str(r.get("path"))))
        elif r.get("path") not in tables_seen:
            out.append(Finding("E", "table is in no Croissant file", str(r.get("path"))))
    return out
