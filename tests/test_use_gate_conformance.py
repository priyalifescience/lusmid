"""The use gate cases of conformance/use_gate/cases.json (6.17): each closes the gate for the reason it names."""
import json
import os
import shutil

import pytest

from lusmid import use_gate
from lusmid.build import build
from lusmid.cli import validate

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "conformance", "use_gate")
with open(os.path.join(HERE, "cases.json"), encoding="utf-8") as fh:
    SUITE = json.load(fh)


def _walk(doc, pointer):
    *parents, last = pointer.lstrip("/").split("/")
    for k in parents:
        doc = doc[int(k)] if isinstance(doc, list) else doc[k]
    return doc, last


def apply(root, change):
    p = os.path.join(root, *change["file"].split("/"))
    with open(p, encoding="utf-8") as f:
        doc = json.load(f)
    if "list" in change:
        parent, last = _walk(doc, change["list"])
        entry = next(e for e in parent[last] if e["rule"] == change["rule"])
        if change.get("remove"):
            parent[last].remove(entry)
        else:
            entry.update(change["set"])
    else:
        parent, last = _walk(doc, change["path"])
        if change.get("remove"):
            del parent[last]
        elif last == "-":
            parent.append(change["value"])
        else:
            parent[last] = change["value"]
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, indent=2)


@pytest.mark.parametrize("case", SUITE["cases"], ids=[c["id"] for c in SUITE["cases"]])
def test_case(tmp_path, case):
    root, want = str(tmp_path / "pkg"), case["expect"]
    shutil.copytree(os.path.join(HERE, SUITE["base"]), root)
    for c in case["changes"]:
        apply(root, c)
    if case["changes"]:
        build(root, strict=False)
    rep, _ = validate(root, level=case.get("options", {}).get("level"), quiet=True,
                      qms_index=os.path.join(HERE, SUITE["qms_index"]))
    g = rep["use_gate"]
    assert g["status"] == want["status"], g["reasons"]
    assert want["exit_code"] == (0 if g["status"] == use_gate.OPEN else use_gate.EXIT_USE_GATE)
    if "gate" in want:
        assert [r for r in g["reasons"] if r["gate"] == want["gate"] and r["kind"] == want["kind"]
                and want["text"] in r["message"]], g["reasons"]


def test_every_gate_has_a_case():
    assert {c["expect"].get("gate") for c in SUITE["cases"]} >= {f"UG-{n}" for n in range(1, 8)}
