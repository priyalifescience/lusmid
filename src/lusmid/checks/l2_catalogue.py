"""Level 2 checks P1-CAT-01 (dcat.jsonld, DCAT-AP 3.0.1), P1-ODCS-01 and P1-ODCS-02 (odcs.yaml, ODCS v3.2.0)
(spec 4.5, 5.8.2, 5.8.3). Owner: P20.

Offline only (R15-03): the DCAT-AP 3.0.1 SHACL shapes, their vocabulary imports and the ODCS v3.2.0 JSON Schema
are read from data/schemas/vendor/, and each file's sha256 is checked against vendor/SOURCES.json before use. No
owl:imports are followed and no JSON-LD context is fetched.

P1-CAT-01 runs pySHACL (no inference) with the shapes in two sets:
  mandatory and range shapes (shapes.ttl + range.ttl), with the vocabulary imports as the ontology graph:
      a sh:Violation fails (E), any lower severity warns (W)
  recommended-property shapes (shapes_recommended.ttl): every result warns (W)
Only results about nodes of dcat.jsonld itself are reported (the vocabulary files hold nodes of their own).

Patched shapes (P28, build/spec_issues_P28_catalogue.md row 1). The published shapes.ttl links
:DateOrDateTimeDataType_Shape from five property shapes (CatalogRecord dct:modified, Dataset dct:modified and
dct:issued, PeriodOfTime dcat:startDate and dcat:endDate) with `sh:shape`, which is not a SHACL Core term, so no
SHACL processor runs those date checks. P1-CAT-01 therefore reads shacl/shapes.lusmid-patched.ttl, made from the
unchanged shapes.ttl by patch_shapes() below (sh:shape -> sh:node on exactly those five links, plus a comment
header naming the original sha256). Both files carry their sha256 in vendor/SOURCES.json; the original stays byte
for byte. Rebuild the copy with: python scripts/patch_dcat_shapes.py
"""
import contextlib
import functools
import hashlib
import json
import logging
import os
import re
import warnings

from .. import cards, tables
from ..registry import Finding, NotRun, check
from ..croissant import LUSMID_TERMS, all_licences, effective_licence
from ..views_l2 import ACCESS_RIGHTS, DEFAULT_SPEC, ODCS_API_VERSION, provenance_source_systems
from ..views_l2 import _base as view_base, _schema_iri as view_schema_iri, dcat_licence_iri, licence_iris
from ..package import resource_list

VENDOR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "schemas", "vendor")
DCAT_DIR = "dcat-ap-3.0.1"
SHAPES_MAIN = ("shacl/shapes.ttl", "shacl/range.ttl")
# vendored file -> LUSMID-patched copy used in its place (see the module text)
PATCHED = {"shacl/shapes.ttl": "shacl/shapes.lusmid-patched.ttl"}
SHAPE_LINK_BUG = b"sh:shape :DateOrDateTimeDataType_Shape"
SHAPE_LINK_FIX = b"sh:node :DateOrDateTimeDataType_Shape"
SHAPE_LINK_COUNT = 5
SHAPES_RECOMMENDED = ("shacl/shapes_recommended.ttl",)
IMPORTS = ("imports/dcat2.ttl", "imports/dublin_core_terms.ttl", "imports/foaf.rdf", "imports/locn.ttl",
           "imports/spdx-ontology.owl.xml", "imports/prov-o.ttl", "imports/time.ttl", "imports/vcard.ttl",
           "imports/adms.ttl")
ODCS_SCHEMA = "odcs-json-schema-v3.2.0.json"
MAX_FINDINGS = 40


class VendorError(Exception):
    pass


@contextlib.contextmanager
def _quiet_rdflib():
    """rdflib logs a traceback for every ill-typed literal (for example "2026-13-45"^^xsd:date); the shapes report
    such a value as a finding, so the log lines are noise on the console."""
    log = logging.getLogger("rdflib.term")
    old = log.level
    log.setLevel(logging.CRITICAL)
    try:
        yield
    finally:
        log.setLevel(old)


@functools.lru_cache(maxsize=None)
def _sources():
    with open(os.path.join(VENDOR, "SOURCES.json"), encoding="utf-8") as f:
        d = json.load(f)
    out = {}
    for s in d.get("additional") or []:
        for rel, info in (s.get("files") or {}).items():
            out[rel] = (info.get("sha256"), info.get("url"))
    return out


@functools.lru_cache(maxsize=None)
def vendor_bytes(rel):
    """Bytes of a vendored file after checking its sha256 against SOURCES.json (R15-02, R15-03)."""
    want = (_sources().get(rel) or (None, None))[0]
    path = os.path.join(VENDOR, *rel.split("/"))
    if not want:
        raise VendorError(f"vendored file {rel} has no sha256 in data/schemas/vendor/SOURCES.json")
    if not os.path.isfile(path):
        raise VendorError(f"vendored file {rel} is missing")
    with open(path, "rb") as f:
        data = f.read()
    if hashlib.sha256(data).hexdigest() != want:
        raise VendorError(f"vendored file {rel} does not match its sha256 in SOURCES.json")
    return data


def patch_shapes(raw: bytes) -> bytes:
    """The LUSMID-patched copy of DCAT-AP 3.0.1 shapes.ttl: `sh:shape :DateOrDateTimeDataType_Shape` (not SHACL
    Core, so never evaluated) becomes `sh:node`, on exactly the five property shapes that use it. Anything else
    in the file is unchanged. Raises VendorError when the upstream file no longer has exactly those five links."""
    n = raw.count(SHAPE_LINK_BUG)
    if n != SHAPE_LINK_COUNT:
        raise VendorError(f"shapes.ttl has {n} 'sh:shape :DateOrDateTimeDataType_Shape' links, the patch expects "
                          f"{SHAPE_LINK_COUNT}: review the patch against the new upstream file")
    header = (b"# LUSMID patch of DCAT-AP 3.0.1 shacl/shapes.ttl (sha256 " + hashlib.sha256(raw).hexdigest().encode()
              + b"): the 5 links 'sh:shape :DateOrDateTimeDataType_Shape' are replaced by\n"
              b"# 'sh:node :DateOrDateTimeDataType_Shape' (sh:shape is not a SHACL Core term, so the date checks were "
              b"never run).\n"
              b"# Made by scripts/patch_dcat_shapes.py; see build/spec_issues_P28_catalogue.md. Nothing else is "
              b"changed.\n")
    return header + raw.replace(SHAPE_LINK_BUG, SHAPE_LINK_FIX)


def _graph(rels):
    import rdflib
    g = rdflib.Graph()
    for rel in rels:
        if rel in PATCHED:  # the original must still match its sha256, and the copy must be exactly its patch
            if patch_shapes(vendor_bytes(f"{DCAT_DIR}/{rel}")) != vendor_bytes(f"{DCAT_DIR}/{PATCHED[rel]}"):
                raise VendorError(f"vendored file {DCAT_DIR}/{PATCHED[rel]} is not the patch of {rel}: rebuild it "
                                  f"with scripts/patch_dcat_shapes.py")
        full = f"{DCAT_DIR}/{PATCHED.get(rel, rel)}"
        fmt = "xml" if rel.endswith((".rdf", ".xml")) else "turtle"
        url = (_sources().get(full) or (None, None))[1]  # base IRI = the URL the file was retrieved from
        g.parse(data=vendor_bytes(full), format=fmt, publicID=url or f"https://w3id.org/lusmid/vendor/{full}")
    return g


@functools.lru_cache(maxsize=None)
def dcat_shapes():
    """(mandatory+range shapes graph, recommended shapes graph, ontology graph of the vocabulary imports)."""
    return _graph(SHAPES_MAIN), _graph(SHAPES_RECOMMENDED), _graph(IMPORTS)


@functools.lru_cache(maxsize=None)
def odcs_validator():
    from jsonschema import Draft201909Validator
    schema = json.loads(vendor_bytes(ODCS_SCHEMA).decode("utf-8"))
    return Draft201909Validator(schema)


# ---- P1-CAT-01 ----------------------------------------------------------------------------------------------

DCAT_VIEW = "dcat.jsonld"
PREFIXES = {"dcat": "http://www.w3.org/ns/dcat#", "dct": "http://purl.org/dc/terms/", "foaf": "http://xmlns.com/foaf/0.1/",
            "vcard": "http://www.w3.org/2006/vcard/ns#", "skos": "http://www.w3.org/2004/02/skos/core#",
            "spdx": "http://spdx.org/rdf/terms#", "adms": "http://www.w3.org/ns/adms#",
            "dcatap": "http://data.europa.eu/r5r/", "dqv": "http://www.w3.org/ns/dqv#",
            "prov": "http://www.w3.org/ns/prov#", "odrl": "http://www.w3.org/ns/odrl/2/",
            "time": "http://www.w3.org/2006/time#", "locn": "http://www.w3.org/ns/locn#"}
COMPONENTS = {"MinCountConstraintComponent": "is missing (sh:minCount {minCount})",
              "MaxCountConstraintComponent": "has more values than allowed (sh:maxCount {maxCount})",
              "ClassConstraintComponent": "value is not a {class} (sh:class)",
              "NodeKindConstraintComponent": "value is not a {nodeKind} (sh:nodeKind)",
              "DatatypeConstraintComponent": "value does not have datatype {datatype} (sh:datatype)",
              "NodeConstraintComponent": "value does not match its node shape (sh:node)"}


def _remote_contexts(x, out):
    """JSON-LD contexts given by URL (never fetched, R15-03)."""
    if isinstance(x, dict):
        for k, v in x.items():
            if k in ("@context", "@import"):
                for c in (v if isinstance(v, list) else [v]):
                    if isinstance(c, str):
                        out.append(c)
                    else:
                        _remote_contexts(c, out)
            else:
                _remote_contexts(v, out)
    elif isinstance(x, list):
        for v in x:
            _remote_contexts(v, out)
    return out


def _q(node):
    s = str(node)
    for p, ns in PREFIXES.items():
        if s.startswith(ns):
            return f"{p}:{s[len(ns):]}"
    return s


def _label(g, node):
    import rdflib
    if isinstance(node, rdflib.URIRef):
        return f"<{node}>"
    types = sorted(_q(t) for t in g.objects(node, rdflib.RDF.type))
    parent = sorted((_q(p), _label(g, s)) for s, p in g.subject_predicates(node) if s != node)
    where = f" under {parent[0][1]} {parent[0][0]}" if parent else ""
    return f"[{', '.join(types) or 'node'}{where}]"


def _shacl_findings(data, shapes, ont, set_name, fail):
    import pyshacl
    import rdflib
    SH = rdflib.Namespace("http://www.w3.org/ns/shacl#")
    _, results, _ = pyshacl.validate(data, shacl_graph=shapes, ont_graph=ont, inference="none", advanced=False,
                                     meta_shacl=False, do_owl_imports=False, allow_warnings=True,
                                     abort_on_first=False)
    own = set(data.subjects())
    out = set()
    for r in results.subjects(rdflib.RDF.type, SH.ValidationResult):
        focus = results.value(r, SH.focusNode)
        if focus not in own:
            continue
        path = results.value(r, SH.resultPath)
        comp = str(results.value(r, SH.sourceConstraintComponent) or "").rsplit("#", 1)[-1]
        src = results.value(r, SH.sourceShape)
        params = {k: _q(shapes.value(src, SH[k])) if src is not None and shapes.value(src, SH[k]) is not None else "?"
                  for k in ("minCount", "maxCount", "class", "nodeKind", "datatype")}
        text = COMPONENTS.get(comp, comp or "constraint not met").format(**params)
        node = shapes.value(src, SH.node) if src is not None and comp == "NodeConstraintComponent" else None
        if node is not None and shapes.value(node, SH.message) is not None:  # e.g. the date shape's own message
            text += f": {shapes.value(node, SH.message)}"
        val = results.value(r, SH.value)
        if isinstance(val, (rdflib.URIRef, rdflib.Literal)):
            text += f" (value {val})"
        sev = str(results.value(r, SH.resultSeverity) or "").rsplit("#", 1)[-1]
        e = "E" if fail and sev == "Violation" else "W"
        out.add((e, f"DCAT-AP 3.0.1 {set_name} shape: {_label(data, focus)} {_q(path) if path else ''} {text} "
                    f"(P1-CAT-01)"))
    return sorted(out, key=lambda x: (x[0], x[1]))


@check("P1-CAT-01", "dcat.jsonld meets the DCAT-AP 3.0.1 SHACL shapes (mandatory and range fail, recommended "
                    "warn); R5-26, R5-27", level=2)
def cat_01(pkg, opts):
    import rdflib
    if not pkg.exists(DCAT_VIEW):
        return [Finding("E", "dcat.jsonld not found: a public package needs it from Level 2; generate it with lusmid "
                             "build (L2-6, 5.8.3)", DCAT_VIEW)]
    try:
        with open(pkg.path(DCAT_VIEW), encoding="utf-8") as f:
            doc = json.load(f)
    except (ValueError, UnicodeDecodeError) as e:
        return [Finding("E", f"dcat.jsonld is not valid UTF-8 JSON: {e}", DCAT_VIEW)]
    remote = _remote_contexts(doc, [])
    if remote:
        return [Finding("E", f"dcat.jsonld uses a JSON-LD context by URL ({remote[0]}); contexts must be inline, "
                             "nothing is fetched (R15-03)", DCAT_VIEW)]
    try:
        with warnings.catch_warnings(), _quiet_rdflib():  # rdflib's JSON-LD parser warns about its own internals
            warnings.simplefilter("ignore", DeprecationWarning)
            data = rdflib.Graph().parse(data=json.dumps(doc), format="json-ld", base="urn:lusmid:dcat-view:")
    except Exception as e:  # noqa: BLE001  (any parser error is a finding about the file)
        return [Finding("E", f"dcat.jsonld cannot be read as JSON-LD: {type(e).__name__}: {e}", DCAT_VIEW)]
    try:
        main, recommended, ont = dcat_shapes()
    except VendorError as e:
        raise NotRun(f"DCAT-AP 3.0.1 shapes unusable: {e}")
    out = []
    with _quiet_rdflib():
        found = _shacl_findings(data, main, ont, "mandatory/range", True)
        found += _shacl_findings(data, recommended, ont, "recommended", False)
    for sev, msg in found[:MAX_FINDINGS]:
        out.append(Finding(sev, msg, DCAT_VIEW))
    if len(found) > MAX_FINDINGS:
        out.append(Finding("W", f"{len(found) - MAX_FINDINGS} more DCAT-AP shape results not listed", DCAT_VIEW))
    out += _rules_r5_26_27(pkg, data)
    return out


def _rules_r5_26_27(pkg, g):
    import rdflib
    DCAT = rdflib.Namespace(PREFIXES["dcat"])
    DCT = rdflib.Namespace(PREFIXES["dct"])
    out = []
    datasets = sorted(set(g.subjects(rdflib.RDF.type, DCAT.Dataset)), key=str)
    if len(datasets) != 1:
        return [Finding("E", f"dcat.jsonld describes {len(datasets)} dcat:Dataset nodes; one is expected (5.8.3)",
                        DCAT_VIEW)]
    ds = datasets[0]
    spec = str(pkg.lusmid.get("spec") or DEFAULT_SPEC)
    if rdflib.URIRef(spec) not in set(g.objects(ds, DCT.conformsTo)):
        out.append(Finding("E", f"the Dataset's dct:conformsTo does not list the LUSMID spec IRI {spec} (R5-26)",
                           DCAT_VIEW))
    rights = sorted(str(x) for x in g.objects(ds, DCT.accessRights))
    want = ACCESS_RIGHTS.get(pkg.access)
    if not rights:
        out.append(Finding("E", "the Dataset has no dct:accessRights; use the EU access-rights table "
                                "(PUBLIC, RESTRICTED or NON_PUBLIC) (R5-26)", DCAT_VIEW))
    elif any(r not in ACCESS_RIGHTS.values() for r in rights):
        out.append(Finding("E", f"dct:accessRights {rights[0]} is not from the EU access-rights table (PUBLIC, "
                                "RESTRICTED, NON_PUBLIC) (R5-26)", DCAT_VIEW))
    elif want and rights != [want]:
        out.append(Finding("E", f"dct:accessRights is {', '.join(rights)}, but lusmid.access {pkg.access} needs "
                                f"{want} (R5-26)", DCAT_VIEW))
    if list(g.objects(ds, DCT.license)):
        out.append(Finding("E", "the Dataset carries dct:license; DCAT-AP 3.0.1 places licences on each "
                                "Distribution (R5-27)", DCAT_VIEW))
    dists = sorted(set(g.objects(ds, DCAT.distribution)), key=str)
    if not dists and any(tables.is_table(r) for r in pkg.resources):
        out.append(Finding("E", "the Dataset has no dcat:distribution, so no licence can sit on a Distribution "
                                "(R5-27)", DCAT_VIEW))
    for d in dists:
        label = _label(g, d)
        if not list(g.objects(d, DCT.license)):
            out.append(Finding("E", f"Distribution {label} has no dct:license (R5-27)", DCAT_VIEW))
        if not list(g.objects(d, DCT.conformsTo)):
            out.append(Finding("E", f"Distribution {label} has no dct:conformsTo pointing to its Table Schema (R5-27)",
                               DCAT_VIEW))
    out += _r5_27_per_table(pkg, g, dists)
    return out


def _same_iri(got, want):
    """An IRI in the graph against the one the view should carry; a relative one (a LicenseRef path) was resolved
    against the parser's base, so only its end is compared."""
    return got == want or (not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", want) and got.endswith("/" + want.lstrip("/")))


def _r5_27_per_table(pkg, g, dists):
    """R5-27 per table (P28): exactly one Distribution per table resource, matched by lusmid:path (dct:title =
    resource name as fallback); its dct:conformsTo names that table's own Table Schema (the IRI the view generator
    uses) and no other table's; its dct:license is the resource's effective licence. A Distribution that stands for
    no table cannot point to "its Table Schema" and fails."""
    import rdflib
    DCT = rdflib.Namespace(PREFIXES["dct"])
    LPATH = rdflib.URIRef(LUSMID_TERMS + "path")
    desc = pkg.descriptor
    base = view_base(desc)
    lics = all_licences(desc)
    tabs = [(i, r) for i, r in enumerate(resource_list(desc)) if isinstance(r, dict) and tables.is_table(r)]
    by_path = {str(r.get("path", "")): (i, r) for i, r in tabs}
    by_name = {str(r.get("name", i)): (i, r) for i, r in tabs}
    schema_iri = {str(r.get("name", i)): view_schema_iri(base, r, i) for i, r in tabs}
    out, seen = [], {}
    for d in dists:
        label = _label(g, d)
        hit = next((by_path[str(p)] for p in g.objects(d, LPATH) if str(p) in by_path), None) or next(
            (by_name[str(t)] for t in g.objects(d, DCT.title) if str(t) in by_name), None)
        if hit is None:
            out.append(Finding("E", f"Distribution {label} names no table of the package (lusmid:path or dct:title); "
                                    f"each Distribution stands for one table and points to its Table Schema (R5-27)",
                               DCAT_VIEW))
            continue
        i, r = hit
        name = str(r.get("name", i))
        seen.setdefault(name, []).append(d)
        conforms = {str(x) for x in g.objects(d, DCT.conformsTo)}
        want = schema_iri[name]
        if conforms and not any(_same_iri(c, want) for c in conforms):
            out.append(Finding("E", f"Distribution {label} of table {name}: dct:conformsTo does not point to its own "
                                    f"Table Schema {want} (R5-27)", DCAT_VIEW))
        other = sorted(n for n, iri in schema_iri.items() if n != name and any(_same_iri(c, iri) for c in conforms))
        if other:
            out.append(Finding("E", f"Distribution {label} of table {name}: dct:conformsTo points to the Table Schema "
                                    f"of {', '.join(other)} (R5-27)", DCAT_VIEW))
        lic = effective_licence(r, desc)
        got = sorted(str(x) for x in g.objects(d, DCT.license))
        if lic and got:
            want_lic = dcat_licence_iri(lic, lics)
            if len(got) != 1 or not any(_same_iri(got[0], x) for x in licence_iris(lic, lics)):
                out.append(Finding("E", f"Distribution {label} of table {name}: dct:license is {', '.join(got)}, "
                                        f"but the resource's licence {lic} is {want_lic} (R5-27)", DCAT_VIEW))
    if dists:
        for name in sorted(by_name):
            n = len(seen.get(name, []))
            if n != 1:
                out.append(Finding("E", f"table {name} has {n} Distributions in dcat.jsonld; one Distribution per "
                                        f"table is expected (R5-27)", DCAT_VIEW))
    return out


# ---- P1-ODCS-01 ---------------------------------------------------------------------------------------------

ODCS_VIEW = "odcs.yaml"


def read_odcs(pkg):
    """(document or None, findings)."""
    if not pkg.exists(ODCS_VIEW):
        return None, [Finding("E", "odcs.yaml not found: an internal or restricted package needs it from Level 2; "
                                   "generate it with lusmid build (L2-6, 5.8.2)", ODCS_VIEW)]
    import yaml
    try:
        with open(pkg.path(ODCS_VIEW), encoding="utf-8") as f:
            doc = yaml.safe_load(f)
    except (yaml.YAMLError, UnicodeDecodeError) as e:
        return None, [Finding("E", f"odcs.yaml is not valid UTF-8 YAML: {e}", ODCS_VIEW)]
    if not isinstance(doc, dict):
        return None, [Finding("E", "odcs.yaml must hold a YAML mapping (a data contract)", ODCS_VIEW)]
    return doc, []


def _custom_properties(x, path="", out=None):
    """Every customProperties entry anywhere in the document: [(path, entry)]."""
    out = [] if out is None else out
    if isinstance(x, dict):
        for k, v in x.items():
            p = f"{path}.{k}" if path else k
            if k == "customProperties" and isinstance(v, list):
                for i, e in enumerate(v):
                    out.append((f"{p}[{i}]", e))
            _custom_properties(v, p, out)
    elif isinstance(x, list):
        for i, v in enumerate(x):
            _custom_properties(v, f"{path}[{i}]", out)
    return out


def _cp_value(props, name):
    for e in props or []:
        if isinstance(e, dict) and e.get("property") == name:
            return True, e.get("value")
    return False, None


def _err_path(e):
    return "/".join(str(p) for p in e.absolute_path) or "(top)"


@check("P1-ODCS-01", "odcs.yaml meets the ODCS v3.2.0 JSON Schema; LUSMID customProperties carry vendor lusmid; "
                     "lusmid:packageHash matches (R5-21, R5-24)", level=2)
def odcs_01(pkg, opts):
    doc, out = read_odcs(pkg)
    if doc is None:
        return out
    try:
        v = odcs_validator()
    except VendorError as e:
        raise NotRun(f"ODCS v3.2.0 JSON Schema unusable: {e}")
    errs = sorted(v.iter_errors(doc), key=lambda e: (_err_path(e), e.message))
    for e in errs[:MAX_FINDINGS]:
        out.append(Finding("E", f"ODCS v3.2.0 JSON Schema: {_err_path(e)}: {e.message[:300]}", ODCS_VIEW))
    if len(errs) > MAX_FINDINGS:
        out.append(Finding("E", f"{len(errs) - MAX_FINDINGS} more ODCS schema errors", ODCS_VIEW))
    if doc.get("apiVersion") != ODCS_API_VERSION:
        out.append(Finding("E", f"apiVersion is {doc.get('apiVersion')!r}; LUSMID uses {ODCS_API_VERSION} (R5-21)",
                           ODCS_VIEW))
    if doc.get("kind") != "DataContract":
        out.append(Finding("E", f"kind is {doc.get('kind')!r}; it must be DataContract (R5-21)", ODCS_VIEW))
    for path, e in _custom_properties(doc):
        if isinstance(e, dict) and str(e.get("property", "")).startswith("lusmid:") and e.get("vendor") != "lusmid":
            out.append(Finding("E", f"{path}: LUSMID custom property {e.get('property')} has vendor "
                                    f"{e.get('vendor')!r}, not 'lusmid' (R5-24)", ODCS_VIEW))
    has, value = _cp_value(doc.get("customProperties"), "lusmid:packageHash")
    canon = getattr(pkg, "canonical_hash", None)
    if canon is None:
        from ..hashing import canonical_hash
        try:
            canon = canonical_hash(pkg.descriptor)
        except ValueError as e:  # P50: no RFC 8785 form (NaN, Infinity, a lone surrogate); P1-HASH-01 fails too
            out.append(Finding("E", f"datapackage.json has no RFC 8785 canonical form, so lusmid:packageHash cannot "
                                    f"be compared: {e} (R5-08, R5-14)", ODCS_VIEW))
            return out + _r5_21_content(pkg, doc)
    if not has:
        out.append(Finding("E", "top-level customProperties carry no lusmid:packageHash (R5-14)", ODCS_VIEW))
    elif value != canon:
        out.append(Finding("E", f"lusmid:packageHash {value} does not match the canonical hash {canon}: regenerate "
                                "odcs.yaml with lusmid build (R5-14)", ODCS_VIEW))
    out += _r5_21_content(pkg, doc)
    return out


def _r5_21_content(pkg, doc):
    """R5-21: schema section from the Table Schemas, quality rules from quality.json, team from governance IDs."""
    from .. import level2
    out = []
    def _lst(v):
        return v if isinstance(v, list) else []

    objs = {o.get("name"): o for o in _lst(doc.get("schema")) if isinstance(o, dict) and isinstance(o.get("name"), str)}
    for r, sch in tables.table_resources(pkg):
        name = r.get("name")
        want = [str(f.get("name")) for f in _lst((sch or {}).get("fields")) if isinstance(f, dict)]
        o = objs.get(name) if isinstance(name, str) else None  # P50: a name that is not a string fails P1-DP-01
        if o is None:
            out.append(Finding("E", f"schema section has no object for table {name} (R5-21)", ODCS_VIEW))
            continue
        got = [str(p.get("name")) for p in _lst(o.get("properties")) if isinstance(p, dict)]
        if got != want:
            out.append(Finding("E", f"schema object {name} lists properties {got}, the Table Schema has {want} "
                                    "(R5-21)", ODCS_VIEW))
    q, _ = level2.quality(pkg)
    q = q if isinstance(q, dict) else {}  # a quality.json that is not an object fails P1-QUA-01 (P50)
    ids = set()
    for _, e in _custom_properties(doc):
        if isinstance(e, dict) and e.get("property") == "lusmid:claimId":
            ids.add(str(e.get("value")))
    for c in (q or {}).get("claims") or []:
        if isinstance(c, dict) and c.get("id") and str(c["id"]) not in ids:
            out.append(Finding("E", f"quality.json claim {c['id']} has no quality rule in odcs.yaml (R5-21)",
                               ODCS_VIEW))
    gov = pkg.lusmid.get("governance") if isinstance(pkg.lusmid.get("governance"), dict) else {}
    team = doc.get("team") if isinstance(doc.get("team"), dict) else {}
    users = {m.get("username") for m in team.get("members") or [] if isinstance(m, dict)}
    for key in sorted(gov):
        v = gov[key]
        if isinstance(v, dict) and isinstance(v.get("id"), str) and isinstance(v.get("role"), str) \
                and v["id"] not in users:
            out.append(Finding("E", f"team has no member {v['id']} for governance.{key} ({v['role']}) (R5-21)",
                               ODCS_VIEW))
    return out


# ---- P1-ODCS-02 ---------------------------------------------------------------------------------------------

# Credential scanner (R5-22 servers, R5-35 lakehouse catalog, 5.7 pointer uri). P28 rule, logged in
# build/spec_issues_P28_catalogue.md: a key is a credential key when its name, split into words (snake, kebab,
# camel case) and joined, contains one of SECRET_WORDS (db_password, PGPASSWORD, aws_secret_access_key, x-api-key,
# storage_account_key, apiSecretKey ...) or one of its words is in SECRET_TOKENS (auth, sas, pwd ...). It is a hit
# only when its value looks like a secret: not empty, not a boolean, not a mechanism or state word
# (NON_SECRET_VALUES: kerberos, none, disabled ...), not a reference or placeholder (${VAR}, <...>, vault:...) and
# not prose (several words, one of them a common English word, such as "see vault"). Value patterns apply to
# every string whatever its key.
SECRET_WORDS = ("password", "passwd", "passphrase", "secret", "token", "credential", "apikey", "accesskey",
                "privatekey", "accountkey", "sharedkey", "masterkey", "signingkey", "sshkey", "connectionstring",
                "sharedaccess", "sastoken")
SECRET_TOKENS = {"pwd", "pass", "auth", "authorization", "sas", "sig", "signature", "pat", "bearer", "cookie"}
NON_SECRET_VALUES = {"none", "null", "nil", "n/a", "na", "-", "disabled", "enabled", "off", "on", "false", "true",
                     "no", "yes", "required", "optional", "not used", "not stored", "kerberos", "oauth", "oauth2",
                     "oidc", "openid", "iam", "ntlm", "ldap", "saml", "sso", "basic", "bearer", "digest", "token",
                     "mtls", "tls", "ssl", "x509", "certificate", "anonymous", "managed_identity", "managed-identity",
                     "managed identity", "msi", "service_principal", "keytab", "vault", "redacted", "masked",
                     "hidden", "sasl", "iam_role", "instance_profile", "workload_identity", "password", "apikey",
                     "api_key", "api-key", "key", "username_password", "user_password", "username/password"}
PROSE_WORDS = {"see", "in", "the", "from", "via", "by", "held", "stored", "kept", "managed", "not", "no", "is",
               "are", "a", "an", "of", "under", "per", "for", "with", "using", "use", "only", "outside", "at",
               "site", "never", "given", "here", "elsewhere", "provided", "separately", "on", "request"}
REFERENCE = re.compile(r"^(\*+|x{3,}|<[^<>]*>|\$\{[^}]*\}|\{\{[^}]*\}\}|%[A-Za-z_][A-Za-z0-9_]*%|\$[A-Z_][A-Z0-9_]*"
                       r"|(env|vault|secret|secretref|keyvault|ssm|secretsmanager|azure-keyvault|gcp-secret)"
                       r"[:/].*)$", re.I)
_PARAM_NAMES = (r"password|passwd|pwd|token|access_token|id_token|refresh_token|auth_token|api[-_]?key|apikey|secret"
                r"|client_secret|sig|signature|sas|sas_token|sastoken|accountkey|account_key|sharedaccesskey"
                r"|sharedaccesssignature|x-amz-security-token")
SECRET_VALUES = [
    (re.compile(r"[a-z][a-z0-9+.-]{0,30}://[^/\s:@]+:[^/\s@]*@", re.I), "user:password@ in a URI"),
    (re.compile(rf"(?:^|[?&;\s])(?:{_PARAM_NAMES})=([^&;\s]+)", re.I),
     "credential parameter in a URI or connection string"),
    (re.compile(r"[?&](?:X-Amz-Credential|X-Amz-Signature|X-Goog-Credential|X-Goog-Signature)=([^&\s]+)", re.I),
     "presigned URL credential or signature"),
    (re.compile(r"\bAuthorization\s*[:=]\s*(?:Basic|Bearer|Token|Digest|ApiKey|SharedKey)\s+\S{6,}", re.I),
     "Authorization header with a credential"),
    (re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"), "cloud access key ID"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "private key"),
    (re.compile(r"\bBearer\s+(?=[A-Za-z0-9._~+/-]*\d)[A-Za-z0-9._~+/-]{8,}=*", re.I), "bearer token"),
    (re.compile(r"\b(ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}|\bgithub_pat_[A-Za-z0-9_]{20,}"), "access token"),
    (re.compile(r"\bglpat-[A-Za-z0-9_-]{20,}"), "access token"),
    (re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"), "access token"),
    (re.compile(r"\bAIza[0-9A-Za-z_-]{35}"), "API key"),
    (re.compile(r"\bdapi[0-9a-f]{32}(-\d+)?\b"), "access token"),
    (re.compile(r"\bhf_[A-Za-z0-9]{30,}"), "access token"),
    (re.compile(r"\bya29\.[0-9A-Za-z_-]{20,}"), "access token"),
    (re.compile(r"\b[sr]k_(live|test)_[A-Za-z0-9]{16,}"), "secret key"),
    (re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"), "secret key"),
    (re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]+"), "signed token (JWT)"),
]
BASIC = re.compile(r"\bBasic\s+([A-Za-z0-9+/]{6,}={0,2})(?![A-Za-z0-9+/=])")


def _key_words(name):
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", str(name))
    s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", s)
    return [w for w in re.split(r"[^A-Za-z0-9]+", s.lower()) if w]


def is_secret_key(name) -> bool:
    """True when a key name says it holds a credential (see the rule above SECRET_WORDS)."""
    words = _key_words(name)
    joined = "".join(words)
    return any(w in joined for w in SECRET_WORDS) or bool(SECRET_TOKENS & set(words))


def is_placeholder(value) -> bool:
    """True for values that are no secret: empty, a mechanism or state word, a reference or placeholder, prose."""
    s = str(value).strip()
    if not s or s.lower() in NON_SECRET_VALUES or REFERENCE.match(s):
        return True
    words = re.findall(r"[A-Za-z']+", s.lower())
    return bool(re.search(r"\s", s)) and len(words) >= 2 and bool(PROSE_WORDS & set(words))


def _basic_credential(text):
    import base64
    import binascii
    for m in BASIC.finditer(text):
        try:
            raw = base64.b64decode(m.group(1) + "=" * (-len(m.group(1)) % 4), validate=True).decode("ascii")
        except (binascii.Error, ValueError, UnicodeDecodeError):
            continue
        if ":" in raw and raw.isprintable():
            return True
    return False


def string_hits(text):
    """Credential kinds found in one string by value pattern (whatever its key)."""
    out = []
    for rx, kind in SECRET_VALUES:
        for m in rx.finditer(text):
            if m.groups() and m.group(1) is not None and kind.startswith(("credential parameter", "presigned")) \
                    and is_placeholder(m.group(1)):
                continue
            out.append(kind)
            break
    if _basic_credential(text):
        out.append("Basic authorization credential")
    return out


def credential_hits(x, path="servers"):
    """[(path, kind)] for credential keys with secret-looking values and credential patterns in string values, in
    a parsed YAML or JSON value or a single string. The one scanner for R5-22, R5-35 and the 5.7 pointer uri; the
    secret itself is never echoed."""
    out = []
    if isinstance(x, dict):
        key_of_value = None
        if isinstance(x.get("property"), str) and "value" in x:  # a customProperty is a key/value pair
            key_of_value = x["property"].split(":")[-1]
        for k, v in x.items():
            p = f"{path}.{k}"
            name = key_of_value if (k == "value" and key_of_value) else k
            if is_secret_key(name) and not isinstance(v, (dict, list, bool)) and v is not None \
                    and not is_placeholder(v):
                out.append((p, f"credential key '{name}'"))
            out += credential_hits(v, p)
    elif isinstance(x, list):
        for i, v in enumerate(x):
            out += credential_hits(v, f"{path}[{i}]")
    elif isinstance(x, str):
        out += [(path, kind) for kind in string_hits(x)]
    return out


def _norm(s):
    return re.sub(r"\s+", " ", str(s)).strip().casefold().rstrip(".;:")


def _alcoa_systems(pkg):
    out = []
    for r, sch in tables.table_resources(pkg):
        amap = (sch or {}).get("lusmid:alcoaMap")
        sid = amap.get("source_system_id") if isinstance(amap, dict) else None
        if isinstance(sid, dict) and isinstance(sid.get("constant"), str) and sid["constant"] not in out:
            out.append(sid["constant"])
    return out


@check("P1-ODCS-02", "odcs.yaml servers name the system of record and hold no credentials; the context block "
                     "carries every 'Not for' item, residency and external_llm_allowed (R5-22, R5-23)", level=2)
def odcs_02(pkg, opts):
    doc, out = read_odcs(pkg)
    if doc is None:
        return out
    servers = doc.get("servers")
    # R5-22: never credentials
    for path, kind in sorted(set(credential_hits(servers))):
        out.append(Finding("E", f"{path}: {kind} found in servers; servers never contain credentials (R5-22)",
                           ODCS_VIEW))
    # R5-22: servers name the system of record
    named = {s.get("server") for s in servers or [] if isinstance(s, dict)}
    systems = _alcoa_systems(pkg) + [s for s in provenance_source_systems(pkg) if s not in _alcoa_systems(pkg)]
    if not isinstance(servers, list) or not servers:
        out.append(Finding("E", "odcs.yaml has no servers; servers name the system of record (R5-22)", ODCS_VIEW))
    elif not systems:
        out.append(Finding("E", "no system of record is declared (provenance.json source_system_id or alcoaMap "
                                "source_system_id), so the servers cannot be checked against it (R5-22)", ODCS_VIEW))
    for s in systems:
        if servers and s not in named:
            out.append(Finding("E", f"servers do not name the system of record {s} (R5-22)", ODCS_VIEW))
    # R5-23, R13-09: the context block
    ctx = doc.get("context")
    if not isinstance(ctx, dict):
        out.append(Finding("E", "odcs.yaml has no context block with constraints (R5-23)", ODCS_VIEW))
        return out
    if not str(ctx.get("instructions") or "").strip():
        out.append(Finding("E", "the context block has no instructions stating the intended use (R5-23)", ODCS_VIEW))
    cons = [c for c in ctx.get("constraints") or [] if isinstance(c, dict)]
    texts = {_not_for_text(c.get("constraint", "")) for c in cons}
    fm, body, secs, err = cards.read(pkg)
    for item in cards.not_for_items(secs.get("uses", "")):
        if _norm(item) not in texts:
            out.append(Finding("E", f"the context block does not carry the card's 'Not for' item: {item} (R5-23: "
                                    f"one constraint per item whose text is the item, optionally after 'Not for:')",
                               ODCS_VIEW))
    lb = pkg.lusmid
    res = lb.get("residency")
    if not isinstance(res, list) or not res:
        out.append(Finding("E", "lusmid.residency is not declared, so the context block cannot carry it "
                                "(R13-08, R5-23)", "datapackage.json lusmid.residency"))
    else:
        ok = False
        for c in cons:
            has, val = _cp_value(c.get("customProperties"), "lusmid:residency")
            text = str(c.get("constraint", ""))
            if has and isinstance(val, list) and sorted(map(str, val)) == sorted(map(str, res)) and all(
                    re.search(rf"\b{re.escape(str(x))}\b", text) for x in res):
                ok = True
        if not ok:
            out.append(Finding("E", f"the context block has no constraint carrying residency {', '.join(map(str, res))} "
                                    "(lusmid:residency custom property and the codes in its text) (R5-23, R13-09)",
                               ODCS_VIEW))
    llm = lb.get("external_llm_allowed")
    if not isinstance(llm, bool):
        out.append(Finding("E", "lusmid.external_llm_allowed is not declared, so the context block cannot carry it "
                                "(R13-08, R5-23)", "datapackage.json lusmid.external_llm_allowed"))
    else:
        out += _llm_rule(doc, cons, llm)
    return out


def _not_for_text(text):
    """A constraint's text as compared with a card 'Not for' item: normalised, a leading 'Not for:' dropped."""
    return re.sub(r"^not for\s*[:\u2013\u2014-]\s*", "", _norm(text))


LLM = r"(llms?|large language models?|language models?|ai services?|ai models?|generative ai|external ai|chatbots?)"
LLM_PROHIBITS = [re.compile(rf"\b(no|never)\b[^.;]*\b{LLM}\b"),
                 re.compile(rf"\b(do|does|must|may|shall|should|can) not\b[^.;]*\b{LLM}\b"),
                 re.compile(rf"\b(don't|mustn't|cannot|can't)\b[^.;]*\b{LLM}\b"),
                 re.compile(rf"\b{LLM}\b[^.;]*\b(not (be )?(allowed|permitted)|prohibited|forbidden|disallowed)\b")]
LLM_PERMITS = [re.compile(r"\bnot (prohibited|forbidden|disallowed|restricted)\b"),
               re.compile(r"\b(is|are) (allowed|permitted)\b"),
               re.compile(r"\bmay be (sent|used|processed|shared)\b")]


def llm_text_prohibits(text) -> bool:
    """True when a constraint's text states that external LLM processing is not allowed (P28 rule, logged): a
    negation tied to an LLM or AI-service term, and no permissive phrase. The generator's own parenthesis
    '(lusmid.external_llm_allowed = ...)' is ignored."""
    t = re.sub(r"\(lusmid\.external_llm_allowed\s*=\s*\w+\)", " ", _norm(text))
    return any(rx.search(t) for rx in LLM_PROHIBITS) and not any(rx.search(t) for rx in LLM_PERMITS)


def _llm_rule(doc, cons, llm):
    """R5-23 for external_llm_allowed (P28). false: a constraint carries lusmid:externalLlmAllowed false and its text
    states the prohibition. true: context.constraints are negative guidance only (ODCS v3.2.0), so no constraint
    may carry lusmid:externalLlmAllowed; the value is recorded in the top-level customProperties instead."""
    carried = [(c, _cp_value(c.get("customProperties"), "lusmid:externalLlmAllowed")) for c in cons]
    carried = [(c, v) for c, (has, v) in carried if has]
    out = []
    if llm is False:
        own = [c for c, v in carried if v is False]
        if not own:
            out.append(Finding("E", "the context block has no constraint carrying external_llm_allowed = false "
                                    "(lusmid:externalLlmAllowed custom property) (R5-23, R13-09)", ODCS_VIEW))
        elif not any(llm_text_prohibits(c.get("constraint", "")) for c in own):
            out.append(Finding("E", "the external_llm_allowed = false constraint does not state that external LLM "
                                    "processing is not allowed (for example 'No external LLM processing') (R5-23)",
                               ODCS_VIEW))
        if any(v is not False for _, v in carried):
            out.append(Finding("E", "a constraint carries lusmid:externalLlmAllowed other than false, but "
                                    "lusmid.external_llm_allowed is false (R5-23)", ODCS_VIEW))
        return out
    if carried:
        out.append(Finding("E", "lusmid.external_llm_allowed is true, but a context constraint carries "
                                "lusmid:externalLlmAllowed; constraints hold negative guidance only (ODCS v3.2.0), so "
                                "the value belongs in the top-level customProperties (R5-23)", ODCS_VIEW))
    if _cp_value(doc.get("customProperties"), "lusmid:externalLlmAllowed") != (True, True):
        out.append(Finding("E", "lusmid.external_llm_allowed is true, but the top-level customProperties do not "
                                "carry lusmid:externalLlmAllowed true (R5-23, R13-09)", ODCS_VIEW))
    return out
