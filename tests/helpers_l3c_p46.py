"""P46 extension of the good module C set (tests/helpers_l3c.py). FICTIONAL data only.

extend_full(d): adds to evidence/refs.json of the full package (before sealing, so both members carry it) the QMS
record of the fictional model artefact FX-DISS-RISK 1.0.0 (its sha256 equals configuration_hashes.model.sha256 of
change_triggers.json, which is how P3C-CHG-01 checks the model hash offline, build/spec_issues_P46.md P46-2) and a
fictional retained-sample store, the location pointer of physical test-object sets in the P46 test variants.
"""
from helpers_l2 import sha
from helpers_l3 import MODEL_ID, MODEL_VERSION

MODEL_ARTEFACT = f"fictional model artefact {MODEL_ID} {MODEL_VERSION}".encode()  # as helpers_l3c._module_c hashes it
MODEL_SHA = sha(MODEL_ARTEFACT)
MODEL_REF = "ref-model-artefact-01"
PHYS_STORE_REF = "ref-phys-store-01"  # location of retained fictional physical test objects (used by P46 variants)


def extend_full(d):
    from helpers_l3c import _ptr
    d.docs["evidence/refs.json"]["refs"].extend([
        _ptr(MODEL_REF, "verification_record", "FX-MODEL-ARTEFACT-DISS-RISK-1.0.0", sha256=MODEL_SHA),
        _ptr(PHYS_STORE_REF, "verification_record", "FX-RETAINED-SAMPLE-STORE-01")])
