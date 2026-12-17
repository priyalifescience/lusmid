"""Generators for the Level 2 views `dcat.jsonld` (access public; DCAT-AP 3.0.1, spec 5.8.3, R5-26 to R5-28) and
`odcs.yaml` (access internal or restricted; ODCS v3.2.0, spec 5.8.2, R5-21 to R5-25). Owner: P20.

generators(desc, strict) returns {view path: callable(pkg, desc, canonical_hash) -> bytes}, the same contract as
croissant.generators; lusmid.build.build() merges them in. Views are generated only for packages that claim
Level 2 or higher (L2-6). Both views are deterministic (same descriptor and card -> same bytes) and carry the
canonical hash under `lusmid:packageHash` (R5-14; in ODCS inside `customProperties`).

Inputs. Everything comes from datapackage.json, the card (README.md) and the Level 2 evidence files. DCAT-AP
properties that Data Package has no field for (theme, spatial and temporal coverage, publisher type, contact point,
planned availability, licence type) come from an optional top-level descriptor block `lusmid:dcat` (build
decision, build/spec_issues_P20.md):

    "lusmid:dcat": {
      "theme": ["ECON"],                              EU data-theme codes or IRIs (*)
      "spatial": ["<IRI>"],                           dct:Location IRIs, or {"iri", "bbox", "centroid"} (WKT)
      "temporal": {"start": "2026-01-01", "end": "2026-03-31"},
      "publisher_type": "NonProfitOrganisation",      ADMS publisher-type code or IRI (*)
      "publisher_description": "...",                 free text about the publisher, as dct:description
      "contact_point": {"name": "...", "email": "...", "url": "..."},
      "availability": "STABLE",                       EU planned-availability code or IRI (*)
      "licence_types": {"CC-BY-4.0": "Attribution"}   ADMS licence-type code or IRI per licence (*)
    }

(*) also {"code" or "iri", "label"}: DCAT-AP 3.0.1 requires skos:prefLabel on every skos:Concept, and the EU
code lists are not part of the vendored vocabulary imports, so the view states the label itself (the code when
no label is given).

A missing optional input is left out of the view; P1-CAT-01 then reports the DCAT-AP recommended property as a
warning, which tells the person what to add.
"""
import json
import re

from . import cards, tables
from .croissant import LUSMID_TERMS, all_licences, effective_licence
from .package import resource_list

LEVEL2_CLAIMS = ("2", "3", "3+C")
DEFAULT_SPEC = "https://w3id.org/lusmid/spec/0.1"

# ---- DCAT-AP 3.0.1 ------------------------------------------------------------------------------------------

EU = "http://publications.europa.eu/resource/authority/"
ACCESS_RIGHTS = {"public": EU + "access-right/PUBLIC", "restricted": EU + "access-right/RESTRICTED",
                 "internal": EU + "access-right/NON_PUBLIC"}  # R5-26, R13-01
PUBLISHER_TYPE = "http://purl.org/adms/publishertype/"
LICENCE_TYPE = "http://purl.org/adms/licencetype/"
FILE_TYPES = {"csv": "CSV", "parquet": "PARQUET", "json": "JSON"}
IANA = "https://www.iana.org/assignments/media-types/"

DCAT_CONTEXT = {
    "dcat": "http://www.w3.org/ns/dcat#",
    "dct": "http://purl.org/dc/terms/",
    "dcatap": "http://data.europa.eu/r5r/",
    "foaf": "http://xmlns.com/foaf/0.1/",
    "vcard": "http://www.w3.org/2006/vcard/ns#",
    "skos": "http://www.w3.org/2004/02/skos/core#",
    "spdx": "http://spdx.org/rdf/terms#",
    "adms": "http://www.w3.org/ns/adms#",
    "dqv": "http://www.w3.org/ns/dqv#",
    "prov": "http://www.w3.org/ns/prov#",
    "xsd": "http://www.w3.org/2001/XMLSchema#",
    "lusmid": LUSMID_TERMS,
}


def level2_claimed(desc) -> bool:
    lb = desc.get("lusmid") if isinstance(desc.get("lusmid"), dict) else {}
    return str(lb.get("level_claimed")) in LEVEL2_CLAIMS


def _iri(value, base):
    """A code becomes base + code; an IRI is kept."""
    v = str(value)
    return v if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", v) else base + v


def _base(desc):
    home = desc.get("homepage")
    if isinstance(home, str) and re.match(r"^https?://", home):
        return home if home.endswith("/") else home + "/"
    return f"urn:lusmid:package:{desc.get('name') or 'unnamed'}/"


def _typed(iri, rdf_type):
    return {"@id": iri, "@type": rdf_type}


def _concept(value, base):
    """A skos:Concept node. `value` is a code, an IRI, or {"code" or "iri", "label"}. DCAT-AP 3.0.1 requires
    skos:prefLabel on every Concept; without a given label the code (last IRI segment) is the label."""
    if isinstance(value, dict):
        iri = _iri(value.get("iri") or value.get("code") or "", base)
        label = value.get("label")
    else:
        iri, label = _iri(value, base), None
    label = str(label) if label else re.split(r"[/#]", iri.rstrip("/#"))[-1]
    return {"@id": iri, "@type": "skos:Concept", "skos:prefLabel": label}


WKT = "http://www.opengis.net/ont/geosparql#wktLiteral"


def _location(value):
    """A dct:Location node from an IRI or {"iri", "bbox", "centroid"} (WKT literals)."""
    if not isinstance(value, dict):
        return _typed(str(value), "dct:Location")
    node = _typed(str(value.get("iri", "")), "dct:Location")
    for k in ("bbox", "centroid"):
        if value.get(k):
            node[f"dcat:{k}"] = {"@value": str(value[k]), "@type": WKT}
    return node


def _contributor_name(c):
    return c.get("title") or " ".join(x for x in (c.get("givenName"), c.get("familyName")) if x)


def _roles(c):
    r = c.get("roles") or ([c["role"]] if c.get("role") else [])
    return [str(x) for x in r] if isinstance(r, list) else []


def _publisher(desc, extra):
    cs = [c for c in desc.get("contributors") or [] if isinstance(c, dict) and _contributor_name(c)]
    pick = next((c for c in cs if "publisher" in _roles(c)), None) or next(
        (c for c in cs if "creator" in _roles(c)), None) or (cs[0] if cs else None)
    if pick is None:
        return None
    agent = {"@type": "foaf:Agent", "foaf:name": _contributor_name(pick)}
    if extra.get("publisher_type"):
        agent["dct:type"] = _concept(extra["publisher_type"], PUBLISHER_TYPE)
    if extra.get("publisher_description"):  # free text about the publisher (DCAT-AP has no property; open world)
        agent["dct:description"] = str(extra["publisher_description"])
    return agent


def _contact(desc, extra):
    cp = extra.get("contact_point") if isinstance(extra.get("contact_point"), dict) else None
    if cp is None:
        c = next((c for c in desc.get("contributors") or []
                  if isinstance(c, dict) and "contact" in _roles(c) and (c.get("email") or c.get("path"))), None)
        if c is None:
            return None
        cp = {"name": _contributor_name(c), "email": c.get("email"), "url": c.get("path")}
    node = {"@type": "vcard:Kind"}
    if cp.get("name"):
        node["vcard:fn"] = str(cp["name"])
    if cp.get("email"):
        node["vcard:hasEmail"] = {"@id": "mailto:" + str(cp["email"]).removeprefix("mailto:")}
    if cp.get("url"):
        node["vcard:hasURL"] = {"@id": str(cp["url"])}
    return node if len(node) > 1 else None


# XML Schema temporal type by the lexical form of the value (DCAT-AP 3.0.1 DateOrDateTimeDataType_Shape accepts
# xsd:date, xsd:dateTime, xsd:gYear and xsd:gYearMonth); an optional timezone is allowed as in XML Schema.
_TZ = r"(Z|[+-]\d{2}:\d{2})?"
DATE_FORMS = ((re.compile(rf"^-?\d{{4,}}-\d{{2}}-\d{{2}}T\d{{2}}:\d{{2}}:\d{{2}}(\.\d+)?{_TZ}$", re.A), "xsd:dateTime"),
              (re.compile(rf"^-?\d{{4,}}-\d{{2}}-\d{{2}}{_TZ}$", re.A), "xsd:date"),
              (re.compile(rf"^-?\d{{4,}}-\d{{2}}{_TZ}$", re.A), "xsd:gYearMonth"),
              (re.compile(rf"^-?\d{{4,}}{_TZ}$", re.A), "xsd:gYear"))  # re.A: ASCII digits only (P53-A4)


def _date_literal(v):
    """A typed literal for a date given as "2026", "2026-03", "2026-03-31" or an RFC 3339 date-time. A value of no
    such form stays an untyped literal, so P1-CAT-01 reports it (DateOrDateTimeDataType_Shape) instead of the view
    hiding it behind a wrong datatype (P28)."""
    v = str(v)
    for rx, dt in DATE_FORMS:
        if rx.match(v):
            return {"@value": v, "@type": dt}
    return {"@value": v}


# Spec 8.7: "EU licence authority URIs in DCAT". Codes of the EU Licences table for the SPDX IDs below (P28, not
# checked against the table offline: it is not vendored; see build/spec_issues_P28_catalogue.md). Every other SPDX
# ID uses its SPDX licence IRI (no .html page); a LicenseRef uses its terms path.
# CC-30: codes as in the pinned EU Licences table (data/vocab/eu_licence.rdf, version 20260617-0); the earlier
# CC_BY_SA_4_0-style codes for the SA, NC and ND licences are not concepts of that table
EU_LICENCES = {"CC-BY-4.0": "CC_BY_4_0", "CC-BY-SA-4.0": "CC_BYSA_4_0", "CC-BY-NC-4.0": "CC_BYNC_4_0",
               "CC-BY-ND-4.0": "CC_BYND_4_0", "CC-BY-NC-SA-4.0": "CC_BYNCSA_4_0",
               "CC-BY-NC-ND-4.0": "CC_BYNCND_4_0", "CC0-1.0": "CC0"}
SPDX_LICENCE = "http://spdx.org/licenses/"


def dcat_licence_iri(name, lics) -> str:
    """The dct:license IRI of one licence in dcat.jsonld (R5-27; spec 8.7)."""
    name = str(name)
    if name.startswith("LicenseRef-"):
        lic = lics.get(name) if isinstance(lics.get(name), dict) else {}
        return str(lic.get("path") or name)
    if name in EU_LICENCES:
        return EU + "licence/" + EU_LICENCES[name]
    return SPDX_LICENCE + name


def licence_iris(name, lics) -> set:
    """Every IRI that names this licence and is accepted on a Distribution by P1-CAT-01: the one this generator
    writes, the SPDX licence IRI (http or https) and the SPDX page (.html, .json), and the EU authority IRI."""
    name = str(name)
    out = {dcat_licence_iri(name, lics)}
    if not name.startswith("LicenseRef-"):
        for scheme in ("http", "https"):
            out |= {f"{scheme}://spdx.org/licenses/{name}{ext}" for ext in ("", ".html", ".json")}
        if name in EU_LICENCES:
            out |= {EU + "licence/" + EU_LICENCES[name], EU.replace("http:", "https:") + "licence/" + EU_LICENCES[name]}
    return out


def _schema_iri(base, r, index):
    sch = r.get("schema")
    if isinstance(sch, str):
        return sch if re.match(r"^https?://", sch) else base + sch
    return f"{base}datapackage.json#/resources/{index}/schema"


EMA_DQF = LUSMID_TERMS + "ema-dqf/"  # proposed IRIs for the EMA DQF dimensions and sub-dimensions (not registered)


def _number(v):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return {"@value": str(v)}
    return {"@value": json.dumps(v), "@type": "xsd:double"}


def _dqv_dimension(c):
    """DQV for the EMA DQF labels of a claim (R10-04, P28): the sub-dimension is the dqv:Dimension and the DQF
    dimension its dqv:Category; without a sub-dimension the DQF dimension is the dqv:Dimension itself. IRIs are
    LUSMID terms (EMA publishes no IRIs for the DQF dimensions)."""
    dim, sub = str(c.get("dimension") or "").strip(), str(c.get("sub_dimension") or "").strip()
    if not dim:
        return None
    cat = {"@id": EMA_DQF + stable_id(dim), "@type": "dqv:Category", "skos:prefLabel": dim}
    if not sub:
        return {"@id": EMA_DQF + stable_id(dim), "@type": "dqv:Dimension", "skos:prefLabel": dim}
    return {"@id": f"{EMA_DQF}{stable_id(dim)}/{stable_id(sub)}", "@type": "dqv:Dimension", "skos:prefLabel": sub,
            "dqv:inCategory": cat}


def _quality_measurements(pkg, base, dist_ids):
    from . import level2
    q, _ = level2.quality(pkg)
    out = []
    for c in (q or {}).get("claims") or []:
        if not isinstance(c, dict) or c.get("result") is None or not c.get("id"):
            continue
        scope = c.get("scope") if isinstance(c.get("scope"), dict) else {}
        metric = {"@id": f"{base}#metric-{c.get('measure') or c['id']}", "@type": "dqv:Metric"}
        dim = _dqv_dimension(c)
        if dim:
            metric["dqv:inDimension"] = dim  # R10-04: the dimension as a node, not only a literal (P28)
        m = {"@id": f"{base}#quality-{c['id']}", "@type": "dqv:QualityMeasurement",
             "dqv:isMeasurementOf": metric,
             "dqv:value": _number(c.get("result")),
             "lusmid:claimId": str(c["id"]), "lusmid:dimension": str(c.get("dimension", "")),
             "lusmid:target": str(c.get("target", "")), "lusmid:methodRef": str(c.get("method_ref", ""))}
        if scope.get("table") in dist_ids:
            m["dqv:computedOn"] = {"@id": dist_ids[scope["table"]]}
        if scope.get("field"):
            m["lusmid:field"] = str(scope["field"])
        if c.get("checked_at"):
            m["prov:generatedAtTime"] = _date_literal(c["checked_at"])
        # DQV has no terms for these; LUSMID terms carry them (P28)
        if c.get("tolerance") is not None:
            m["lusmid:tolerance"] = _number(c["tolerance"])
        ev = c.get("evidence")
        if ev not in (None, ""):
            m["lusmid:evidence"] = json.dumps(ev, sort_keys=True) if isinstance(ev, (dict, list)) else str(ev)
        if c.get("checked_by_role"):
            m["lusmid:checkedByRole"] = str(c["checked_by_role"])
        out.append(m)
    return out


def dcat_document(pkg, desc, canonical_hash) -> dict:
    lb = desc.get("lusmid") if isinstance(desc.get("lusmid"), dict) else {}
    extra = desc.get("lusmid:dcat") if isinstance(desc.get("lusmid:dcat"), dict) else {}
    base = _base(desc)
    lics = all_licences(desc)
    licence_types = extra.get("licence_types") if isinstance(extra.get("licence_types"), dict) else {}
    ds = {"@context": DCAT_CONTEXT, "@id": base, "@type": "dcat:Dataset",
          "dct:title": str(desc.get("title") or desc.get("name") or ""),
          "dct:description": str(desc.get("description") or ""),
          "dct:identifier": str(desc.get("name") or "")}
    if lb.get("dataset_version"):
        ds["dcat:version"] = str(lb["dataset_version"])
    if lb.get("created_at"):
        ds["dct:issued"] = _date_literal(lb["created_at"])
    ds["dct:conformsTo"] = [_typed(str(lb.get("spec") or DEFAULT_SPEC), "dct:Standard")]  # R5-26
    if lb.get("access") in ACCESS_RIGHTS:
        ds["dct:accessRights"] = _typed(ACCESS_RIGHTS[lb["access"]], "dct:RightsStatement")  # R5-26, R13-01
    if isinstance(desc.get("homepage"), str) and desc["homepage"]:
        ds["dcat:landingPage"] = _typed(desc["homepage"], "foaf:Document")
    kw = [str(k) for k in desc.get("keywords") or [] if str(k).strip()]
    if kw:
        ds["dcat:keyword"] = kw
    pub = _publisher(desc, extra)
    if pub:
        ds["dct:publisher"] = pub
    cp = _contact(desc, extra)
    if cp:
        ds["dcat:contactPoint"] = cp
    themes = [_concept(t, EU + "data-theme/") for t in extra.get("theme") or []]
    if themes:
        ds["dcat:theme"] = themes
    spatial = [_location(s) for s in extra.get("spatial") or []]
    if spatial:
        ds["dct:spatial"] = spatial
    tmp = extra.get("temporal") if isinstance(extra.get("temporal"), dict) else {}
    if tmp.get("start") or tmp.get("end"):
        period = {"@type": "dct:PeriodOfTime"}
        if tmp.get("start"):
            period["dcat:startDate"] = _date_literal(tmp["start"])
        if tmp.get("end"):
            period["dcat:endDate"] = _date_literal(tmp["end"])
        ds["dct:temporal"] = period
    anchor = lb.get("external_anchor") if isinstance(lb.get("external_anchor"), dict) else {}
    if anchor.get("doi"):
        ds["adms:identifier"] = {"@type": "adms:Identifier", "skos:notation": str(anchor["doi"])}
    dists, dist_ids = [], {}
    for i, r in enumerate(resource_list(desc)):
        if not tables.is_table(r):
            continue
        name = str(r.get("name") or i)
        did = f"{base}#distribution-{name}"
        dist_ids[name] = did
        d = {"@id": did, "@type": "dcat:Distribution", "dct:title": name,
             "dcat:accessURL": {"@id": base}, "lusmid:path": str(r.get("path", ""))}
        if r.get("description"):
            d["dct:description"] = str(r["description"])
        lic = effective_licence(r, desc)  # R5-27: the licence sits on the Distribution
        if lic:
            ld = _typed(dcat_licence_iri(lic, lics), "dct:LicenseDocument")
            if not str(lic).startswith("LicenseRef-"):
                ld["dct:identifier"] = str(lic)  # the SPDX ID, whichever IRI the node has
            if licence_types.get(lic):
                ld["dct:type"] = _concept(licence_types[lic], LICENCE_TYPE)
            d["dct:license"] = ld
        d["dct:conformsTo"] = [_typed(_schema_iri(base, r, i), "dct:Standard")]  # R5-27: its Table Schema
        if isinstance(r.get("bytes"), int):
            d["dcat:byteSize"] = {"@value": str(r["bytes"]), "@type": "xsd:nonNegativeInteger"}
        h = str(r.get("hash", ""))
        if h.startswith("sha256:"):
            d["spdx:checksum"] = {"@type": "spdx:Checksum", "spdx:algorithm": {"@id": "spdx:checksumAlgorithm_sha256"},
                                  "spdx:checksumValue": {"@value": h[7:], "@type": "xsd:hexBinary"}}
        mt = str(r.get("mediatype") or "")
        if re.match(r"^[a-z]+/[a-zA-Z0-9.+-]+$", mt):
            d["dcat:mediaType"] = _typed(IANA + mt, "dct:MediaType")
        ft = FILE_TYPES.get(str(r.get("format") or str(r.get("path", "")).rsplit(".", 1)[-1]).lower())
        if ft:
            d["dct:format"] = _typed(EU + "file-type/" + ft, "dct:MediaTypeOrExtent")
        if extra.get("availability"):
            d["dcatap:availability"] = _concept(extra["availability"], EU + "planned-availability/")
        dists.append(d)
    if dists:
        ds["dcat:distribution"] = dists
    qm = _quality_measurements(pkg, base, dist_ids)  # R5-28, R10-04
    if qm:
        ds["dqv:hasQualityMeasurement"] = qm
    ds["lusmid:packageHash"] = canonical_hash  # R5-14
    return ds


def generate_dcat(pkg, desc, canonical_hash) -> bytes:
    return (json.dumps(dcat_document(pkg, desc, canonical_hash), indent=2, ensure_ascii=False) + "\n").encode("utf-8")


# ---- ODCS v3.2.0 --------------------------------------------------------------------------------------------

ODCS_API_VERSION = "v3.2.0"
LOGICAL_TYPES = {"string": "string", "integer": "integer", "number": "number", "boolean": "boolean",
                 "date": "date", "datetime": "timestamp", "time": "time", "year": "integer", "object": "object",
                 "array": "array", "list": "array"}
# 10.5 proposed mapping EMA DQF -> ODCS quality dimension (sub-dimension first, then dimension)
SUB_TO_ODCS = {"completeness": "completeness", "coverage": "coverage", "uniqueness": "uniqueness",
               "conformance": "conformity", "accuracy": "accuracy", "precision": "accuracy",
               "plausibility": "consistency", "currency": "timeliness"}
DIM_TO_ODCS = {"reliability": "accuracy", "extensiveness": "completeness", "coherence": "consistency",
               "timeliness": "timeliness"}
STABLE_ID_BAD = re.compile(r"[\s.#/\\@!%&^]+")


def stable_id(text) -> str:
    """ODCS StableId: no whitespace and none of . # / \\ @ ! % & ^ (RFC-0026a)."""
    return STABLE_ID_BAD.sub("-", str(text)).strip("-") or "x"


def cp(prop, value, description=None):
    """A LUSMID custom property (R5-24: vendor lusmid)."""
    d = {"property": prop, "value": value, "vendor": "lusmid"}
    if description:
        d["description"] = description
    return d


def _card_texts(pkg):
    fm, body, secs, err = cards.read(pkg)
    uses = secs.get("uses", "")
    not_for = cards.not_for_items(uses)
    uses_clean = re.sub(r"^###[ \t]+known biases.*?(?=^#{2,3}[ \t]|\Z)", "", cards.uses_without_not_for(uses),
                        flags=re.I | re.M | re.S)
    return {"not_for": not_for, "uses": cards.plain(uses_clean), "motivation": cards.plain(secs.get("motivation", ""))}


def _source_systems(pkg, desc):
    """{source_system_id: {"tables": [...], "refs": [...]}} in first-seen order: alcoaMap source_system_id
    constants per table, then provenance source entities (R5-22: servers name the system of record)."""
    out = {}
    for r in resource_list(desc):
        if not tables.is_table(r):
            continue
        sch = tables.table_schema(pkg, r) or {}
        amap = sch.get("lusmid:alcoaMap") if isinstance(sch.get("lusmid:alcoaMap"), dict) else {}
        sid = amap.get("source_system_id")
        if isinstance(sid, dict) and isinstance(sid.get("constant"), str):
            e = out.setdefault(sid["constant"], {"tables": [], "refs": []})
            e["tables"].append(str(r.get("name")))
            sor = sch.get("lusmid:systemOfRecord")
            if isinstance(sor, dict) and sor.get("ref_id") and sor["ref_id"] not in e["refs"]:
                e["refs"].append(str(sor["ref_id"]))
    for sid in provenance_source_systems(pkg):
        out.setdefault(sid, {"tables": [], "refs": []})
    return out


def provenance_source_systems(pkg):
    from . import level2
    prov, _ = level2.provenance(pkg)
    seen = []
    for a in (prov or {}).get("activities") or []:
        for u in (a.get("used") or []) if isinstance(a, dict) else []:
            if isinstance(u, dict) and isinstance(u.get("source_system_id"), str) and u["source_system_id"] not in seen:
                seen.append(u["source_system_id"])
    return seen


def _servers(pkg, desc):
    out = []
    for sid, info in _source_systems(pkg, desc).items():
        s = {"id": stable_id(sid), "server": sid, "type": "custom",
             "description": "System of record (LUSMID R5-22); no connection details are given"}
        props = [cp("lusmid:systemOfRecord", sid)]
        if info["tables"]:
            props.append(cp("lusmid:tables", info["tables"]))
        if info["refs"]:
            props.append(cp("lusmid:systemOfRecordRefs", info["refs"]))
        s["customProperties"] = props
        out.append(s)
    return out


FIELD_KEYS = ("lusmid:unit", "lusmid:currency", "lusmid:vocabulary", "lusmid:origin", "lusmid:derivedBy",
              "lusmid:alcoa", "lusmid:subgroup", "lusmid:criticality", "lusmid:personal", "lusmid:entity",
              "lusmid:timezoneAssumed", "lusmid:attribution", "x_unit", "x_currency", "x_vocabulary", "x_entity")
TABLE_KEYS = ("lusmid:recordStatus", "lusmid:systemOfRecord", "lusmid:originalMedium", "lusmid:alcoaMap",
              "lusmid:reviewState", "lusmid:retrievalMode", "lusmid:profileTable", "lusmid:profileMap",
              "lusmid:timeSeries", "lusmid:sequenceFields", "lusmid:manualEntry")
ALIASES = {"x_unit": "lusmid:unit", "x_currency": "lusmid:currency", "x_vocabulary": "lusmid:vocabulary",
           "x_entity": "lusmid:entity"}


def _property(f, pk):
    p = {"name": str(f.get("name"))}
    lt = LOGICAL_TYPES.get(f.get("type"))
    if lt:
        p["logicalType"] = lt
    p["physicalType"] = str(f.get("type", "any"))
    if f.get("description"):
        p["description"] = str(f["description"])
    if f.get("title"):
        p["businessName"] = str(f["title"])
    cons = f.get("constraints") if isinstance(f.get("constraints"), dict) else {}
    if cons.get("required") is True:
        p["required"] = True
    if cons.get("unique") is True:
        p["unique"] = True
    if f.get("name") in pk:
        p["primaryKey"] = True
        p["primaryKeyPosition"] = pk.index(f.get("name")) + 1
    if f.get("lusmid:criticality") == "critical":
        p["criticalDataElement"] = True
    props = []
    for k in FIELD_KEYS:
        if k in f:
            props.append(cp(ALIASES.get(k, k), f[k]))
    for k in ("constraints", "categories", "format", "missingValues"):
        if f.get(k) not in (None, "", [], {}):
            props.append(cp(f"lusmid:{k}", f[k]))
    if props:
        p["customProperties"] = props
    return p


def _quality_rule(c):
    sub, dim = c.get("sub_dimension"), c.get("dimension")
    rule = {"id": stable_id(c.get("id")), "type": "text",
            "name": str(c.get("measure") or c.get("id")),
            "description": f"{c.get('measure', '')}: target {c.get('target', '')}, declared result "
                           f"{c.get('result', '')} (quality.json claim {c.get('id')}, {c.get('method_ref', '')})"}
    od = SUB_TO_ODCS.get(sub) or DIM_TO_ODCS.get(dim)
    if od:
        rule["dimension"] = od
    scope = c.get("scope") if isinstance(c.get("scope"), dict) else {}
    props = [cp("lusmid:claimId", str(c.get("id"))), cp("lusmid:emaDqfDimension", str(dim or ""))]
    if sub:
        props.append(cp("lusmid:emaDqfSubDimension", str(sub)))
    for k in ("method_ref", "target", "result", "tolerance", "checked_at", "checked_by_role", "evidence"):
        if c.get(k) is not None:
            props.append(cp("lusmid:" + re.sub(r"_(\w)", lambda m: m.group(1).upper(), k), c[k]))
    if scope:
        props.append(cp("lusmid:scope", scope))
    rule["customProperties"] = props
    return rule


# P28: claims of these measures become ODCS v3.2.0 `library` metrics on the field (other claims stay `text`):
# completeness -> missingValues (LUSMID counts the Table Schema missingValues, so the ODCS metric that takes that
# list is used rather than nullValues), uniqueness -> duplicateValues, code_validity -> invalidValues (validValues
# from the code list). Threshold: the share of offending values in percent must be <= (1 - target) * 100.
LIBRARY_METRICS = {"completeness": "missingValues", "uniqueness": "duplicateValues", "code_validity": "invalidValues"}


def _claim_measure(c):
    mr = str(c.get("method_ref") or "")
    return mr.split(":", 1)[1] if mr.startswith("lusmid-validate:") else str(c.get("measure") or "")


def _valid_codes(pkg, sch, f):
    """The allowed codes of a field: Table Schema enum, categories, or the `code` column of its lusmid:vocabulary
    (or x_vocabulary) file; None when there is no list."""
    from . import level2
    cons = f.get("constraints") if isinstance(f.get("constraints"), dict) else {}
    if isinstance(cons.get("enum"), list):
        return [str(x) for x in cons["enum"]]
    if isinstance(f.get("categories"), list):
        return [str(x.get("value")) if isinstance(x, dict) else str(x) for x in f["categories"]]
    voc = f.get("lusmid:vocabulary") or f.get("x_vocabulary")
    if isinstance(voc, str) and voc:
        rows, header, _ = level2.read_csv(pkg, voc)
        if rows and "code" in header:
            return [str(x.get("code", "")) for x in rows if str(x.get("code", "")).strip()]
    return None


def _library_rule(pkg, sch, c):
    """An ODCS library metric for a field-scoped completeness, uniqueness or code-validity claim, or None."""
    from .checks.p1_tables import mv_strings
    metric = LIBRARY_METRICS.get(_claim_measure(c))
    scope = c.get("scope") if isinstance(c.get("scope"), dict) else {}
    t = c.get("target")
    if metric is None or not scope.get("field") or isinstance(t, bool) or not isinstance(t, (int, float)) \
            or not 0 <= t <= 1:
        return None
    f = next((x for x in sch.get("fields") or [] if isinstance(x, dict) and x.get("name") == scope["field"]), None)
    if f is None:
        return None
    rule = _quality_rule(c)
    rule["type"] = "library"
    rule["metric"] = metric
    if metric == "missingValues":
        mv = f.get("missingValues", sch.get("missingValues", [""]))
        rule["arguments"] = {"missingValues": mv_strings(mv)}
    elif metric == "invalidValues":
        codes = _valid_codes(pkg, sch, f)
        if codes is None:
            return None
        rule["arguments"] = {"validValues": codes}
    rule["unit"] = "percent"
    rule["mustBeLessOrEqualTo"] = round((1 - t) * 100, 6)
    return rule


def _schema_section(pkg, desc):
    from . import level2
    q, _ = level2.quality(pkg)
    claims = [c for c in (q or {}).get("claims") or [] if isinstance(c, dict) and c.get("id")]
    out, placed = [], set()
    for r in resource_list(desc):
        if not tables.is_table(r):
            continue
        sch = tables.table_schema(pkg, r) or {}
        pk = sch.get("primaryKey")
        pk = [pk] if isinstance(pk, str) else [str(x) for x in pk or []]
        obj = {"name": str(r.get("name")), "physicalName": str(r.get("path", "")), "physicalType": "file",
               "logicalType": "object"}
        if r.get("description"):
            obj["description"] = str(r["description"])
        obj["properties"] = [_property(f, pk) for f in sch.get("fields") or [] if isinstance(f, dict)]
        rules = []
        by_field = {p["name"]: p for p in obj["properties"]}
        for c in claims:
            sc = c.get("scope") if isinstance(c.get("scope"), dict) else {}
            if sc.get("table") == r.get("name"):
                placed.add(c["id"])
                lib = _library_rule(pkg, sch, c)
                if lib is not None and str(sc.get("field")) in by_field:  # a field-level ODCS library metric
                    by_field[str(sc["field"])].setdefault("quality", []).append(lib)
                else:
                    rules.append(_quality_rule(c))
        if rules:
            obj["quality"] = rules
        props = [cp("lusmid:role", r.get("lusmid:role"))]
        for k in TABLE_KEYS:
            if k in sch:
                props.append(cp(k, sch[k]))
        if "foreignKeys" in sch:
            props.append(cp("lusmid:foreignKeys", sch["foreignKeys"]))
        obj["customProperties"] = props
        out.append(obj)
    unplaced = [c for c in claims if c["id"] not in placed]
    return out, unplaced


def _team(desc):
    lb = desc.get("lusmid") if isinstance(desc.get("lusmid"), dict) else {}
    gov = lb.get("governance") if isinstance(lb.get("governance"), dict) else {}
    members, roles = [], []
    for key in sorted(gov):
        v = gov[key]
        if isinstance(v, dict) and isinstance(v.get("id"), str) and isinstance(v.get("role"), str):
            members.append({"username": v["id"], "role": v["role"], "description": f"lusmid governance.{key}"})
            if v["role"] not in [x["role"] for x in roles]:
                roles.append({"role": v["role"], "description": f"LUSMID governance role ({key}); access is "
                                                                 "granted in the site's own systems"})
    return members, roles


def _context(pkg, desc, texts):
    lb = desc.get("lusmid") if isinstance(desc.get("lusmid"), dict) else {}
    instr = texts["uses"] or "See the dataset card (README.md), section Uses."
    gov = lb.get("governance") if isinstance(lb.get("governance"), dict) else {}
    crit = gov.get("data_criticality") if isinstance(gov.get("data_criticality"), dict) else {}
    if crit.get("class"):
        instr += f" Data criticality: {crit['class']} (lusmid.governance.data_criticality)."
    cons = []
    for i, item in enumerate(texts["not_for"], start=1):
        cons.append({"id": f"lusmid-not-for-{i}", "constraint": f"Not for: {item}",
                     "customProperties": [cp("lusmid:source", "README.md, Uses, Not for")]})
    res = lb.get("residency")
    if isinstance(res, list) and res:
        cons.append({"id": "lusmid-residency",
                     "constraint": "Process and store only in: " + ", ".join(str(x) for x in res)
                                   + " (lusmid.residency)",
                     "customProperties": [cp("lusmid:residency", [str(x) for x in res])]})
    # R5-23: constraints are negative guidance (ODCS v3.2.0), so only `false` becomes a constraint; `true` is
    # recorded only in the top-level customProperties (lusmid:externalLlmAllowed), never as permissive text (P28)
    if lb.get("external_llm_allowed") is False:
        cons.append({"id": "lusmid-external-llm",
                     "constraint": "No external LLM processing: do not send these data to an AI service outside the "
                                   "company's control (lusmid.external_llm_allowed = false)",
                     "customProperties": [cp("lusmid:externalLlmAllowed", False)]})
    ctx = {"instructions": instr}
    if cons:
        ctx["constraints"] = cons
    return ctx


def odcs_document(pkg, desc, canonical_hash) -> dict:
    lb = desc.get("lusmid") if isinstance(desc.get("lusmid"), dict) else {}
    spec = str(lb.get("spec") or DEFAULT_SPEC)
    texts = _card_texts(pkg)
    doc = {"apiVersion": ODCS_API_VERSION, "kind": "DataContract",  # R5-21
           "id": str(desc.get("name") or ""), "name": str(desc.get("title") or desc.get("name") or ""),
           "version": str(lb.get("dataset_version") or "")}
    d = {}
    if texts["motivation"]:
        d["purpose"] = texts["motivation"]
    if texts["uses"]:
        d["usage"] = texts["uses"]
    if texts["not_for"]:
        d["limitations"] = "Not for: " + "; ".join(texts["not_for"])
    if desc.get("description"):
        d["customProperties"] = [cp("lusmid:description", str(desc["description"]))]
    if d:
        doc["description"] = d
    kw = [str(k) for k in desc.get("keywords") or [] if str(k).strip()]
    if kw:
        doc["tags"] = kw
    servers = _servers(pkg, desc)
    if servers:
        doc["servers"] = servers
    doc["context"] = _context(pkg, desc, texts)  # R5-23
    schema, unplaced = _schema_section(pkg, desc)
    doc["schema"] = schema
    members, roles = _team(desc)
    if members:
        doc["team"] = {"name": f"{desc.get('name') or 'package'} governance roles", "members": members}
    if roles:
        doc["roles"] = roles
    doc["authoritativeDefinitions"] = [  # R5-25
        {"url": spec, "type": "specification", "description": "LUSMID specification; odcs.yaml follows clause 5.8.2"}]
    props = [cp("lusmid:packageHash", canonical_hash, "canonical hash of datapackage.json (R5-08, R5-14)"),
             cp("lusmid:spec", spec)]
    for key, name in (("level_claimed", "lusmid:levelClaimed"), ("profiles", "lusmid:profiles"),
                      ("record_class", "lusmid:recordClass"), ("access", "lusmid:access"),
                      ("personal_data", "lusmid:personalData"), ("dataset_version", "lusmid:datasetVersion"),
                      ("frozen", "lusmid:frozen"), ("created_at", "lusmid:createdAt"),
                      ("regulatory_baseline", "lusmid:regulatoryBaseline"), ("licences", "lusmid:licences"),
                      ("residency", "lusmid:residency"), ("external_llm_allowed", "lusmid:externalLlmAllowed")):
        if key in lb:
            props.append(cp(name, lb[key]))
    gov = lb.get("governance") if isinstance(lb.get("governance"), dict) else {}
    sd = gov.get("gmp_scope_decision") if isinstance(gov.get("gmp_scope_decision"), dict) else {}
    if sd.get("decision"):
        props.append(cp("lusmid:gmpScopeDecision", sd["decision"]))
    if unplaced:
        props.append(cp("lusmid:unscopedQualityClaims", [_quality_rule(c)["customProperties"] for c in unplaced]))
    doc["customProperties"] = props
    return doc


def generate_odcs(pkg, desc, canonical_hash) -> bytes:
    import yaml
    text = yaml.safe_dump(odcs_document(pkg, desc, canonical_hash), sort_keys=False, allow_unicode=True,
                          default_flow_style=False, width=100000)
    return text.encode("utf-8")


# ---- registration with lusmid build -------------------------------------------------------------------------

def view_for(desc):
    """'dcat.jsonld', 'odcs.yaml' or None (L2-6: by access, from Level 2)."""
    if not level2_claimed(desc):
        return None
    access = (desc.get("lusmid") or {}).get("access") if isinstance(desc.get("lusmid"), dict) else None
    if access == "public":
        return "dcat.jsonld"
    if access in ("internal", "restricted"):
        return "odcs.yaml"
    return None


def generators(desc, strict=True):
    v = view_for(desc)
    if v == "dcat.jsonld":
        return {v: generate_dcat}
    if v == "odcs.yaml":
        return {v: generate_odcs}
    return {}
