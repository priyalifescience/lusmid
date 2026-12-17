"""Make vendor/dcat-ap-3.0.1/shacl/shapes.lusmid-patched.ttl from the unmodified DCAT-AP 3.0.1 shapes.ttl (P28).

The published shapes.ttl links :DateOrDateTimeDataType_Shape from five property shapes with `sh:shape`, which is
not a SHACL Core term, so pySHACL (or any SHACL processor) never runs those date checks. The patch replaces exactly
those five links by `sh:node` (lusmid.checks.l2_catalogue.patch_shapes); the original file stays byte for byte.
After running, put the printed sha256 into vendor/SOURCES.json (entry dcat-ap-3.0.1/shacl/shapes.lusmid-patched.ttl).
Run: python scripts/patch_dcat_shapes.py
"""
import hashlib
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from lusmid.checks import l2_catalogue  # noqa: E402


def main():
    shacl = os.path.join(l2_catalogue.VENDOR, l2_catalogue.DCAT_DIR, "shacl")
    raw = l2_catalogue.vendor_bytes(f"{l2_catalogue.DCAT_DIR}/shacl/shapes.ttl")  # sha256-checked original
    out = l2_catalogue.patch_shapes(raw)
    with open(os.path.join(shacl, "shapes.lusmid-patched.ttl"), "wb") as f:
        f.write(out)
    print("shapes.lusmid-patched.ttl", hashlib.sha256(out).hexdigest())


if __name__ == "__main__":
    main()
