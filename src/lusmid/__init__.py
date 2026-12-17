"""LUSMID reference self-check tool (draft).

LUSMID = Life-science Unified Standard for Machine-ready, Inspectable Data.
This package checks a data package against the draft specification (0.1 consultation draft).
It produces a self-check report. It never certifies anything.
"""

__version__ = "0.1.0.dev0"
SPEC_VERSION = "0.1"
SPEC_TEXT_VERSION = "0.1-draft"  # the 0.1 consultation draft (front matter F.2, R15-08)
SPEC_IRI = "https://w3id.org/lusmid/spec/0.1"  # proposed only; not registered (spec 5.6)
PROFILE_SCHEMA_IRI = "https://w3id.org/lusmid/profiles/0.1/datapackage.json"  # proposed only; = profile $id (5.6, R5-04)
