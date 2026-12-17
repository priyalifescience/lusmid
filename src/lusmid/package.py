"""Loading a LUSMID package folder (read-only)."""
import re
import os
from dataclasses import dataclass, field

from .canonical import loads_ijson


# R5-03: validator outputs and the release pointer are never listed in the descriptor and never hashed.
VALIDATOR_OUTPUTS = re.compile(r"^(conformance_report\.(json|json\.sha256|html)|badge\.svg|release_ref\.json)$")


def is_validator_output(rel: str) -> bool:
    return bool(VALIDATOR_OUTPUTS.match(rel))


@dataclass
class Package:
    root: str
    descriptor: dict | None = None
    descriptor_error: str = ""
    files: list = field(default_factory=list)  # every file under root, relative POSIX paths, sorted

    # ---- convenience accessors -------------------------------------------------
    @property
    def lusmid(self) -> dict:
        d = self.descriptor or {}
        b = d.get("lusmid")
        return b if isinstance(b, dict) else {}

    @property
    def resources(self) -> list:
        r = (self.descriptor or {}).get("resources")
        return [x for x in r if isinstance(x, dict)] if isinstance(r, list) else []

    @property
    def record_class(self) -> str:
        return str(self.lusmid.get("record_class", ""))

    @property
    def access(self) -> str:
        return str(self.lusmid.get("access", ""))

    @property
    def profiles(self) -> list:
        p = self.lusmid.get("profiles")
        return [str(x) for x in p] if isinstance(p, list) else []

    @property
    def content_files(self) -> list:
        """Every file except validator outputs (R5-03)."""
        return [f for f in self.files if not is_validator_output(f)]

    def path(self, rel: str) -> str:
        return os.path.join(self.root, *rel.split("/"))

    def exists(self, rel: str) -> bool:
        return os.path.isfile(self.path(rel))


def resource_list(desc) -> list:
    """The descriptor's `resources` as a list ([] when it is missing or not an array: P1-DP-01 reports that; P50).
    Its items are returned as they are (callers keep their own isinstance(r, dict) test)."""
    r = desc.get("resources") if isinstance(desc, dict) else None
    return r if isinstance(r, list) else []


def load(root: str) -> Package:
    root = os.path.abspath(root)
    pkg = Package(root=root)
    files = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in (".git",))
        for fn in sorted(filenames):
            full = os.path.join(dirpath, fn)
            files.append(os.path.relpath(full, root).replace(os.sep, "/"))
    pkg.files = sorted(files)
    dp = os.path.join(root, "datapackage.json")
    if not os.path.isfile(dp):
        pkg.descriptor_error = "datapackage.json not found at the package root"
        return pkg
    try:
        with open(dp, encoding="utf-8") as f:
            d, problems = loads_ijson(f.read())
    except (ValueError, UnicodeDecodeError) as e:
        pkg.descriptor_error = f"datapackage.json is not valid UTF-8 JSON: {e}"
        return pkg
    if not isinstance(d, dict):
        pkg.descriptor_error = "datapackage.json must hold a JSON object"
        return pkg
    if problems:  # R5-01a (CC-05): parses, but is not I-JSON; the checks that hash it fail (hashing.canonical_hash)
        d = Descriptor(d)
        d.ijson_problems = problems
    pkg.descriptor = d
    return pkg


class Descriptor(dict):
    """A parsed datapackage.json that is not I-JSON (R5-01a): `ijson_problems` lists why. hashing.canonical_hash
    refuses it, so P1-HASH-01, P1-VIEW-01 and P1-ODCS-01 fail it; it is not a descriptor-parse error (R15-06)."""
    ijson_problems: list = []
