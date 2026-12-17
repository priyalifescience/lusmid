"""`lusmid build`: write generated views and fill in hashes (spec 15.2). Changes only the package's own files.

Order (breaks the circle of R5-08): 1) bytes and sha256 of every non-view file; 2) canonical hash;
3) views written with that hash; 4) bytes and sha256 of the views; 5) lusmid.package_hash.
"""
import json
import os

from . import hashing, tables
from .canonical import sha256_file
from .package import load


VIEW_MEDIATYPES = {".jsonld": "application/ld+json", ".yaml": "application/yaml", ".csv": "text/csv",
                   ".json": "application/json"}


def _view_mediatype(path):
    return next((m for e, m in VIEW_MEDIATYPES.items() if str(path).endswith(e)), "text/plain")


def _fill(pkg, r):
    p = pkg.path(r["path"])
    if os.path.isfile(p):
        r["bytes"] = os.path.getsize(p)
        r["hash"] = "sha256:" + sha256_file(p)


def write_descriptor(root, desc):
    with open(os.path.join(root, "datapackage.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(desc, f, indent=2, ensure_ascii=False)
        f.write("\n")


def seal(root, generators=None, package_hash=True):
    """Fill hashes and write views. `generators`: {view path: callable(pkg, canonical_hash) -> bytes} for views
    other than the regenerable text views (P08 adds croissant.json). Returns the canonical hash."""
    tables.clear_cache()
    pkg = load(root)
    desc = pkg.descriptor
    if desc is None:
        raise ValueError(pkg.descriptor_error)
    generators = dict(generators or {})
    res = desc.setdefault("resources", [])
    for path in generators:
        if not any(r.get("path") == path for r in res):
            res.append({"name": path.replace(".", "-").replace("/", "-").lower(), "path": path,
                        "lusmid:role": "view", "mediatype": _view_mediatype(path)})
    for r in res:
        if r.get("lusmid:role") != "view":
            _fill(pkg, r)
    canon = hashing.canonical_hash(desc)
    for r in res:
        if r.get("lusmid:role") != "view":
            continue
        path = r["path"]
        name = path.rsplit("/", 1)[-1]
        data = None
        if path in generators:
            data = generators[path](pkg, desc, canon)
        else:
            data = hashing.regenerate(name, desc, lambda x: tables.table_schema(pkg, x))
        if data is not None:
            full = pkg.path(path)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "wb") as f:
                f.write(data)
        _fill(pkg, r)
    if package_hash:
        desc.setdefault("lusmid", {})["package_hash"] = canon
    write_descriptor(root, desc)
    tables.clear_cache()
    return canon


LEVEL2_CLAIMS = ("2", "3", "3+C")


def _ensure_dictionary(root, desc):
    """R5-31: dictionary.csv is required from Level 2. List it as a view so seal() generates it."""
    lb = desc.get("lusmid") if isinstance(desc.get("lusmid"), dict) else {}
    if str(lb.get("level_claimed")) not in LEVEL2_CLAIMS:
        return False
    res = desc.setdefault("resources", [])
    if any(isinstance(r, dict) and r.get("path") == "dictionary.csv" for r in res):
        return False
    res.append({"name": "dictionary", "path": "dictionary.csv", "lusmid:role": "view", "mediatype": "text/csv",
                "description": "Data dictionary generated from the Table Schemas (R5-31)"})
    write_descriptor(root, desc)
    return True


def build(root, strict=True):
    """Generate every view (Croissant files, SHA256SUMS, dictionary.csv, and the Level 2 views dcat.jsonld or
    odcs.yaml) and fill all hashes."""
    from . import croissant, views_l2
    pkg = load(root)
    if pkg.descriptor is None:
        raise ValueError(pkg.descriptor_error)
    if _ensure_dictionary(root, pkg.descriptor):
        pkg = load(root)
    gens = dict(croissant.generators(pkg.descriptor, strict=strict))
    gens.update(views_l2.generators(pkg.descriptor, strict=strict))
    return seal(root, gens)
