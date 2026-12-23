"""lusmid exchange: partner exchange package (make a manifest, verify received files against it).

All data below is made up: fictional sponsor, CDMO, deviations and test results.
"""
import csv
import hashlib
import io
import json
import os

import pytest

from lusmid import cli
from lusmid.tools import base, exchange as ex
from lusmid.tools.base import ToolProblem, render_html, run_tool


def _csv(rows):
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\r\n").writerows(rows)
    return buf.getvalue().encode("utf-8")


DEVIATIONS = [["Deviation ID", "Site", "Title", "Opened", "Status"],
              ["DEV-1001", "Plant A", "Temperature excursion in cold room 2", "2026-11-03", "Closed"],
              ["DEV-1002", "Plant A", "Label reconciliation gap", "2026-11-09", "Open"],
              ["DEV-1001", "Plant B", "Filter integrity test repeat", "2026-11-12", "Open"]]
RESULTS = [["Batch", "Test", "Result", "Unit"],
           ["B2611-01", "Assay", "99.1", "%"],
           ["B2611-01", "Water", "0.4", "%"]]


def _files():
    return [("deviations/devs_2026-11.csv", _csv(DEVIATIONS)),
            ("coa/results_B2611-01.csv", _csv(RESULTS)),
            ("coa/CoA_B2611-01.pdf", b"%PDF-1.4 fictional certificate of analysis\n")]


def _make(files=None, **opts):
    o = {"sender": "Sponsor A", "receiver": "CDMO B", "prepared_by": "U-1234", "record_type": "deviation"}
    o.update(opts)
    o = {k: v for k, v in o.items() if v is not None}
    return run_tool(ex, {"files": files if files is not None else _files()}, o)


def _manifest(rep):
    att = [a for a in rep["attachments"] if a["name"] == "exchange_manifest.json"]
    assert len(att) == 1
    return att[0]["text"]


def _verify(files, manifest_text, **opts):
    o = {"mode": "verify"}
    o.update(opts)
    return run_tool(ex, {"files": files, "manifest": [("exchange_manifest.json", manifest_text.encode("utf-8"))]}, o)


def _sec(rep, key):
    return next((s for s in rep["sections"] if s["key"] == key), None)


def test_make_then_verify_round_trip_passes():
    rep = _make()
    assert rep["verdict"]["status"] == "pass", rep["verdict"]
    m = json.loads(_manifest(rep))
    assert m["format"] == "lusmid-exchange/0.1"
    assert (m["sender"], m["receiver"], m["prepared_by"], m["record_type"]) == ("Sponsor A", "CDMO B", "U-1234", "deviation")
    assert m["tool"].startswith("lusmid ")
    assert [f["path"] for f in m["files"]] == sorted(p for p, _ in _files())
    pdf = next(f for f in m["files"] if f["path"].endswith(".pdf"))
    assert "table" not in pdf and pdf["sha256"] == hashlib.sha256(_files()[2][1]).hexdigest()
    assert m["manifest_sha256"] == ex.fingerprint(m)
    canon = json.dumps({k: v for k, v in m.items() if k != "manifest_sha256"}, sort_keys=True, ensure_ascii=False,
                       separators=(",", ":")).encode("utf-8")
    assert m["manifest_sha256"] == hashlib.sha256(canon).hexdigest()
    assert m["created_at"].endswith("+00:00") and "." not in m["created_at"]
    v = _verify(_files(), _manifest(rep))
    assert v["verdict"]["status"] == "pass"
    assert v["verdict"]["text"] == "All 3 files match the manifest."
    assert base.exit_code(v) == 0


def test_table_shape_recorded():
    m = json.loads(_manifest(_make()))
    devs = next(f for f in m["files"] if f["path"] == "deviations/devs_2026-11.csv")
    assert devs["table"] == {"columns": DEVIATIONS[0], "rows": 3, "key_unique": None}
    tiles = {t["label"]: t["value"] for t in _make()["tiles"]}
    assert tiles["Files"] == "3" and tiles["Tables"] == "2" and tiles["Table rows"] == "5"


def test_changed_byte_fails():
    m = _manifest(_make())
    files = _files()
    pdf = bytearray(files[2][1])
    pdf[5] ^= 1
    files[2] = (files[2][0], bytes(pdf))
    v = _verify(files, m)
    assert v["verdict"]["status"] == "fail"
    assert any("coa/CoA_B2611-01.pdf has changed" in p and "sha256 differs" in p for p in _sec(v, "problems")["items"])
    assert base.exit_code(v) == 1


def test_changed_table_reports_rows_and_columns():
    m = _manifest(_make())
    files = _files()
    files[1] = (files[1][0], _csv([RESULTS[0][:3]] + [r[:3] for r in RESULTS[1:]] + [["B2611-01", "pH", "6.8"]]))
    v = _verify(files, m)
    assert v["verdict"]["status"] == "fail"
    detail = next(r for r in _sec(v, "files")["rows"] if r[0] == "coa/results_B2611-01.csv")[3]
    assert "3 rows, manifest 2" in detail and "missing: Unit" in detail


def test_missing_file_fails():
    m = _manifest(_make())
    v = _verify(_files()[:2], m)
    assert v["verdict"]["status"] == "fail"
    assert any("not received" in p for p in _sec(v, "problems")["items"])
    assert {t["label"]: t["value"] for t in v["tiles"]}["Missing"] == "1"


def test_extra_file_warns():
    m = _manifest(_make())
    v = _verify(_files() + [("notes/readme.txt", b"extra")], m)
    assert v["verdict"]["status"] == "warn"
    assert "All 3 files match" in v["verdict"]["text"]
    assert any("not listed in the manifest" in w for w in _sec(v, "warnings")["items"])


def test_tampered_manifest_field_fails():
    m = json.loads(_manifest(_make()))
    m["receiver"] = "CDMO C"
    v = _verify(_files(), json.dumps(m))
    assert v["verdict"]["status"] == "fail"
    assert "changed after it was made" in v["verdict"]["text"]
    # tampered file entry too
    m = json.loads(_manifest(_make()))
    m["files"][0]["size"] += 1
    assert _verify(_files(), json.dumps(m))["verdict"]["status"] == "fail"
    # no fingerprint at all
    m = json.loads(_manifest(_make()))
    del m["manifest_sha256"]
    assert _verify(_files(), json.dumps(m))["verdict"]["status"] == "fail"


def test_expected_fingerprint_checks_the_manifest_itself():
    text = _manifest(_make())
    fp = json.loads(text)["manifest_sha256"]
    assert _verify(_files(), text, fingerprint=fp.upper())["verdict"]["status"] == "pass"
    other = _manifest(_make(sender="Someone else"))  # a whole new, self-consistent manifest
    v = _verify(_files(), other, fingerprint=fp)
    assert v["verdict"]["status"] == "fail" and "not the one the sender recorded" in v["verdict"]["text"]


def test_bad_manifest_files_fail():
    assert _verify(_files(), "not json")["verdict"]["status"] == "fail"
    assert _verify(_files(), json.dumps({"format": "other"}))["verdict"]["status"] == "fail"
    assert "not known" in _verify(_files(), json.dumps({"format": "lusmid-exchange/9.0"}))["verdict"]["text"]
    m = json.loads(_manifest(_make()))
    m["files"][0]["path"] = "../escape.csv"
    m["manifest_sha256"] = ex.fingerprint(m)
    assert _verify(_files(), json.dumps(m))["verdict"]["status"] == "fail"


def test_other_top_folder_and_loose_files_fall_back():
    m = _manifest(_make())
    wrapped = [("received_2026-12-23/" + p, d) for p, d in _files()]
    v = _verify(wrapped, m)
    assert v["verdict"]["status"] == "pass"
    assert any("different top folder" in n for n in v["notes"])
    loose = [(p.rsplit("/", 1)[-1], d) for p, d in _files()]
    v = _verify(loose, m)
    assert v["verdict"]["status"] == "pass"
    assert any("by file name only" in n for n in v["notes"])


def test_loose_files_with_ambiguous_names_do_not_match():
    files = [("site_a/results.csv", _csv(RESULTS)), ("site_b/results.csv", _csv(RESULTS[:2]))]
    m = _manifest(_make(files))
    v = _verify([("results.csv", _csv(RESULTS))], m)
    assert v["verdict"]["status"] == "fail"


def test_composite_key_unique_passes():
    rep = _make(key="Deviation ID, Site")
    assert rep["verdict"]["status"] == "pass", rep["verdict"]
    m = json.loads(_manifest(rep))
    assert m["key"] == ["Deviation ID", "Site"]
    devs = next(f for f in m["files"] if f["path"].startswith("deviations/"))
    assert devs["table"]["key_unique"] is True
    res = next(f for f in m["files"] if f["path"].startswith("coa/results"))
    assert res["table"]["key_unique"] is None  # no key columns there
    assert _sec(rep, "composite_key_check")["status"] == "pass"
    assert _verify(_files(), _manifest(rep))["verdict"]["status"] == "pass"


def test_composite_key_duplicates_warn_and_are_listed():
    dup = DEVIATIONS + [["DEV-1002", "Plant A", "Label reconciliation gap (copy)", "2026-11-10", "Open"]]
    files = [("devs.csv", _csv(dup))]
    rep = _make(files, key="Deviation ID,Site")
    assert rep["verdict"]["status"] == "warn"
    assert json.loads(_manifest(rep))["files"][0]["table"]["key_unique"] is False
    row = _sec(rep, "composite_key_check")["rows"][0]
    assert row[1] == "1 duplicated value(s)" and "DEV-1002 + Plant A (2)" in row[2]
    v = _verify(files, _manifest(rep))
    assert v["verdict"]["status"] == "warn"  # files match, duplicates still shown


def test_key_columns_not_found_warns():
    rep = _make(key="Complaint ID")
    assert rep["verdict"]["status"] == "warn"
    assert any("No table file has all the key columns" in w for w in _sec(rep, "warnings")["items"])


def test_personal_data_columns_info_note():
    rows = [["Complaint ID", "Patient initials", "Reporter email", "Date of birth", "Product name"],
            ["C-1", "AB", "x@example.org", "1970-01-01", "Product X"]]
    rep = _make([("complaints.csv", _csv(rows))])
    assert rep["verdict"]["status"] == "pass"  # info only
    s = _sec(rep, "columns_that_may_hold_personal_data")
    assert s["status"] == "info"
    assert "Patient initials" in s["items"][0] and "Reporter email" in s["items"][0] and "Date of birth" in s["items"][0]
    assert "Product name" not in s["items"][0]


def test_missing_header_fields_and_empty_file_warn():
    rep = run_tool(ex, {"files": [("a.csv", _csv(RESULTS)), ("empty.txt", b"")]}, {})
    assert rep["verdict"]["status"] == "warn"
    w = " ".join(_sec(rep, "warnings")["items"])
    assert "empty.txt is empty" in w and "Sender is not filled in" in w and "Prepared by is not filled in" in w
    assert len(rep["attachments"]) == 1


@pytest.mark.parametrize("bad", ["/etc/data.csv", "C:/data/x.csv", "../x.csv", "a/../b.csv", "a//b.csv"])
def test_unsafe_paths_refused(bad):
    rep = _make([(bad, b"x"), ("ok.txt", b"y")])
    assert rep["verdict"]["status"] == "fail"
    assert rep["attachments"] == []
    assert _sec(rep, "paths_that_cannot_go_in_a_manifest")["rows"][0][0] == bad.replace("\\", "/")


def test_duplicate_paths_refused():
    rep = _make([("a.txt", b"1"), ("a.txt", b"2")])
    assert rep["verdict"]["status"] == "fail" and rep["attachments"] == []


def test_manifest_deterministic_apart_from_created_at():
    def strip(text):
        m = json.loads(text)
        m.pop("created_at")
        m.pop("manifest_sha256")
        return m
    a = _manifest(_make(key="Deviation ID, Site"))
    b = _manifest(_make(files=list(reversed(_files())), key="Deviation ID, Site"))
    assert strip(a) == strip(b)
    ma, mb = json.loads(a), json.loads(b)
    mb["created_at"] = ma["created_at"]
    assert ex.fingerprint(ma) == ex.fingerprint(mb)


def test_old_manifest_in_folder_is_left_out_of_make_and_ignored_in_verify():
    text = _manifest(_make())
    rep = _make(_files() + [("exchange_manifest.json", text.encode("utf-8"))])
    assert len(json.loads(_manifest(rep))["files"]) == 3
    v = _verify(_files() + [("exchange_manifest.json", text.encode("utf-8"))], text)
    assert v["verdict"]["status"] == "pass"


def test_mode_and_input_mismatch_are_usage_problems():
    with pytest.raises(ToolProblem):
        run_tool(ex, {"files": _files()}, {"mode": "verify"})
    with pytest.raises(ToolProblem):
        run_tool(ex, {"files": _files(), "manifest": [("m.json", b"{}")]}, {})


def test_html_has_sign_off_block():
    html = render_html(_make())
    assert "Review and sign-off" in html and "Manifest fingerprint (manifest_sha256)" in html
    html = render_html(_verify(_files(), _manifest(_make())))
    assert "Review and sign-off" in html and "All 3 files match the manifest." in html


def _write_folder(root):
    for p, d in _files():
        full = os.path.join(root, *p.split("/"))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as f:
            f.write(d)


def test_cli_make_and_verify(tmp_path, capsys):
    folder = tmp_path / "outgoing"
    _write_folder(str(folder))
    save = tmp_path / "made"
    out = tmp_path / "report.json"
    code = cli.main(["exchange", "--files", str(folder), "--sender", "Sponsor A", "--receiver", "CDMO B",
                     "--prepared-by", "U-1234", "--key", "Deviation ID, Site", "--save-to", str(save),
                     "--json", str(out)])
    assert code == 0
    mpath = save / "exchange_manifest.json"
    assert mpath.exists()
    m = json.loads(mpath.read_text(encoding="utf-8"))
    assert [f["path"] for f in m["files"]] == sorted(p for p, _ in _files())
    rep = json.loads(out.read_text(encoding="utf-8"))
    assert rep["tool"] == "exchange" and rep["verdict"]["status"] == "pass"
    capsys.readouterr()

    assert cli.main(["exchange", "--mode", "verify", "--files", str(folder), "--manifest", str(mpath)]) == 0
    assert "All 3 files match the manifest." in capsys.readouterr().out
    with open(folder / "coa" / "CoA_B2611-01.pdf", "ab") as f:
        f.write(b"x")
    assert cli.main(["exchange", "--mode", "verify", "--files", str(folder), "--manifest", str(mpath)]) == 1
    assert cli.main(["exchange", "--mode", "verify", "--files", str(folder)]) == 3
    assert "needs the exchange manifest" in capsys.readouterr().err


def test_cli_make_without_save_to_says_how(tmp_path, capsys):
    folder = tmp_path / "outgoing"
    _write_folder(str(folder))
    assert cli.main(["exchange", "--files", str(folder), "--sender", "S", "--receiver", "R", "--prepared-by", "U"]) == 0
    assert "--save-to" in capsys.readouterr().err


def test_web_spec_lists_the_tool():
    spec = json.loads(base.web_spec())
    t = next(s for s in spec if s["command"] == "exchange")
    assert t["title"] == "Partner exchange package"
    assert {o["id"] for o in t["options"]} >= {"mode", "sender", "receiver", "agreement", "purpose", "prepared_by",
                                               "record_type", "key"}
    res = json.loads(base.web_run("exchange", {"files": _files()}, {"sender": "S", "receiver": "R",
                                                                     "prepared_by": "U"}))
    assert res["ok"] and res["report"]["attachments"][0]["name"] == "exchange_manifest.json"
