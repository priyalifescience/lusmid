"""P50 input sweep, fast deterministic subset (scripts/input_sweep.py has the full sweep and its results in
build/INPUT_SWEEP_RESULTS.md). Every mutation kind is applied at every level (Levels 1, 2, 3, 3+C and `lusmid seal`)
to the good conformance packages: each kind to one seeded file, several kinds per run on distinct files, plus the
descriptor kinds one per run. Every run must end with a report and exit 0, 1 or 2 (or the R15-06 exit 3 for a
descriptor-parse error), never a traceback, an internal error in a check, or a swallowed exception. Then one
regression test per crash fixed in P50. FICTIONAL data only; a self-check robustness test, not a certification."""
import io
import json
import os
import random
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import input_sweep as sw  # noqa: E402

LEVEL_PKG = {"1": "l1_good", "2": "l2_good_gmp", "3": "l3_good_development", "3+C": "l3c_good",
             "seal": "seal_l3_good_full"}
# descriptor mutations stop most checks, so each gets its own run; spread over the levels
DESCRIPTOR_KINDS = {"1": ["json_root_list", "dp_path_odd"], "2": ["dp_missing_listed", "json_num_nan"],
                    "3": ["json_surrogate_escape", "dp_duplicate_resource"],
                    "3+C": ["json_wrong_type", "dp_listed_nonexistent"], "seal": ["json_missing_key"]}
FINE = ("ok", "descriptor_parse_exit3")


@pytest.fixture(scope="module", autouse=True)
def instrumented():
    sw.instrument()
    yield
    sw.uninstrument()


def _ids(cases, mode="rehash"):
    out = []
    for i, c in enumerate(cases):
        c = dict(c, mode=mode, case=i)
        c["id"] = f"{c['pkg']}|{c['member']}/{c['file']}|{c['kind']}|{c['variant']}|{mode}"
        out.append(c)
    return out


def _is_descriptor(c):
    return c["file"] == "datapackage.json" and c["member"] != "qms"


def subset(level):
    """(batches of non-descriptor cases covering every kind once, descriptor cases) for a level, seeded."""
    pkg = sw.PKG[LEVEL_PKG[level]]
    cases = sw.gen_cases(dict(pkg, tier="primary", specific=10 ** 6))  # every kind on every file, before the pick
    rng = random.Random(f"{sw.SEED}|pytest|{pkg['id']}")
    by_kind = {}
    for c in cases:
        if not _is_descriptor(c):
            by_kind.setdefault(c["kind"], []).append(c)
    picks = [lst[rng.randrange(len(lst))] for _, lst in sorted(by_kind.items())]
    batches = []
    for c in picks:
        for b in batches:
            if all((x["member"], x["file"]) != (c["member"], c["file"]) for x in b):
                b.append(c)
                break
        else:
            batches.append([c])
    desc = []
    for k in DESCRIPTOR_KINDS[level]:
        lst = [c for c in cases if _is_descriptor(c) and c["kind"] == k]
        desc.append(lst[rng.randrange(len(lst))])
    return [_ids(b) for b in batches], _ids(desc), by_kind


def _assert_fine(r):
    assert r["outcome"] in FINE, {k: r.get(k) for k in ("id", "outcome", "where", "exc", "msg", "loc", "error")}


@pytest.mark.parametrize("level", list(LEVEL_PKG))
def test_every_kind_at_every_level_ends_with_a_report(level):
    batches, desc, by_kind = subset(level)
    covered = {c["kind"] for b in batches for c in b} | {c["kind"] for c in desc}
    # every generic kind, and the type kinds of every file type the package has
    assert set(sw.GENERIC) - {"lf"} <= covered
    assert set(by_kind) <= covered
    for i, b in enumerate(batches):
        _assert_fine(sw.run_cases(b, via="main" if i == 0 else "validate"))
    for c in desc:
        _assert_fine(sw.run_cases([c]))
    if batches and level in ("1", "3"):  # the same mutations with every hash left as it was (raw mode)
        _assert_fine(sw.run_cases(_ids(batches[0], mode="raw")))


def test_subset_covers_every_file_type_kind():
    """Across the levels the subset reaches every JSON, CSV, Parquet and datapackage kind of the sweep."""
    kinds = set()
    for level in LEVEL_PKG:
        batches, desc, _ = subset(level)
        kinds |= {c["kind"] for b in batches for c in b} | {c["kind"] for c in desc}
    want = set(sw.GENERIC) | set(sw.JSON_ROOT) | set(sw.CSV_SIMPLE) | set(sw.PQ_SIMPLE) | set(sw.PQ_COL) \
        | set(sw.DP_KINDS) | {"json_wrong_type", "json_missing_key", "json_extra_key", "json_surrogate_escape",
                              "json_long_value", "csv_missing_column"} \
        | {"json_unicode_" + u for u in sw.UNI} | {"csv_unicode_" + u for u in sw.UNI} \
        | {"json_num_" + n for n in sw.JSON_NUM} | {"csv_num_" + n for n in sw.CSV_NUM}
    assert want - kinds == set()


def test_sweep_cases_are_deterministic():
    a = [c["id"] for c in sw.all_cases(quick=True, only={"l1_good"})]
    b = [c["id"] for c in sw.all_cases(quick=True, only={"l1_good"})]
    assert a == b and len(a) > 50


# ---- regression tests, one per crash fixed in P50 ------------------------------------------------------------------

def run(pkg, member, file, kind, variant="", mode="rehash", via="validate", **params):
    c = dict(pkg=pkg, member=member, file=file, kind=kind, variant=variant, params=params, mode=mode, case=0)
    c["id"] = f"{pkg}|{member}/{file}|{kind}|{variant}|{mode}"
    r = sw.run_cases([c], keep_report=True, via=via)
    _assert_fine(r)
    return r


def chk(r, cid):
    return next(c for c in r["report"]["checks"] if c["id"] == cid)


def msgs(c):
    return " | ".join(f["message"] for f in c.get("findings", []))


def test_console_summary_survives_text_the_console_cannot_encode():
    """P50-F1: print_summary raised UnicodeEncodeError (a traceback) on a cp1252 console or redirected stream when a
    finding quoted a combining accent, an emoji or a lone surrogate."""
    r = run("l1_good", "qms", "qms_index.csv", "csv_unicode_nfd", "col4", via="main", col=4)
    assert r["exit"] in (0, 1, 2)
    from lusmid import cli
    rep = {"specification": {"version": "x"}, "validator": {"version": "y"}, "checks": [
        {"id": "P1-X", "status": "fail", "title": "t", "findings": [
            {"severity": "E", "where": "a.csv", "message": "value 'café \U0001F600 \udc00' is wrong"}]}],
        "summary": {s: 0 for s in ("pass", "warn", "fail", "n/a-justified", "not-run")},
        "level_claimed": "1", "level_confirmed": 0}
    out = io.TextIOWrapper(io.BytesIO(), encoding="cp1252", errors="strict")
    old = sys.stdout
    sys.stdout = out
    try:
        cli.print_summary(rep)
    finally:
        sys.stdout = old
    out.flush()
    text = out.buffer.getvalue().decode("cp1252")
    assert "\\U0001f600" in text and "\\udc00" in text and "self-check, not a certification" in text


@pytest.mark.parametrize("kind, shown", [("json_num_nan", "nan"), ("json_surrogate_escape", "\\udc00")])
def test_report_is_written_when_the_qms_meta_holds_nan_or_a_lone_surrogate(kind, shown):
    """P50-F2: NaN, Infinity or a lone surrogate echoed from the QMS index export record into the report made the
    report hash (RFC 8785) or its UTF-8 file fail with a traceback. report.report_safe writes them as text."""
    r = run("l2_good_gmp", "qms", "qms_index.meta.json", kind, "exported_by", via="main", path="exported_by")
    meta = r["report"]["qms_index"]["meta"]
    assert shown in str(meta["exported_by"])


@pytest.mark.parametrize("path, kind", [("resources/1/bytes", "json_num_neginf"),
                                        ("description", "json_surrogate_escape"),
                                        ("resources/0/bytes", "json_num_huge")])
def test_descriptor_without_rfc8785_form_fails_hash_checks(path, kind):
    """P50-F3: P1-HASH-01 and P1-VIEW-01 crashed (ValueError, UnicodeEncodeError) computing the canonical hash of a
    descriptor holding -Infinity, 1e400 (Python reads it as Infinity) or a lone surrogate. Now an E finding."""
    r = run("l1_good", "pkg", "datapackage.json", kind, path, path=path)
    h = chk(r, "P1-HASH-01")
    assert h["status"] == "fail" and "no RFC 8785 canonical form" in msgs(h), h
    v = chk(r, "P1-VIEW-01")
    assert v["status"] == "fail" and "internal error" not in v.get("reason", ""), v


def test_odcs_packagehash_without_rfc8785_form_is_a_finding():
    """P50-F3 (P1-ODCS-01 part): the ODCS view check recomputed the canonical hash without a guard."""
    r = run("l2_good_gmp", "pkg", "datapackage.json", "json_num_inf", "resources/0/bytes", path="resources/0/bytes")
    o = chk(r, "P1-ODCS-01")
    assert o["status"] == "fail" and "internal error" not in o.get("reason", ""), o


def test_croissant_check_with_a_non_string_schema_field_name():
    """P50-F4: P1-CRS-01 crashed (TypeError, unhashable dict) when a Table Schema field name was an object."""
    r = run("l1_good", "pkg", "datapackage.json", "json_wrong_type", "resources/0/schema/fields/3/name=dict",
            path="resources/0/schema/fields/3/name", value={})
    c = chk(r, "P1-CRS-01")
    assert "internal error" not in c.get("reason", ""), c
    assert chk(r, "P1-DP-01")["status"] == "fail"


def test_croissant_extract_column_that_is_not_a_string():
    """P50-F5: P1-CRS-01 crashed (TypeError, float < str) when a Croissant extract.column was NaN."""
    r = run("l1_good", "pkg", "croissant.json", "json_num_nan", "recordSet/0/field/0/source/extract/column",
            path="recordSet/0/field/0/source/extract/column")
    c = chk(r, "P1-CRS-01")
    assert c["status"] == "fail" and "extract.column must be a column name" in msgs(c), c


def test_dictionary_check_with_a_table_listed_twice():
    """P50-F6: P1-DIC-01 crashed (StopIteration) when the descriptor listed one table twice."""
    r = run("l2_good_gmp", "pkg", "datapackage.json", "dp_duplicate_resource", "0", index=0)
    c = chk(r, "P1-DIC-01")
    assert c["status"] == "fail" and "listed more than once" in msgs(c), c


@pytest.mark.parametrize("pkg, file, cid, kind", [
    ("l2_good_gmp", "quality.json", "P1-ODCS-01", "json_root_list_wrapped"),
    ("l2_good_gmp_release", "release_ref.json", "P2-REL-01", "json_root_number"),
    ("l2_good_gmp", "provenance.json", "P1-ODCS-02", "json_root_string"),
])
def test_evidence_json_that_is_not_an_object(pkg, file, cid, kind):
    """P50-F7: a JSON evidence file holding a list, number or string crashed (AttributeError: .get) in P1-ODCS-01
    (quality.json), P2-REL-01 (release_ref.json) and P1-ODCS-02 (provenance.json). level2.read_json now returns no
    object and the problem "<file> holds a JSON array, not a JSON object"."""
    r = run(pkg, "pkg", file, kind)
    c = chk(r, cid)
    assert "internal error" not in c.get("reason", ""), c
    text = json.dumps(r["report"])
    assert f"{file} holds a JSON" in text and "not a JSON object" in text


def test_release_check_with_nan_in_the_bound_report():
    """P50-F8: P2-REL-01 crashed (ValueError) computing the content hash of a pre-release report holding -Infinity."""
    r = run("l2_good_gmp_release", "pkg", "conformance_report.json", "json_num_neginf", "summary/fail",
            path="summary/fail")
    c = chk(r, "P2-REL-01")
    assert c["status"] == "fail" and "is not I-JSON (R5-01a)" in msgs(c), c  # CC-05 names the cause earlier
    assert "content hash cannot be computed" in msgs(c), c


def test_csv_cell_of_one_megabyte_is_read():
    """P50-F9: a CSV cell over 131,072 characters made every table check report the file unreadable ("field larger
    than field limit"); RFC 4180 sets no limit."""
    r = run("l1_good", "pkg", "data/deviations.csv", "csv_long_value", "r1c1", row=1, col=1)
    assert "field larger than field limit" not in json.dumps(r["report"])


@pytest.mark.parametrize("pkg, path, value, cid", [
    ("l1_good", "lusmid", "a string", "P1-CRS-01"),                      # croissant.all_licences: str.get
    ("l1_good", "resources/0/lusmid:role", ["data"], "P1-ROLE-01"),      # unhashable list in the role set
    ("l2_good_gmp", "lusmid/licences", 3.5, "P1-LIC-01"),               # float is not iterable
    ("l2_good_gmp", "resources/0/name", {"x": 1}, "P1-DP-02"),          # unhashable dict as a dict key
])
def test_descriptor_value_of_the_wrong_type_is_a_finding_not_a_crash(pkg, path, value, cid):
    """P50-F10 to F13: a descriptor value of the wrong type fails P1-DP-01 (schema); other checks that read the same
    value crashed (AttributeError, TypeError) instead of ignoring it."""
    r = run(pkg, "pkg", "datapackage.json", "json_wrong_type", path, path=path, value=value)
    c = chk(r, cid)
    assert "internal error" not in c.get("reason", ""), c
    assert chk(r, "P1-DP-01")["status"] == "fail"


def test_descriptor_resources_that_is_not_a_list():
    """P50-F15: `resources: true` crashed hashing.hash_form outside any check, so the run ended with a traceback."""
    r = run("l3_good_development", "pkg", "datapackage.json", "json_wrong_type", "resources", path="resources",
            value=True)
    assert r["exit"] in (1, 2) and chk(r, "P1-DP-01")["status"] == "fail"


def test_evidence_json_with_a_lone_surrogate_is_unreadable_not_a_crash():
    """P50-F16: a lone \\udc00 escape in an ID of custody.json crashed P3C-IND-01 (UnicodeEncodeError while hashing
    the ID list). level2.read_json now treats such a file as not valid UTF-8 JSON and names the path."""
    r = run("l3c_good", "dev", "evidence/custody.json", "json_surrogate_escape", "test_access_ids/ids/1",
            path="test_access_ids/ids/1")
    c = chk(r, "P3C-IND-01")
    assert c["status"] == "fail" and "lone UTF-16 surrogate" in msgs(c), c


def test_version_snapshot_with_refs_of_the_wrong_type(tmp_path):
    """P50-F17: `refs: 3.5` in evidence/refs.json crashed versions._refs (TypeError, not iterable), used by P1-VER-01
    and `lusmid diff`."""
    import shutil
    from lusmid import versions
    pkg = tmp_path / "pkg"
    shutil.copytree(os.path.join(ROOT, "conformance", "level2", "fixtures", "good_public"), pkg)
    p = pkg / "evidence" / "refs.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    d["refs"] = 3.5
    p.write_text(json.dumps(d), encoding="utf-8")
    assert versions.snapshot(str(pkg))["refs"] == {}


def test_provenance_entity_hash_of_the_wrong_type():
    """P50-F14: an object as a generated entity's sha256 in provenance.json crashed the lineage walk
    (l2_gmp_alcoa.lineage_sources, unhashable dict) used by P2-MAN-01 and the ALCOA+ checks."""
    r = run("l2_good_gmp", "pkg", "provenance.json", "json_wrong_type", "activities/1/generated/0/sha256",
            path="activities/1/generated/0/sha256", value={"sweep": 1})
    for cid in ("P2-MAN-01", "P1-PRV-01"):
        assert "internal error" not in chk(r, cid).get("reason", "")
