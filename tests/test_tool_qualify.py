"""Qualification kit (lusmid qualify): installation record, Level 1 conformance cases, comparison with an earlier
installation manifest."""
import json
import os
import shutil

import pytest

from lusmid import cli
from lusmid.tools import qualify
from lusmid.tools.base import ToolProblem, render_html, run_tool

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONF = os.path.join(ROOT, "conformance")


def _files(folder):
    out = []
    for d, _, fs in os.walk(folder):
        for f in sorted(fs):
            p = os.path.join(d, f)
            out.append((os.path.relpath(p, folder).replace(os.sep, "/"), open(p, "rb").read()))
    return out


@pytest.fixture(scope="module")
def full():
    return run_tool(qualify, {}, {"site": "Fictional Pharma Ltd", "risk": "medium"})


def test_full_run_passes_every_case(full):
    assert full["verdict"]["status"] == "pass"
    cases = next(s for s in full["sections"] if s["key"] == "cases")
    exp = json.load(open(os.path.join(CONF, "expected.json"), encoding="utf-8"))
    assert cases["rows_total"] == len(exp["fixtures"]) == 31
    assert all(r[-1] == "as expected" for r in cases["rows"])
    assert any(r[1] == "P1-DP-02" and r[3] == "P1-DP-02" for r in cases["rows"])
    use = dict((r[0], r[1]) for r in next(s for s in full["sections"] if s["key"] == "intended_use")["rows"])
    assert use["Site or company"] == "Fictional Pharma Ltd" and use["Risk class"] == "medium"
    man = json.loads(full["attachments"][0]["text"])
    assert man["format"] == "lusmid-installation/0.1" and "tools/qualify.py" in man["files"]
    assert len(man["installation_sha256"]) == 64
    html = render_html(full)
    assert "Review and sign-off" in html and "Known limits" in html and "7 of 15" in html


def test_manifest_is_stable_and_ignores_caches():
    a, b = qualify.installation_manifest(), qualify.installation_manifest()
    assert a["installation_sha256"] == b["installation_sha256"]
    assert not any("__pycache__" in p or p.endswith(".pyc") for p in a["files"])


def test_comparison_with_earlier_manifest():
    man = qualify.installation_manifest()
    same = json.dumps(man).encode()
    rep = run_tool(qualify, {"expected": [("old.json", same)]}, {"skip_cases": True})
    cmp_ = next(s for s in rep["sections"] if s["key"] == "compare_files")
    assert cmp_["status"] == "pass" and cmp_["rows_total"] == 0
    assert rep["verdict"]["status"] == "warn"  # cases skipped
    old = dict(man, files=dict(man["files"]), lusmid="0.0.9", installation_sha256="0" * 64)
    old["files"]["cli.py"] = "f" * 64
    old["files"]["gone.py"] = "e" * 64
    del old["files"]["tools/qualify.py"]
    rep = run_tool(qualify, {"expected": [("old.json", json.dumps(old).encode())]}, {"skip_cases": True})
    rows = next(s for s in rep["sections"] if s["key"] == "compare_files")["rows"]
    assert ["cli.py", "changed"] in rows and ["gone.py", "removed"] in rows and ["tools/qualify.py", "new"] in rows
    ver = next(s for s in rep["sections"] if s["key"] == "compare_versions")["rows"]
    assert ["lusmid", "0.0.9", man["lusmid"]] in ver
    with pytest.raises(ToolProblem):
        run_tool(qualify, {"expected": [("x.json", b"{\"format\": \"other\"}")]}, {"skip_cases": True})


def test_a_case_with_a_different_result_fails(tmp_path):
    work = tmp_path / "conformance"
    shutil.copytree(CONF, work, ignore=shutil.ignore_patterns("level2", "level3", "level3c", "use_gate"))
    exp = json.load(open(work / "expected.json", encoding="utf-8"))
    for e in exp["fixtures"]:
        if e.get("check") == "P1-DP-02":
            e["expect_fail"] = []  # a wrong expectation: the broken copy does fail P1-DP-02
    (work / "expected.json").write_text(json.dumps(exp), encoding="utf-8")
    rep = run_tool(qualify, {"conformance": _files(work)}, {})
    assert rep["verdict"]["status"] == "fail"
    bad = [r for r in next(s for s in rep["sections"] if s["key"] == "cases")["rows"] if r[-1] != "as expected"]
    assert [r[1] for r in bad] == ["P1-DP-02"]
    with pytest.raises(ToolProblem):
        run_tool(qualify, {"conformance": [("../evil/expected.json", b"{}")]}, {})


def test_cli_writes_report_and_manifest_once(tmp_path, capsys):
    out = tmp_path / "kit"
    args = ["qualify", "--skip-cases", "--site", "Fictional Pharma", "--json", str(tmp_path / "r.json"),
            "--html", str(tmp_path / "r.html"), "--save-to", str(out)]
    assert cli.main(args) == 1  # warn: cases skipped
    assert (out / "lusmid_installation_manifest.json").exists()
    assert json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))["tool"] == "qualify"
    assert cli.main(args) == 3  # will not replace the manifest
    m = out / "lusmid_installation_manifest.json"
    assert cli.main(["qualify", "--skip-cases", "--expected", str(m), "--quiet"]) == 1
    assert "WARN" in capsys.readouterr().out
