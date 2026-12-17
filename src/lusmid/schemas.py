"""Offline JSON Schema loading (R15-03: nothing is fetched from the network).

The LUSMID profile is JSON Schema 2020-12 and includes the Data Package v2 profile, which is draft-07,
through allOf. Both are stored in data/schemas (vendor/ holds the unmodified Data Package v2 files,
downloaded from https://datapackage.org/profiles/2.0/ on 2026-12-09; their hashes are in vendor/SOURCES.json).
The profiles are used through vendor/<name>.lusmid-patched.json, which add the `list` field type
the v2 text defines but the published profile omits (scripts/patch_tableschema.py, spec issue 38).
"""
import functools
import json
import os

from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT7, DRAFT202012

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "schemas")
DP_V2 = "https://datapackage.org/profiles/2.0/"
PROFILE_IRI = "https://w3id.org/lusmid/profiles/0.1/datapackage.json"
REFS_IRI = "https://w3id.org/lusmid/schemas/0.1/refs.schema.json"
CARD_IRI = "https://w3id.org/lusmid/schemas/0.1/card_front_matter.schema.json"
REPORT_IRI = "https://w3id.org/lusmid/schemas/0.1/conformance_report.schema.json"
# Level 2 (Stage 2, P16): evidence-file schemas authored from the clause text (build/spec_issues_P16.md)
_S = "https://w3id.org/lusmid/schemas/0.1/"
PROVENANCE_IRI = _S + "provenance.schema.json"
QUALITY_IRI = _S + "quality.schema.json"
AUDIT_TRAIL_IRI = _S + "audit_trail_refs.schema.json"
RETENTION_IRI = _S + "retention.schema.json"
RELEASE_REF_IRI = _S + "release_ref.schema.json"
QMS_META_IRI = _S + "qms_index_meta.schema.json"
PREPROCESSING_IRI = _S + "preprocessing.schema.json"
LEVEL2_SCHEMAS = {  # file in data/schemas -> IRI
    "provenance.schema.json": PROVENANCE_IRI, "quality.schema.json": QUALITY_IRI,
    "audit_trail_refs.schema.json": AUDIT_TRAIL_IRI, "retention.schema.json": RETENTION_IRI,
    "release_ref.schema.json": RELEASE_REF_IRI, "qms_index_meta.schema.json": QMS_META_IRI,
    "preprocessing.schema.json": PREPROCESSING_IRI,
}
# Level 3 (Stage 3, P31): evidence-file schemas authored from 6.13 (build/spec_issues_P31.md)
INTENDED_USE_IRI = _S + "intended_use.schema.json"
SPLIT_IRI = _S + "split.schema.json"
LABELS_IRI = _S + "labels.schema.json"
MONITORING_BASELINE_IRI = _S + "monitoring_baseline.schema.json"
LEVEL3_SCHEMAS = {
    "intended_use.schema.json": INTENDED_USE_IRI, "split.schema.json": SPLIT_IRI,
    "labels.schema.json": LABELS_IRI, "monitoring_baseline.schema.json": MONITORING_BASELINE_IRI,
}
# Module C (Stage 4, P42): evidence-file schemas authored from 4.7 and 6.14 (build/spec_issues_P42.md)
SET_IRI = _S + "set.schema.json"
CUSTODY_IRI = _S + "custody.schema.json"
TEST_PLAN_REF_IRI = _S + "test_plan_ref.schema.json"
CHANGE_TRIGGERS_IRI = _S + "change_triggers.schema.json"
SUPPLIER_EVIDENCE_IRI = _S + "supplier_evidence.schema.json"
# The use gate (6.17, R6-52 to R6-60)
USE_GATE_IRI = _S + "use_gate.schema.json"
USE_GATE_SCHEMAS = {"use_gate.schema.json": USE_GATE_IRI}
LEVEL3C_SCHEMAS = {
    "set.schema.json": SET_IRI, "custody.schema.json": CUSTODY_IRI, "test_plan_ref.schema.json": TEST_PLAN_REF_IRI,
    "change_triggers.schema.json": CHANGE_TRIGGERS_IRI, "supplier_evidence.schema.json": SUPPLIER_EVIDENCE_IRI,
}


def short(msg, n=400):
    """A schema message repeats the whole value it is about; keep its beginning and its end, where the reason stands."""
    return msg if len(msg) <= n else f"{msg[:n // 2]} [...] {msg[-n // 2:]}"


def csv_columns() -> dict:
    """Required columns of Level 2 and Level 3 evidence tables (data/schemas/csv_columns.json)."""
    return _read("csv_columns.json")


def _read(rel):
    with open(os.path.join(HERE, *rel.split("/")), encoding="utf-8") as f:
        return json.load(f)


@functools.lru_cache(maxsize=None)
def registry() -> Registry:
    pairs = []
    for name in ("datapackage", "dataresource", "tableschema"):  # patched copies add `list` (spec issue 38)
        pairs.append((DP_V2 + name + ".json",
                       Resource.from_contents(_read(f"vendor/{name}.lusmid-patched.json"), default_specification=DRAFT7)))
    for rel, iri in (("datapackage.json", PROFILE_IRI), ("refs.schema.json", REFS_IRI),
                     ("card_front_matter.schema.json", CARD_IRI), ("conformance_report.schema.json", REPORT_IRI),
                     *LEVEL2_SCHEMAS.items(), *LEVEL3_SCHEMAS.items(), *LEVEL3C_SCHEMAS.items(),
                     *USE_GATE_SCHEMAS.items()):
        pairs.append((iri, Resource.from_contents(_read(rel), default_specification=DRAFT202012)))
    return Registry().with_resources(pairs)


@functools.lru_cache(maxsize=None)
def validator(iri: str) -> Draft202012Validator:
    schema = registry().contents(iri)
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, registry=registry())


def errors(iri: str, instance) -> list:
    """All schema errors as (json-path, message), sorted for deterministic reports (R15-01)."""
    out = []
    for e in validator(iri).iter_errors(instance):
        leaves = _leaves(e)
        for leaf in leaves:
            out.append((leaf.json_path, short(leaf.message)))
    return sorted(set(out))


def _leaves(e):
    """For allOf/anyOf/if-then errors report the most specific causes, not the wrapper."""
    if e.context:
        best = [c for c in e.context]
        out = []
        for c in best:
            out.extend(_leaves(c))
        return out or [e]
    return [e]
