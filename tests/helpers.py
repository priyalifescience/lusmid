"""Builds a small valid Level 1 package in a temp folder. FICTIONAL data, for tests only."""
import copy
import hashlib
import json
import os

CSV = (
    "batch_id,product_code,started_at,yield_pct,tablet_count,passed\r\n"
    "FX-0001,PRD-A,2027-01-04T08:00:00+00:00,97.5,120000,true\r\n"
    "FX-0002,PRD-A,2027-01-05T08:00:00+00:00,96.1,118500,true\r\n"
    "FX-0003,PRD-B,2027-01-06T08:00:00+00:00,91.0,110200,false\r\n"
)

README = """---
pretty_name: "Fictional tablet batches (test package, synthetic)"
license: cc-by-4.0
tags: [tabular, synthetic]
lusmid_spec: https://w3id.org/lusmid/spec/0.1
lusmid_level_claimed: "1"
lusmid_author_role: data_owner
lusmid_reviewer_role: qa_reviewer
lusmid_review_date: 2027-01-10
---
# Fictional tablet batches

This package is fictional and made for software tests. No real company, site or person is described.

## Motivation

Test input for the LUSMID self-check tool.

## Composition

One row is one fictional tablet batch: identifier, product code, start time, yield and tablet count.

## Collection

Written by hand for the tests; no system of record.

## Preprocessing / cleaning / labelling

None.

## Uses

Software tests of the self-check tool.

### Known biases and gaps

Three hand-written rows; no real process variation is shown.

Not for:
- any real batch decision
- training or testing a model

## Distribution

Public, CC BY 4.0. Nothing leaves any site because nothing came from one.

## Maintenance

Maintained with the test suite; changes follow the code history.
"""

TABLE_SCHEMA = {
    "fields": [
        {"name": "batch_id", "type": "string", "description": "Batch identifier"},
        {"name": "product_code", "type": "string", "description": "Product code"},
        {"name": "started_at", "type": "datetime", "description": "Batch start time"},
        {"name": "yield_pct", "type": "number", "description": "Batch yield", "lusmid:unit": "%"},
        {"name": "tablet_count", "type": "integer", "description": "Tablets made", "lusmid:unit": "{count}"},
        {"name": "passed", "type": "boolean", "description": "Batch passed release testing",
         "trueValues": ["true"], "falseValues": ["false"]},
    ],
    "primaryKey": ["batch_id"],
    "missingValues": [""],
}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def descriptor(files):
    """files: {relpath: bytes}"""
    def res(name, path, role, **extra):
        b = files[path]
        r = {"name": name, "path": path, "bytes": len(b), "hash": "sha256:" + sha(b), "lusmid:role": role}
        r.update(extra)
        return r
    return {
        "$schema": "https://w3id.org/lusmid/profiles/0.1/datapackage.json",
        "name": "fictional-tablet-batches",
        "title": "Fictional tablet batches",
        "description": "Fictional tablet batch records made for the LUSMID self-check tests. Synthetic; no real site.",
        "homepage": "https://example.org/lusmid-tests/fictional-tablet-batches",
        "contributors": [{"title": "LUSMID test suite (fictional publisher)", "roles": ["creator"]}],
        "lusmid": {
            "spec": "https://w3id.org/lusmid/spec/0.1",
            "level_claimed": "1",
            "profiles": [],
            "record_class": "research",
            "access": "public",
            "personal_data": "none",
            "licences": [{"name": "CC-BY-4.0"}],
            "dataset_version": "0.1.0+data.2027-01-10",
            "frozen": False,
            "regulatory_baseline": "xw-2026.12-a22draft2025-07",
            "created_at": "2027-01-10T09:00:00+00:00",
            "synthetic_example": True,
        },
        "resources": [
            res("batches", "data/batches.csv", "data", type="table", format="csv", mediatype="text/csv",
                encoding="utf-8", schema=copy.deepcopy(TABLE_SCHEMA)),
            res("readme", "README.md", "card", mediatype="text/markdown"),
        ],
    }


def add_croissant(folder, desc):
    """Generate croissant view(s) for the (possibly mutated) package without touching other hashes.
    A package_hash that matched before is kept in step; a deliberately wrong one stays wrong."""
    from lusmid import croissant, hashing
    from lusmid.package import load
    from lusmid.tables import clear_cache
    try:
        before = hashing.canonical_hash(desc)
        paths = croissant.croissant_files(desc)
        res = desc["resources"]
        for p in paths:
            if not any(isinstance(r, dict) and r.get("path") == p for r in res):
                res.append({"name": p.replace(".", "-"), "path": p, "lusmid:role": "view",
                            "mediatype": "application/json"})
        canon = hashing.canonical_hash(desc)
        lb = desc["lusmid"]
        if lb.get("package_hash") == before:
            lb["package_hash"] = canon
        _write_desc(folder, desc)
        clear_cache()
        pkg = load(folder)
        for p in paths:
            b = croissant.generate(pkg, desc, canon, p, strict=False)
            with open(os.path.join(folder, p), "wb") as f:
                f.write(b)
            r = next(r for r in res if isinstance(r, dict) and r.get("path") == p)
            r["bytes"], r["hash"] = len(b), "sha256:" + sha(b)
        clear_cache()
    except Exception:  # broken test packages simply get no croissant file
        pass


def _write_desc(folder, desc):
    with open(os.path.join(folder, "datapackage.json"), "w", encoding="utf-8") as f:
        json.dump(desc, f, indent=2, ensure_ascii=False)


def write_package(folder, mutate=None, files=None, croissant=True):
    """Write the good package; `mutate(desc, files)` may change either before writing."""
    files = dict(files or {"data/batches.csv": CSV.encode(), "README.md": README.encode()})
    desc = descriptor(files)
    if mutate:
        mutate(desc, files)
    for rel, b in files.items():
        p = os.path.join(folder, *rel.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(b)
    _write_desc(folder, desc)
    if croissant:
        add_croissant(folder, desc)
        _write_desc(folder, desc)
    return desc
