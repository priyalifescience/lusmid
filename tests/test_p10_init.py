"""P10: `lusmid init`, templates, and the init -> validate -> fill -> build -> validate path. FICTIONAL data only."""
import json
import os
import subprocess
import sys

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from lusmid.cli import main, validate
from lusmid.init import init, infer_text_column

PLAIN_CSV = (
    "batch_id,line_no,start_date,yield_pct,tablets,passed,operator_note\r\n"
    "FX-0001,0007,2027-01-04,97.5,120000,true,started late\r\n"
    "FX-0002,0007,2027-01-05,96.1,118500,true,\r\n"
    "FX-0003,0012,2027-01-06,91.0,110200,false,filter changed\r\n"
)


def plain(tmp_path, text=PLAIN_CSV, name="fictional_batches.csv"):
    p = tmp_path / "src" / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(text.encode())
    return p


def by_id(rep):
    return {c["id"]: c for c in rep["checks"]}


def test_inference_100_percent_rule():
    f, notes = infer_text_column("yield_pct", ["97.5", "96.1", "97%"] + ["90.0"] * 20)
    assert f["type"] == "string" and "'97%'" in notes[0] and "100%-parse" in notes[0]
    f, _ = infer_text_column("line_no", ["0007", "0012"])
    assert f["type"] == "string"  # identifiers stay strings (R7-09)
    f, _ = infer_text_column("passed", ["true", "false"])
    assert f["type"] == "boolean" and f["trueValues"] == ["true"]
    f, notes = infer_text_column("taken", ["2027-01-04 08:00", "2027-01-05 09:30"])
    assert f["type"] == "string" and "R7-04a" in notes[0]
    f, notes = infer_text_column("result", ["1.2", "N/A", "1.4"])
    assert f["type"] == "number" and "N/A" in notes[0]
    f, notes = infer_text_column("result", ["1.2", "3"])
    assert f["type"] == "number" and not notes  # integer fails on 1.2, number parses all: no near-miss note


def test_init_writes_draft_and_copies_data_unchanged(tmp_path):
    src = plain(tmp_path)
    out, notes = init(str(src), str(tmp_path / "pkg"))
    assert (tmp_path / "pkg" / "data" / "fictional_batches.csv").read_bytes() == src.read_bytes()
    d = json.loads((tmp_path / "pkg" / "datapackage.json").read_text(encoding="utf-8"))
    types = {f["name"]: f["type"] for f in d["resources"][0]["schema"]["fields"]}
    assert types == {"batch_id": "string", "line_no": "string", "start_date": "date", "yield_pct": "number",
                     "tablets": "integer", "passed": "boolean", "operator_note": "string"}
    assert d["resources"][0]["schema"]["primaryKey"] == ["batch_id"]
    assert d["resources"][0]["hash"].startswith("sha256:")
    assert any("primaryKey guessed" in n for n in notes)


def test_init_refuses_to_overwrite(tmp_path):
    src = plain(tmp_path)
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "x.txt").write_text("keep")
    assert main(["init", str(src), "--out", str(tmp_path / "pkg")]) != 0
    assert (tmp_path / "pkg" / "x.txt").read_text() == "keep"


def test_init_then_validate_lists_what_a_person_fills(tmp_path):
    out, _ = init(str(plain(tmp_path)), str(tmp_path / "pkg"))
    rep, code = validate(out, quiet=True)
    c = by_id(rep)
    assert code != 0
    text = json.dumps(rep)
    expected = {
        "P1-DP-01": ["record_class", "licences"],
        "P1-DP-03": ["has no description"],
        "P1-UNIT-01": ["yield_pct", "tablets"],
        "P1-CARD-01": ["Motivation", "Not for", "lusmid_author_role"],
        "P1-CRS-01": ["lusmid build"],
    }
    for cid, words in expected.items():
        assert c[cid]["status"] == "fail", (cid, c[cid])
        for w in words:
            assert w in json.dumps(c[cid]), (cid, w)


def fill(out):
    """What a person writes after init (fictional values)."""
    p = os.path.join(out, "datapackage.json")
    d = json.load(open(p, encoding="utf-8"))
    d.update(title="Fictional tablet batches (init test)",
             description="Fictional batches used to test lusmid init. Synthetic; no real site.",
             homepage="https://example.org/lusmid-tests/init",
             contributors=[{"title": "LUSMID test suite (fictional publisher)", "roles": ["creator"]}])
    d["lusmid"].update(record_class="research", access="public", personal_data="none",
                       licences=[{"name": "CC-BY-4.0"}], synthetic_example=True)
    desc = {"batch_id": "Batch identifier", "line_no": "Packing line number as printed",
            "start_date": "Batch start date", "yield_pct": "Batch yield", "tablets": "Tablets made",
            "passed": "Batch passed release testing", "operator_note": "Operator remark"}
    for f in d["resources"][0]["schema"]["fields"]:
        f["description"] = desc[f["name"]]
    units = {"yield_pct": "%", "tablets": "{count}"}
    for f in d["resources"][0]["schema"]["fields"]:
        if f["name"] in units:
            f["lusmid:unit"] = units[f["name"]]
    json.dump(d, open(p, "w", encoding="utf-8"), indent=2)
    rp = os.path.join(out, "README.md")
    t = open(rp, encoding="utf-8").read()
    t = t.replace('lusmid_author_role: ""', "lusmid_author_role: data_owner")
    t = t.replace('lusmid_reviewer_role: ""', "lusmid_reviewer_role: qa_reviewer")
    t = t.replace('lusmid_review_date: ""', "lusmid_review_date: 2027-01-12")
    t = t.replace('pretty_name: ""', 'pretty_name: "Fictional tablet batches (init test)"')
    t = t.replace('license: ""', "license: cc-by-4.0")
    text = {"Motivation": "Test input for lusmid init.",
            "Composition": "One row is one fictional batch. No personal data.",
            "Collection": "Typed by hand for the test.",
            "Preprocessing/cleaning/labelling": "None.",
            "Distribution": "Public test data, CC BY 4.0.",
            "Maintenance": "Kept with the test suite."}
    for sec, body in text.items():
        t = t.replace(f"## {sec}\n\n", f"## {sec}\n\n{body}\n\n", 1)
    t = t.replace("## Uses\n\n", "## Uses\n\nSoftware tests only.\n\n", 1)
    t = t.replace("### Known biases\n\n", "### Known biases\n\nThree rows; no real variation.\n\n", 1)
    t = t.replace("Not for:\n", "Not for:\n- any real batch decision\n", 1)
    open(rp, "w", encoding="utf-8", newline="\n").write(t)


def test_init_fill_build_validate_reaches_level_1(tmp_path):
    out, _ = init(str(plain(tmp_path)), str(tmp_path / "pkg"))
    fill(out)
    assert main(["build", out]) == 0
    rep, code = validate(out, quiet=True)
    bad = {k: v for k, v in by_id(rep).items() if v.get("level", 1) == 1 and v["status"] not in ("pass", "n/a-justified", "advisory")}
    assert code == 0 and not bad, bad


def test_init_parquet_and_folder(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    t = pa.table({"lot_id": pa.array([1, 2], pa.int64()), "assay": [99.1, 98.7],
                  "tested_at": pa.array([1798790400000000, 1798876800000000], pa.timestamp("us"))})
    pq.write_table(t, src / "assays.parquet")
    (src / "lots.csv").write_bytes(b"lot_code,site\r\nL1,S1\r\n")
    out, notes = init(str(src), str(tmp_path / "pkg"))
    d = json.loads((tmp_path / "pkg" / "datapackage.json").read_text(encoding="utf-8"))
    assert [r["path"] for r in d["resources"]] == ["data/assays.parquet", "data/lots.csv", "README.md"]
    joined = " ".join(notes)
    assert "lot_id: identifier stored as int64" in joined and "without time zone" in joined


@pytest.mark.parametrize("sep", [";", "\t", "|"])
def test_init_refuses_other_separators(tmp_path, sep):
    """Real factory files often use semicolons: init says so and leaves no draft behind."""
    src = tmp_path / "lots.csv"
    src.write_bytes(sep.join(("lot", "assay")).encode() + b"\r\n" + sep.join(("L1", "99.1")).encode() + b"\r\n")
    with pytest.raises(ValueError, match="save it as comma-separated CSV"):
        init(str(src), str(tmp_path / "pkg"))
    assert not (tmp_path / "pkg").exists()


def test_init_keeps_a_real_one_column_file(tmp_path):
    (tmp_path / "lots.csv").write_bytes(b"lot\r\nL1\r\nL2\r\n")
    assert init(str(tmp_path / "lots.csv"), str(tmp_path / "pkg"))[0]


def test_templates_are_generated_and_current():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    r = subprocess.run([sys.executable, os.path.join(root, "scripts", "make_templates.py"), "--check"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    t = open(os.path.join(root, "templates", "README.template.md"), encoding="utf-8").read()
    for h in ("## Motivation", "## Uses", "### Known biases", "Not for:"):
        assert h in t
