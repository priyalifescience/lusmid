"""Generating croissant.json (Croissant 1.1 + RAI 1.0) from the package (spec 5.8.1, R5-15 to R5-19).

The file is a view: it is generated, carries the canonical hash (R5-14) and is never edited by hand.
RAI and provenance texts come from the human-written card (spec issue 23):
  rai:dataUseCases      Uses section, without the "Not for" list
  rai:dataLimitations   the "Not for" list
  rai:dataBiases        a "### Known biases" (or "### Known biases and gaps") sub-heading under Uses or Composition
  rai:dataSocialImpact  Motivation section
  rai:personalSensitiveInformation  lusmid.personal_data plus the card's Composition text on personal data
  prov:wasDerivedFrom   Collection section
  prov:wasGeneratedBy   Preprocessing/cleaning/labelling section
"""
import json
import re

from . import cards, tables
from .package import resource_list

CROISSANT_11 = "http://mlcommons.org/croissant/1.1"
RAI_10 = "http://mlcommons.org/croissant/RAI/1.0"
LUSMID_TERMS = "https://w3id.org/lusmid/terms/0.1/"  # proposed, not registered

CONTEXT = {
    "@language": "en",
    "@vocab": "https://schema.org/",
    "sc": "https://schema.org/",
    "cr": "http://mlcommons.org/croissant/",
    "rai": "http://mlcommons.org/croissant/RAI/",
    "dct": "http://purl.org/dc/terms/",
    "prov": "http://www.w3.org/ns/prov#",
    "lusmid": LUSMID_TERMS,
    "citeAs": "cr:citeAs",
    "column": "cr:column",
    "conformsTo": "dct:conformsTo",
    "data": {"@id": "cr:data", "@type": "@json"},
    "dataType": {"@id": "cr:dataType", "@type": "@vocab"},
    "equivalentProperty": "cr:equivalentProperty",
    "examples": {"@id": "cr:examples", "@type": "@json"},
    "extract": "cr:extract",
    "field": "cr:field",
    "fileObject": "cr:fileObject",
    "fileProperty": "cr:fileProperty",
    "fileSet": "cr:fileSet",
    "format": "cr:format",
    "includes": "cr:includes",
    "isLiveDataset": "cr:isLiveDataset",
    "jsonPath": "cr:jsonPath",
    "key": "cr:key",
    "md5": "cr:md5",
    "parentField": "cr:parentField",
    "path": "cr:path",
    "recordSet": "cr:recordSet",
    "references": "cr:references",
    "regex": "cr:regex",
    "repeated": "cr:repeated",
    "replace": "cr:replace",
    "samplingRate": "cr:samplingRate",
    "separator": "cr:separator",
    "source": "cr:source",
    "subField": "cr:subField",
    "transform": "cr:transform",
}

DATA_TYPES = {"string": "sc:Text", "integer": "sc:Integer", "number": "sc:Float", "boolean": "sc:Boolean",
              "date": "sc:Date", "datetime": "sc:DateTime", "time": "sc:Time", "year": "sc:Integer"}

ENCODING = {"text/csv": "text/csv", "application/vnd.apache.parquet": "application/x-parquet",
            "application/json": "application/json", "application/jsonl": "application/jsonlines",
            "application/x-ndjson": "application/jsonlines"}

# R5-20c (CODE01-B CC-19, owner decision U1): the view declares the splits of evidence/splits.csv at Level 3
SPLITS_PATH = "evidence/splits.csv"
SPLIT_RS, ASSIGN_RS = "splits", "split_assignment"
SPLIT_URLS = (("train", "cr:TrainingSplit"), ("tune", "cr:ValidationSplit"), ("test", "cr:TestSplit"))

RAI_KEYS = ["rai:dataLimitations", "rai:dataBiases", "rai:personalSensitiveInformation", "rai:dataUseCases",
            "rai:dataSocialImpact", "rai:hasSyntheticData", "prov:wasDerivedFrom", "prov:wasGeneratedBy"]
SYNTHETIC_STATUS = ("none", "train_tune_only", "includes_test")


class BuildError(ValueError):
    """What a person must add before croissant.json can be generated."""


def licence_slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(name).lower()).strip("-")


def licence_url(lic: dict) -> str:
    name = str(lic.get("name", ""))
    if name.startswith("LicenseRef-"):
        return str(lic.get("path") or name)
    return f"https://spdx.org/licenses/{name}.html"


def resource_licence(r: dict):
    ls = r.get("licenses")
    if isinstance(ls, list) and ls and isinstance(ls[0], dict):
        return ls[0].get("name")
    return None


def _lusmid(desc):
    """The descriptor's lusmid block, or {} when it is not an object (P1-DP-01 reports that; P50)."""
    lb = desc.get("lusmid") if isinstance(desc, dict) else None
    return lb if isinstance(lb, dict) else {}


def _items(v):
    """A JSON array value, or [] for any other type (the schema check reports the wrong type; P50)."""
    return v if isinstance(v, list) else []


def all_licences(desc: dict) -> dict:
    """{licence name: licence object} from lusmid.licences and every resource's own `licenses` (R5-18)."""
    out = {}
    for x in _items(_lusmid(desc).get("licences")):
        if isinstance(x, dict) and x.get("name"):
            out.setdefault(x["name"], x)
    for r in resource_list(desc):
        if isinstance(r, dict) and r.get("lusmid:role") not in ("view", "card"):
            for x in _items(r.get("licenses")):
                if isinstance(x, dict) and x.get("name"):
                    out.setdefault(x["name"], x)
    return out


def effective_licence(r: dict, desc: dict):
    """A table's own licence wins; otherwise the package licence when there is exactly one."""
    own = resource_licence(r)
    if own:
        return own
    pk = [x.get("name") for x in _items(_lusmid(desc).get("licences")) if isinstance(x, dict)]
    return pk[0] if len(pk) == 1 else None


def croissant_files(desc: dict) -> dict:
    """{view path: licence name or None}: croissant.json for one licence, croissant.<slug>.json per licence (R5-18).
    Resource-level licences count, so a table under its own licence never ends up in the package licence's file."""
    lics = list(all_licences(desc))
    if len(lics) <= 1:
        return {"croissant.json": lics[0] if lics else None}
    return {f"croissant.{licence_slug(x)}.json": x for x in lics}


def _biases(secs):
    for key in ("uses", "composition"):
        text = secs.get(key, "")
        m = re.search(r"^###[ \t]+known biases[^\n]*\n(.*?)(?=^#{2,3}[ \t]|\Z)", text, re.I | re.M | re.S)
        if m and m.group(1).strip():
            return cards.plain(m.group(1))
    return ""


def rai_fields(pkg, desc):
    lb = _lusmid(desc)
    fm, body, secs, err = cards.read(pkg)
    uses = secs.get("uses", "")
    biases = _biases(secs)
    uses_clean = re.sub(r"^###[ \t]+known biases.*?(?=^#{2,3}[ \t]|\Z)", "", cards.uses_without_not_for(uses),
                        flags=re.I | re.M | re.S)
    status = lb.get("synthetic_data_status")
    if status not in SYNTHETIC_STATUS:
        status = "includes_test" if lb.get("synthetic_example") else "none"
    personal = f"lusmid personal_data = {lb.get('personal_data', 'not declared')}."
    comp = cards.plain(secs.get("composition", ""))
    hit = [s for s in re.split(r"(?<=[.!?])\s+", comp) if re.search(r"personal", s, re.I)]
    if hit:
        personal += " " + " ".join(hit)
    return {
        "rai:dataLimitations": "; ".join(cards.not_for_items(uses)),
        "rai:dataBiases": biases,
        "rai:personalSensitiveInformation": personal,
        "rai:dataUseCases": cards.plain(uses_clean),
        "rai:dataSocialImpact": cards.plain(secs.get("motivation", "")),
        "rai:hasSyntheticData": status != "none",
        "prov:wasDerivedFrom": cards.plain(secs.get("collection", "")),
        "prov:wasGeneratedBy": cards.plain(secs.get("preprocessing/cleaning/labelling", "")),
        "lusmid:syntheticDataStatus": status,
    }


def _creators(desc):
    out = []
    for c in _items(desc.get("contributors")):
        if not isinstance(c, dict):
            continue
        roles = c.get("roles") or ([c["role"]] if c.get("role") else [])
        if any(r in ("creator", "author", "publisher") for r in roles) or not roles:
            kind = "sc:Person" if c.get("givenName") or c.get("familyName") else "sc:Organization"
            item = {"@type": kind, "name": c.get("title") or " ".join(
                x for x in (c.get("givenName"), c.get("familyName")) if x)}
            if c.get("path"):
                item["url"] = c["path"]
            out.append(item)
    return out


def generate(pkg, desc, canonical_hash, view_path="croissant.json", strict=True) -> bytes:
    """croissant.json bytes. strict=True raises BuildError listing every missing input."""
    lb = _lusmid(desc)
    files = croissant_files(desc)
    licence = files.get(view_path)
    lics = all_licences(desc)
    many = len(files) > 1
    missing = []
    name = desc.get("title") or desc.get("name")
    description = desc.get("description")
    url = desc.get("homepage")
    creators = _creators(desc)
    if not name:
        missing.append("datapackage.json `title` (Croissant name)")
    if not description:
        missing.append("datapackage.json `description`")
    if not url:
        missing.append("datapackage.json `homepage` (Croissant url; an internal address is allowed, R5-20)")
    if not creators:
        missing.append("datapackage.json `contributors` with role creator (Croissant creator)")
    if not lb.get("created_at"):
        missing.append("datapackage.json `lusmid.created_at` (Croissant datePublished)")
    card_err = cards.read(pkg)[3]
    if card_err:
        missing.append(f"README.md: {card_err}")
    rai = rai_fields(pkg, desc)
    for k in RAI_KEYS:
        if rai[k] in ("", None):
            hint = {"rai:dataBiases": "a '### Known biases' sub-heading under Uses",
                    "rai:dataLimitations": "the 'Not for' list under Uses",
                    "rai:dataUseCases": "the Uses section",
                    "rai:dataSocialImpact": "the Motivation section",
                    "prov:wasDerivedFrom": "the Collection section",
                    "prov:wasGeneratedBy": "the Preprocessing/cleaning/labelling section"}.get(
                k, "the card section it comes from")
            missing.append(f"{k}: fill {hint} in README.md")
    if strict and missing:
        raise BuildError("croissant.json cannot be generated; fill in:\n  - " + "\n  - ".join(missing))

    distribution, record_sets = [], []
    filesets = {}
    for r in resource_list(desc):
        if not isinstance(r, dict) or r.get("lusmid:role") in ("view", "card"):
            continue
        if many and effective_licence(r, desc) != licence:
            continue
        path = str(r.get("path", ""))
        h = str(r.get("hash", ""))
        if not tables.is_table(r):
            continue
        fo_id = f"file-{r.get('name')}"
        distribution.append({
            "@type": "cr:FileObject", "@id": fo_id, "name": path,
            "contentUrl": path,
            "encodingFormat": ENCODING.get(str(r.get("mediatype", "")), str(r.get("mediatype", ""))),
            "sha256": h[7:] if h.startswith("sha256:") else h})
        schema = r.get("schema") if isinstance(r.get("schema"), dict) else _schema_file(pkg, r)
        fields = []
        for f in (schema or {}).get("fields") or []:
            if not isinstance(f, dict):
                continue
            fid = f"{r.get('name')}/{f.get('name')}"
            cf = {"@type": "cr:Field", "@id": fid, "name": f.get("name"),
                  "description": f.get("description", ""),
                  "dataType": DATA_TYPES.get(f.get("type"), "sc:Text"),
                  "source": {"fileObject": {"@id": fo_id}, "extract": {"column": f.get("name")}}}
            if f.get("type") == "yearmonth":  # Croissant has no year-month type (P13 finding)
                cf["dataType"] = "sc:Date"
                cf["source"]["format"] = "%Y-%m"
            for k in ("lusmid:unit", "lusmid:currency", "lusmid:vocabulary", "lusmid:timezoneAssumed"):
                if k in f:
                    cf[k] = f[k]
            fields.append(cf)
        rs = {"@type": "cr:RecordSet", "@id": str(r.get("name")), "name": str(r.get("name")),
              "description": r.get("description") or f"Records of {path}", "field": fields}
        pk = (schema or {}).get("primaryKey")
        pk = [pk] if isinstance(pk, str) else pk
        if pk:
            keys = [{"@id": f"{r.get('name')}/{k}"} for k in pk]
            rs["key"] = keys[0] if len(keys) == 1 else keys
        record_sets.append(rs)
        if r.get("lusmid:role") == "fileset-index":
            filesets[str(r.get("name"))] = r
    _split_sets(pkg, desc, licence, many, distribution, record_sets)
    for idx_name, r in filesets.items():  # R5-19: FileSet next to the RecordSet over its index
        folders = sorted({p.split("/", 1)[0] for p in _index_paths(pkg, r)})
        for folder in folders:
            distribution.append({"@type": "cr:FileSet", "@id": f"fileset-{folder}", "name": folder,
                                 "includes": f"{folder}/*", "encodingFormat": "application/octet-stream",
                                 "lusmid:indexRecordSet": idx_name})

    doc = {
        "@context": CONTEXT,
        "@type": "sc:Dataset",
        "conformsTo": [CROISSANT_11, RAI_10, lb.get("spec", "https://w3id.org/lusmid/spec/0.1")],
        "name": name or "",
        "description": description or "",
        "url": url or "",
        "creator": creators[0] if len(creators) == 1 else creators,
        "datePublished": str(lb.get("created_at", "")),
        "version": str(lb.get("dataset_version", "")),
        "license": licence_url(lics.get(licence, {"name": licence or ""})),
        "isLiveDataset": not bool(lb.get("frozen")),
        "citeAs": desc.get("lusmid:citeAs") or f"{name}, version {lb.get('dataset_version', '')}",
        "lusmid:packageHash": canonical_hash,
        **rai,
        "distribution": distribution,
        "recordSet": record_sets,
    }
    if lb.get("synthetic_example"):
        doc["lusmid:syntheticExample"] = True
    return (json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def splits_resource(desc):
    """The listed evidence/splits.csv resource, or None."""
    for r in resource_list(desc):
        if isinstance(r, dict) and r.get("path") == SPLITS_PATH:
            return r
    return None


def _splits_header(pkg):
    import csv
    try:
        with open(pkg.path(SPLITS_PATH), encoding="utf-8-sig", newline="") as f:
            return next(csv.reader(f), [])
    except (OSError, UnicodeDecodeError, csv.Error):
        return []


def _split_sets(pkg, desc, licence, many, distribution, record_sets):
    """R5-20c: a cr:FileObject for evidence/splits.csv, a `splits` RecordSet (dataType cr:Split) mapping train, tune
    and test to cr:TrainingSplit, cr:ValidationSplit and cr:TestSplit, and a `split_assignment` RecordSet with the
    fields table, record_id and split, where split references splits/name. Added when the package lists
    evidence/splits.csv (a Level 3 artefact); with several licences only to the file of the resource's licence. The
    `table` field is left out when splits.csv has no table column (one data table, R6-27)."""
    r = splits_resource(desc)
    if r is None or (many and effective_licence(r, desc) != licence):
        return
    h = str(r.get("hash", ""))
    fo_id = f"file-{r.get('name')}"
    distribution.append({"@type": "cr:FileObject", "@id": fo_id, "name": SPLITS_PATH, "contentUrl": SPLITS_PATH,
                         "encodingFormat": "text/csv", "sha256": h[7:] if h.startswith("sha256:") else h})
    record_sets.append({
        "@type": "cr:RecordSet", "@id": SPLIT_RS, "name": SPLIT_RS, "dataType": "cr:Split",
        "description": "The splits of evidence/splits.csv (R6-27): train, tune and test", "key": {"@id": "splits/name"},
        "field": [{"@type": "cr:Field", "@id": "splits/name", "name": "name", "dataType": "sc:Text"},
                  {"@type": "cr:Field", "@id": "splits/url", "name": "url", "dataType": "sc:URL"}],
        "data": [{"splits/name": n, "splits/url": u} for n, u in SPLIT_URLS]})
    header = _splits_header(pkg)
    cols = [c for c in ("table", "record_id", "split") if c != "table" or "table" in header]
    fields = []
    for c in cols:
        f = {"@type": "cr:Field", "@id": f"{ASSIGN_RS}/{c}", "name": c, "dataType": "sc:Text",
             "source": {"fileObject": {"@id": fo_id}, "extract": {"column": c}}}
        if c == "split":
            f["references"] = {"field": {"@id": "splits/name"}}
        fields.append(f)
    record_sets.append({"@type": "cr:RecordSet", "@id": ASSIGN_RS, "name": ASSIGN_RS,
                        "description": "The split of each record (evidence/splits.csv, R6-27)", "field": fields})


def _schema_file(pkg, r):
    from .tables import table_schema
    return table_schema(pkg, r)


def _index_paths(pkg, r):
    from .tables import read
    t = read(pkg, r)
    col = t.column("path") if not t.error else None
    return [str(p) for p in col or [] if p]


def generators(desc, strict=True):
    """{view path: callable(pkg, desc, canonical_hash)} for `build.seal`."""
    return {p: (lambda pkg, d, h, _p=p: generate(pkg, d, h, _p, strict)) for p in croissant_files(desc)}
