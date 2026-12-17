import json
import os

import pytest

from lusmid.canonical import canonical_bytes, sha256_bytes
from lusmid.cli import main, validate
from lusmid.report import DISCLAIMER


def test_canonical_orders_keys_and_keeps_unicode():
    assert canonical_bytes({"b": 1, "a": [True, None, "é"]}) == '{"a":[true,null,"é"],"b":1}'.encode()


def test_canonical_numbers_follow_rfc8785():
    # RFC 8785 appendix B examples (ECMAScript number printing)
    cases = {0.5: "0.5", 1e21: "1e+21", 1e-7: "1e-7", 1e20: "100000000000000000000", 0.000001: "0.000001",
             -0.0: "0", 5e-324: "5e-324", 1.7976931348623157e308: "1.7976931348623157e+308",
             333333333.3333333: "333333333.3333333", 9007199254740992.0: "9007199254740992"}
    for x, want in cases.items():
        assert canonical_bytes({"x": x}) == ('{"x":' + want + '}').encode(), x
    with pytest.raises(ValueError):
        canonical_bytes({"x": float("nan")})

def test_disclaimer_is_word_for_word():
    assert DISCLAIMER.startswith("This report is a self-check produced by software.")
    assert DISCLAIMER.endswith("for every decision based on them.")


def test_missing_folder_is_usage_error(tmp_path):
    assert main(["validate", str(tmp_path / "nope"), "--no-report", "--quiet"]) == 3


def test_missing_descriptor_is_parse_error(tmp_path):
    assert main(["validate", str(tmp_path), "--no-report", "--quiet"]) == 3


def test_bad_json_is_parse_error(tmp_path):
    (tmp_path / "datapackage.json").write_text("{not json", encoding="utf-8")
    rep, code = validate(str(tmp_path), quiet=True)
    assert code == 3 and "not valid" in rep["descriptor_error"]


def test_report_file_and_hash(tmp_path):
    (tmp_path / "datapackage.json").write_text("{}", encoding="utf-8")
    out = tmp_path / "reports"
    rep, _ = validate(str(tmp_path), out=str(out), quiet=True)
    data = (out / "conformance_report.json").read_bytes()
    side = (out / "conformance_report.json.sha256").read_text().split()[0]
    assert side == sha256_bytes(data)
    loaded = json.loads(data)
    rh = loaded.pop("report_sha256")
    assert rh == sha256_bytes(canonical_bytes(loaded))
    assert loaded["disclaimer"] == DISCLAIMER


def test_level_2_not_implemented_yet(tmp_path):
    assert main(["validate", str(tmp_path), "--level", "2", "--no-report", "--quiet"]) == 3
