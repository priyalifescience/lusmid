import copy

import pytest

from helpers import CSV, README, descriptor
from lusmid import schemas

FILES = {"data/batches.csv": CSV.encode(), "README.md": README.encode()}
IRI = schemas.PROFILE_IRI


def good():
    return descriptor(FILES)


def errs(d):
    return schemas.errors(IRI, d)


def test_schemas_are_valid_and_offline():
    schemas.validator(IRI)
    schemas.validator(schemas.REFS_IRI)


def test_good_descriptor_passes():
    assert errs(good()) == []


def test_gmp_record_example_passes():
    d = good()
    L = d["lusmid"]
    L.update(record_class="gmp_record", access="restricted", residency=["IE"], external_llm_allowed=False,
             profiles=["lusmid:gmp-record/0.1"], actor_id_pattern="^U-[A-Z0-9]{6}$",
             governance={"gmp_scope_decision": {"decision": "in_gmp",
                                                "approval": {"ref_id": "ref-scope-01", "sha256": "a" * 64}}})
    L.pop("synthetic_example")
    d["resources"][0]["schema"].update({"lusmid:recordStatus": "original", "lusmid:originalMedium": "electronic",
                                        "lusmid:systemOfRecord": {"ref_id": "ref-mes-01"}})
    assert errs(d) == []


def _bad(change):
    d = good()
    change(d)
    return errs(d)


BAD = {
    "wrong $schema": lambda d: d.__setitem__("$schema", "https://datapackage.org/profiles/2.0/datapackage.json"),
    "no lusmid block": lambda d: d.pop("lusmid"),
    "missing licences": lambda d: d["lusmid"].pop("licences"),
    "bad level": lambda d: d["lusmid"].__setitem__("level_claimed", "4"),
    "bad record class": lambda d: d["lusmid"].__setitem__("record_class", "gmp"),
    "bad version": lambda d: d["lusmid"].__setitem__("dataset_version", "v1"),
    "created_at without offset": lambda d: d["lusmid"].__setitem__("created_at", "2027-01-10T09:00:00"),
    "frozen without package_hash": lambda d: d["lusmid"].__setitem__("frozen", True),
    "internal without residency": lambda d: d["lusmid"].__setitem__("access", "internal"),
    "LicenseRef without terms path": lambda d: d["lusmid"].__setitem__("licences", [{"name": "LicenseRef-acme-terms"}]),
    "frozen resource without hash": lambda d: (d["lusmid"].update(frozen=True, package_hash="a" * 64),
                                               d["resources"][0].pop("hash")),
    "md5 style hash": lambda d: d["resources"][0].__setitem__("hash", "d25c9c77f588f5dc32059d2da1136c02"),
    "unknown role": lambda d: d["resources"][0].__setitem__("lusmid:role", "table"),
    "absolute path": lambda d: d["resources"][0].__setitem__("path", "/etc/data.csv"),
    "parent path": lambda d: d["resources"][0].__setitem__("path", "../data.csv"),
    "table without schema": lambda d: d["resources"][0].pop("schema"),
    "boolean without trueValues": lambda d: d["resources"][0]["schema"]["fields"][5].pop("trueValues"),
    "boolean with yes/no": lambda d: d["resources"][0]["schema"]["fields"][5].__setitem__("trueValues", ["yes"]),
    "unknown field type": lambda d: d["resources"][0]["schema"]["fields"][0].__setitem__("type", "text"),
    "bad currency": lambda d: d["resources"][0]["schema"]["fields"][3].__setitem__("lusmid:currency", "euro"),
    "unknown profile": lambda d: d["lusmid"].__setitem__("profiles", ["lusmid:gmp/0.1"]),
    "public reference claiming gmp-record": lambda d: d["lusmid"].update(
        record_class="public_reference", profiles=["lusmid:gmp-record/0.1"]),
}


@pytest.mark.parametrize("name", sorted(BAD))
def test_bad_descriptor_rejected(name):
    assert _bad(BAD[name]), f"{name} should be rejected"


def test_live_resource_may_omit_hash_and_bytes():
    """CC-33 (R4-04): bytes and hash are required only when frozen."""
    d = good()
    assert d["lusmid"].get("frozen") is not True
    for k in ("hash", "bytes"):
        d["resources"][0].pop(k)
    assert errs(d) == []
    f = good()
    f["lusmid"].update(frozen=True, package_hash="a" * 64)
    assert errs(f) == []  # so the frozen case below fails for the missing hash alone


def test_gmp_record_without_scope_decision_rejected():
    d = good()
    d["lusmid"].update(record_class="gmp_record", profiles=["lusmid:gmp-record/0.1"], actor_id_pattern="^U-.+$",
                       governance={})
    d["lusmid"].pop("synthetic_example")
    assert any("gmp_scope_decision" in m for _, m in errs(d))


def test_fictional_gmp_example_is_allowed():
    # spec 5.4 synthetic_example and Annex B planned example: a declared fictional package may fill the gmp-record
    # profile; it can never be GMP evidence (build bug fixed in P11: the P02 schema had forbidden this)
    d = good()
    d["lusmid"].update(record_class="gmp_record", profiles=["lusmid:gmp-record/0.1"], actor_id_pattern="^U-.+$",
                       governance={"gmp_scope_decision": {"decision": "in_gmp",
                                                          "approval": {"ref_id": "r1", "sha256": "b" * 64}}})
    assert d["lusmid"]["synthetic_example"] is True
    assert errs(d) == []


def test_outside_gmp_needs_rationale():
    d = good()
    d["lusmid"].update(record_class="gmp_record", profiles=["lusmid:gmp-record/0.1"], actor_id_pattern="^U-.+$",
                       governance={"gmp_scope_decision": {"decision": "outside_gmp",
                                                          "approval": {"ref_id": "r1", "sha256": "b" * 64}}})
    d["lusmid"].pop("synthetic_example")
    assert any("scope_rationale" in m for _, m in errs(d))


def test_refs_schema():
    good_refs = {"$schema": schemas.REFS_IRI, "refs": [
        {"ref_id": "ref-scope-01", "kind": "approval", "system": "eqms:QMS-01", "document_id": "QA-DEC-17",
         "version": "1", "approved_at": "2027-01-08T10:00:00+00:00", "sha256": "c" * 64,
         "retrieved_at": "2027-01-10T08:00:00+00:00", "attested_by": "U-7Q2K9P"}]}
    assert schemas.errors(schemas.REFS_IRI, good_refs) == []
    bad = copy.deepcopy(good_refs)
    bad["refs"][0].pop("sha256")
    assert schemas.errors(schemas.REFS_IRI, bad)
    bad = copy.deepcopy(good_refs)
    bad["refs"][0]["uri"] = "https://user:secret@qms.example/doc/17"
    assert schemas.errors(schemas.REFS_IRI, bad)


def test_data_package_v2_base_rules_apply():
    d = good()
    d["keywords"] = "not-an-array"  # only the Data Package v2 base profile defines keywords
    assert any("keywords" in p for p, _ in errs(d))
    d = good()
    d["resources"][0]["schema"]["primaryKey"] = 5  # Table Schema v2 rule from the base profile
    assert errs(d)


def test_list_field_type_is_accepted():
    # Table Schema v2 text defines `list`; the published 2.0 profile omits it (spec issue 38, local patch)
    d = good()
    d["resources"][0]["schema"]["fields"].append(
        {"name": "tags", "type": "list", "delimiter": ";", "itemType": "string", "description": "Tags"})
    assert errs(d) == []
    d["resources"][0]["schema"]["fields"][-1]["itemType"] = "geopoint"
    assert errs(d)
