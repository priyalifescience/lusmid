"""P12: conformance fixtures (R15-13). Every Level 1 check fails on its broken copy and passes on the good one."""
import hashlib
import json
import os
import sys

import pytest

from lusmid.cli import _load_checks
from lusmid.registry import REGISTRY

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONF = os.path.join(ROOT, "conformance")
VENDOR = os.path.join(ROOT, "src", "lusmid", "data", "schemas", "vendor")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import make_fixtures  # noqa: E402


def tree(folder):
    out = {}
    for d, _, fs in os.walk(folder):
        for f in fs:
            p = os.path.join(d, f)
            out[os.path.relpath(p, folder).replace(os.sep, "/")] = open(p, "rb").read()
    return out


def test_every_level_1_check_has_one_fixture():
    _load_checks()
    exp = json.load(open(os.path.join(CONF, "expected.json"), encoding="utf-8"))
    covered = sorted(e["check"] for e in exp["fixtures"] if e.get("check"))
    level1 = sorted(cid for cid, c in REGISTRY.items() if c.level == 1)  # Level 2 fixtures come in P26
    assert covered == level1 and len(covered) == 28


@pytest.fixture(scope="module")
def results():
    return make_fixtures.verify(CONF)


def test_good_fixture_passes_everything(results):
    good = [r for r in results if r[0] == "good" and r[1] == "-"]
    assert good and good[0][2] == []


@pytest.mark.parametrize("run", ["no_qms_index", "no_qms_index_strict"])
def test_good_without_qms_index_cc40(results, run):
    # CC-40: without --qms-index, Level 1 confirmed with P2-REC-01 warn (exit 0); under --strict it blocks (exit 2)
    row = next(r for r in results if r[1] == run)
    assert row[3], row


@pytest.mark.parametrize("cid", sorted(c for c, _, _ in make_fixtures.MUTATIONS))
def test_broken_fixture_fails_only_its_check(results, cid):
    row = next(r for r in results if r[1] == cid)
    assert row[2] == [cid], row


def test_fixtures_regenerate_byte_identical(tmp_path):
    make_fixtures.make(str(tmp_path / "conformance"))
    got, want = tree(tmp_path / "conformance"), tree(CONF)
    # level2/, level3/ and level3c/ hold the Level 2, 3 and 3+C fixtures (scripts/make_fixtures_l2.py, make_fixtures_l3.py);
    # README.md and use_gate/ are written by hand
    want = {k: v for k, v in want.items()
            if "conformance_report" not in k and not k.startswith(("level2/", "level3/", "level3c/", "use_gate/"))
            and k != "README.md"}
    assert got.keys() == want.keys()
    assert [k for k in got if got[k] != want[k]] == []


def test_vendored_profiles_unchanged_and_patch_recorded():
    src = json.load(open(os.path.join(VENDOR, "SOURCES.json"), encoding="utf-8"))
    for name, digest in src["files"].items():
        assert hashlib.sha256(open(os.path.join(VENDOR, name), "rb").read()).hexdigest() == digest, name
    for name in ("datapackage", "dataresource", "tableschema"):
        patched = open(os.path.join(VENDOR, f"{name}.lusmid-patched.json"), encoding="utf-8").read()
        assert '"list"' in patched and src["files"][f"{name}.json"] in patched
