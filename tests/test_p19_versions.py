"""P19: P1-VER-01 (R14-05, R14-06, R14-03), P1-DIC-01 (R5-31) and `lusmid diff` (R6-17). FICTIONAL data only."""
import json
import os

import pytest

from helpers_l2 import make_gmp, make_public
from lusmid import versions
from lusmid.cli import main, validate
from lusmid.hashing import DICTIONARY_COLUMNS

LATER = "2026-12-10T09:00:00+00:00"


def edited(maker, folder, fn):
    """A cached copy of a good package, then `fn(built)` edits files on disk (same effect as after=, faster)."""
    b = maker(folder)
    fn(b)
    return b


def by_id(rep):
    return {c["id"]: c for c in rep["checks"]}


def result(b, cid, previous=None):
    rep, _ = validate(b.root, quiet=True, qms_index=b.qms_index, previous=previous)
    return by_id(rep)[cid], rep


def msgs(c):
    return " | ".join(f["message"] for f in c.get("findings", []))


def newer(version, change=None):
    """mutate(): a later frozen version of the public package with dataset_version `version` and one change."""
    def m(d):
        d.desc["lusmid"]["created_at"] = LATER
        d.desc["lusmid"]["dataset_version"] = version
        if change:
            change(d)
    return m


def fields(d, table=0):
    return d.desc["resources"][table]["schema"]["fields"]


@pytest.fixture
def v1(tmp_path):
    return make_public(tmp_path / "v1")


# ---- good packages ------------------------------------------------------------------------------------------

@pytest.mark.parametrize("maker", [make_public, make_gmp])
@pytest.mark.parametrize("cid", ["P1-VER-01", "P1-DIC-01"])
def test_good_packages_pass(tmp_path, maker, cid):
    b = maker(tmp_path / "p")
    c, rep = result(b, cid)
    assert c["status"] == "pass" and not c.get("findings"), c
    if cid == "P1-VER-01":  # first version: nothing to compare, and the report says so
        assert any("P1-VER-01" in n and "nothing was compared" in n for n in rep["level_notes"])


def test_data_refresh_with_build_metadata_passes(tmp_path, v1):
    b = make_public(tmp_path / "v2", mutate=newer("1.0.0+data.2026-12-10"))
    c, _ = result(b, "P1-VER-01", v1.root)
    assert c["status"] == "pass" and not c.get("findings"), c


def test_gmp_previous_version_passes(tmp_path):
    a = make_gmp(tmp_path / "g1")
    b = make_gmp(tmp_path / "g2", mutate=lambda d: (d.desc["lusmid"].__setitem__("created_at", LATER),
                                                      d.desc["lusmid"].__setitem__("dataset_version", "1.0.1")))
    c, _ = result(b, "P1-VER-01", a.root)
    assert c["status"] == "pass" and not c.get("findings"), c


# ---- P1-VER-01: MAJOR changes (R14-05) ----------------------------------------------------------------------

MAJOR = [
    ("field removed", lambda d: fields(d).pop(4), "value_eur_million removed or renamed"),
    ("field renamed", lambda d: fields(d)[4].__setitem__("name", "value_meur"), "renamed to exports.value_meur"),
    ("incompatible retype", lambda d: fields(d)[3].__setitem__("type", "integer"),
     "value_eur_thousand type changed from number to integer (incompatible)"),
    ("key changed", lambda d: d.desc["resources"][0]["schema"].__setitem__("primaryKey", ["row_id", "period"]),
     "primary key of table exports changed"),
    ("table renamed", lambda d: d.desc["resources"][0].__setitem__("name", "exports_monthly"),
     "table exports removed or renamed"),
    ("field inserted", lambda d: fields(d).insert(1, {"name": "region", "type": "string", "description": "Region",
                                                      "lusmid:origin": "raw"}), "inserted before existing fields"),
    ("fields reordered", lambda d: fields(d).insert(0, fields(d).pop(1)), "reordered"),
]


@pytest.mark.parametrize("label,change,text", MAJOR, ids=[m[0] for m in MAJOR])
def test_major_change_without_major_increase_fails(tmp_path, v1, label, change, text):
    b = make_public(tmp_path / "v2", mutate=newer("1.1.0+data.2026-12-10", change))
    c, _ = result(b, "P1-VER-01", v1.root)
    assert c["status"] == "fail" and text in msgs(c) and "R14-05" in msgs(c), c


@pytest.mark.parametrize("label,change,text", MAJOR[:3], ids=[m[0] for m in MAJOR[:3]])
def test_major_change_with_major_increase_passes(tmp_path, v1, label, change, text):
    b = make_public(tmp_path / "v2", mutate=newer("2.0.0+data.2026-12-10", change))
    c, _ = result(b, "P1-VER-01", v1.root)
    assert c["status"] == "pass", c


# ---- MINOR changes, R14-06, version step ------------------------------------------------------------------

def _trailing(d):
    fields(d).append({"name": "note", "type": "string", "description": "Free note", "lusmid:origin": "raw"})


def test_trailing_field_needs_minor_increase(tmp_path, v1):
    b = make_public(tmp_path / "v2", mutate=newer("1.0.1+data.2026-12-10", _trailing))
    c, _ = result(b, "P1-VER-01", v1.root)
    assert c["status"] == "warn" and "trailing field exports.note added" in msgs(c) and "MINOR" in msgs(c), c
    b = make_public(tmp_path / "v3", mutate=newer("1.1.0+data.2026-12-10", _trailing))
    c, _ = result(b, "P1-VER-01", v1.root)
    assert c["status"] == "pass", c


def test_compatible_type_tightening_is_minor(tmp_path):
    def as_string(d):
        fields(d)[3]["type"] = "string"
    old = make_public(tmp_path / "v1", mutate=as_string)
    b = make_public(tmp_path / "v2", mutate=newer("1.0.0+data.2026-12-10"))
    c, _ = result(b, "P1-VER-01", old.root)
    assert c["status"] == "warn" and "type tightened from string to number" in msgs(c), c
    b = make_public(tmp_path / "v3", mutate=newer("1.1.0"))
    c, _ = result(b, "P1-VER-01", old.root)
    assert c["status"] == "pass", c


def test_same_version_different_content_fails_r14_06(tmp_path, v1):
    b = make_public(tmp_path / "v2", mutate=newer("1.0.0+data.2026-12-08",
                                                  lambda d: d.desc.__setitem__("description", "Changed text.")))
    c, _ = result(b, "P1-VER-01", v1.root)
    assert c["status"] == "fail" and "R14-06" in msgs(c), c


def test_version_going_down_fails(tmp_path, v1):
    b = make_public(tmp_path / "v2", mutate=newer("0.9.0"))
    c, _ = result(b, "P1-VER-01", v1.root)
    assert c["status"] == "fail" and "goes down" in msgs(c) and "R14-05" in msgs(c), c


def test_version_not_semver_fails(tmp_path, v1):
    b = make_public(tmp_path / "v2", mutate=newer("v2"))
    c, _ = result(b, "P1-VER-01", v1.root)
    assert c["status"] == "fail" and "not SemVer" in msgs(c), c


def test_unit_change_warns_for_review(tmp_path, v1):
    b = make_public(tmp_path / "v2", mutate=newer("1.0.1", lambda d: fields(d)[3].__setitem__("lusmid:unit", "EUR")))
    c, _ = result(b, "P1-VER-01", v1.root)
    assert c["status"] == "warn" and "unit of field exports.value_eur_thousand changed" in msgs(c), c


def test_ads1_alias_is_not_a_change(tmp_path):
    """R14-03 / R5-10: x_unit in the previous version equals lusmid:unit in the new one."""
    def alias(d):
        f = fields(d)[3]
        f["x_unit"] = f.pop("lusmid:unit")
    old = make_public(tmp_path / "v1", mutate=alias)
    b = make_public(tmp_path / "v2", mutate=newer("1.0.1"))
    c, _ = result(b, "P1-VER-01", old.root)
    assert c["status"] == "pass", c


# ---- previous version: discovery and not-run paths -----------------------------------------------------------

def test_previous_found_next_to_the_package(tmp_path, v1):
    b = make_public(tmp_path / "v2", mutate=newer("1.0.1", lambda d: fields(d).pop(4)))
    c, rep = result(b, "P1-VER-01")  # no --previous: v1 sits next to v2 with the same name, earlier created_at
    assert c["status"] == "fail" and "removed or renamed" in msgs(c)
    assert any("found next to the package (folder in options.previous_found.used" in n for n in rep["level_notes"])
    assert rep["options"]["previous_found"]["used"] == "v1"  # CC-02: the folder name is in the options only


def test_other_packages_next_to_it_are_not_previous_versions(tmp_path):
    make_gmp(tmp_path / "other")  # a different package name
    b = make_public(tmp_path / "v2", mutate=newer("1.0.1", lambda d: fields(d).pop(4)))
    c, _ = result(b, "P1-VER-01")
    assert c["status"] == "pass"


def test_previous_not_frozen_is_not_run(tmp_path):
    old = make_public(tmp_path / "v1", mutate=lambda d: d.desc["lusmid"].__setitem__("frozen", False))
    b = make_public(tmp_path / "v2", mutate=newer("1.0.1"))
    c, _ = result(b, "P1-VER-01", old.root)
    assert c["status"] == "not-run" and "not a frozen version" in c["reason"]


def test_changed_previous_version_is_not_run_r14_06(tmp_path):
    def tamper(b):
        with open(os.path.join(b.root, "data", "exports.csv"), "ab") as f:
            f.write(b"EXP-0009,2026-04,XA,1.0,0.0010,true\r\n")
    old = edited(make_public, tmp_path / "v1", tamper)
    b = make_public(tmp_path / "v2", mutate=newer("1.0.1"))
    c, _ = result(b, "P1-VER-01", old.root)
    assert c["status"] == "not-run" and "R14-06" in c["reason"] and "data/exports.csv" in c["reason"]


def test_previous_not_earlier_is_not_run(tmp_path, v1):
    b = make_public(tmp_path / "v2", mutate=lambda d: d.desc["lusmid"].__setitem__("dataset_version", "1.0.1"))
    c, _ = result(b, "P1-VER-01", v1.root)  # same created_at as v1
    assert c["status"] == "not-run" and "not earlier" in c["reason"]


def test_previous_not_a_package_is_not_run(tmp_path, v1):
    empty = tmp_path / "empty"
    empty.mkdir()
    c, _ = result(v1, "P1-VER-01", str(empty))
    assert c["status"] == "not-run" and "not a readable LUSMID package" in c["reason"]


def test_previous_with_another_name_warns(tmp_path, v1):
    b = make_public(tmp_path / "v2", mutate=newer("1.0.1", lambda d: d.desc.__setitem__("name", "renamed-pkg")))
    c, _ = result(b, "P1-VER-01", v1.root)
    assert c["status"] == "warn" and "package name" in msgs(c)


# ---- version steps ------------------------------------------------------------------------------------------

@pytest.mark.parametrize("old,new,step", [
    ("1.0.0", "2.0.0", "major"), ("1.2.3", "1.3.0", "minor"), ("1.2.3", "1.2.4", "patch"),
    ("1.2.3+data.1", "1.2.3+data.2", "build"), ("1.2.3", "1.2.3", "none"), ("1.2.3", "1.2.2", "lower"),
    ("1.0.0-rc.1", "1.0.0", "pre-release"), ("1.0.0", "1.0.0-rc.1", "lower"), ("1.0", "1.0.1", "invalid"),
    ("0.9.0", "1.0.0-rc.1", "major"),
])
def test_version_step(old, new, step):
    assert versions.version_step(old, new) == step


# ---- lusmid diff (R6-17) ----------------------------------------------------------------------------------

def test_diff_output_for_change_control(tmp_path, v1, capsys):
    def change(d):
        fields(d).pop(4)
        d.docs["evidence/refs.json"]["refs"][0]["version"] = "2"
    b = make_public(tmp_path / "v2", mutate=newer("2.0.0", change))
    out = versions.diff(v1.root, b.root)
    assert json.loads(json.dumps(out)) == out  # JSON-able
    assert out == versions.diff(v1.root, b.root)  # deterministic
    assert out["schema"]["tables_changed"]["exports"]["fields_removed"] == ["value_eur_million"]
    assert out["version"] == {"from": "1.0.0+data.2026-12-08", "to": "2.0.0", "step": "major"}
    assert out["required_step"] == "major"
    assert "evidence/refs.json" in out["files"]["changed"] and "data/exports.csv" not in out["files"]["changed"]
    assert out["pointers"]["changed"][0]["fields"] == {"version": {"from": "1", "to": "2"}}
    assert out["old"]["integrity_problems"] == [] and out["new"]["package_hash"]
    assert str(tmp_path) not in json.dumps(out)  # no absolute paths in the filed record
    assert main(["diff", v1.root, b.root]) == 0
    assert json.loads(capsys.readouterr().out)["required_step"] == "major"


def test_diff_rejects_a_folder_without_descriptor(tmp_path, v1):
    (tmp_path / "x").mkdir()
    with pytest.raises(ValueError):
        versions.diff(v1.root, str(tmp_path / "x"))
    assert main(["diff", v1.root, str(tmp_path / "x")]) == 3


# ---- P1-DIC-01 (R5-31) ----------------------------------------------------------------------------------------

def _edit_dictionary(fn):
    def after(b):
        p = os.path.join(b.root, "dictionary.csv")
        with open(p, encoding="utf-8", newline="") as f:
            lines = f.read().split("\r\n")
        lines = fn(lines[:-1]) if lines[-1] == "" else fn(lines)
        with open(p, "w", encoding="utf-8", newline="") as f:
            f.write("".join(x + "\r\n" for x in lines))
    return after


def _swap(i, j):
    def fn(lines):
        lines[i], lines[j] = lines[j], lines[i]
        return lines
    return fn


def _position(lines):
    cells = lines[2].split(",")
    cells[2] = "9"
    lines[2] = ",".join(cells)
    return lines


DIC_BREAKS = [
    ("header order", _edit_dictionary(lambda ls: [ls[0].replace("table,field", "field,table")] + ls[1:]),
     "columns must be exactly"),
    ("field missing", _edit_dictionary(lambda ls: ls[:3] + ls[4:]), "is missing from dictionary.csv"),
    ("extra field", _edit_dictionary(lambda ls: ls + ["exports,ghost,7,,,string,,,,,,,,raw,,,"]),
     "not a field of the schema"),
    ("duplicate", _edit_dictionary(lambda ls: ls + [ls[1]]), "a second time"),
    ("order", _edit_dictionary(_swap(1, 2)), "not in schema order"),
    ("position", _edit_dictionary(_position), "its place in the schema"),
]


@pytest.mark.parametrize("label,after,text", DIC_BREAKS, ids=[x[0] for x in DIC_BREAKS])
def test_dictionary_breaks_fail(tmp_path, label, after, text):
    b = edited(make_public, tmp_path / "p", after)
    c, _ = result(b, "P1-DIC-01")
    assert c["status"] == "fail" and text in msgs(c) and "R5-31" in msgs(c), c


def test_dictionary_missing_fails(tmp_path):
    b = edited(make_gmp, tmp_path / "g", lambda b: os.remove(os.path.join(b.root, "dictionary.csv")))
    c, _ = result(b, "P1-DIC-01")
    assert c["status"] == "fail" and "not found" in msgs(c) and "R5-31" in msgs(c)


def test_dictionary_after_schema_edit_fails(tmp_path):
    """The schema gained a field after dictionary.csv was generated."""
    def after(b):
        p = os.path.join(b.root, "datapackage.json")
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        d["resources"][0]["schema"]["fields"].append({"name": "late", "type": "string", "lusmid:origin": "raw"})
        with open(p, "w", encoding="utf-8") as f:
            json.dump(d, f, indent=2)
    b = edited(make_public, tmp_path / "p", after)
    c, _ = result(b, "P1-DIC-01")
    assert c["status"] == "fail" and "exports.late is missing" in msgs(c)


def test_dictionary_columns_constant_matches_spec():
    assert DICTIONARY_COLUMNS == ["table", "field", "position", "title", "description", "type", "format", "unit",
                                  "currency", "constraints", "categories", "missing_meaning", "vocabulary", "origin",
                                  "alcoa_role", "subgroup", "personal"]
