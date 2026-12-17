"""P05: table checks P1-DP-02, P1-DP-03, P1-UNIT-01, P1-TIME-01, P1-CODE-01. FICTIONAL data only."""
import copy

import pyarrow as pa
import pyarrow.parquet as pq

from helpers import CSV, README, TABLE_SCHEMA, sha, write_package
from lusmid.cli import validate


def run(tmp_path, mutate=None, files=None):
    write_package(str(tmp_path), mutate, files)
    rep, code = validate(str(tmp_path), quiet=True)
    return {c["id"]: c for c in rep["checks"]}


def st(tmp_path, cid, mutate=None, files=None):
    c = run(tmp_path, mutate, files)[cid]
    return c["status"], " | ".join(f["message"] for f in c.get("findings", []))


def fld(desc, name):
    return next(f for f in desc["resources"][0]["schema"]["fields"] if f["name"] == name)


def set_csv(text):
    """mutate() that swaps the CSV bytes and fixes bytes/hash in the descriptor."""
    def m(desc, files):
        b = text.encode()
        files["data/batches.csv"] = b
        desc["resources"][0]["bytes"] = len(b)
        desc["resources"][0]["hash"] = "sha256:" + sha(b)
    return m


def both(*ms):
    def m(desc, files):
        for x in ms:
            x(desc, files)
    return m


HEAD = "batch_id,product_code,started_at,yield_pct,tablet_count,passed\r\n"


# ---- P1-DP-02 ----------------------------------------------------------------------------------

def test_good_package_table_checks_pass(tmp_path):
    c = run(tmp_path)
    for cid in ("P1-DP-02", "P1-DP-03", "P1-UNIT-01", "P1-TIME-01"):
        assert c[cid]["status"] == "pass", c[cid]


def test_dp02_bad_number(tmp_path):
    s, msg = st(tmp_path, "P1-DP-02", set_csv(HEAD + "FX-1,P,2027-01-04T08:00:00Z,97%,1,true\r\n"))
    assert s == "fail" and "97%" in msg


def test_dp02_grouped_integer_fails(tmp_path):
    s, msg = st(tmp_path, "P1-DP-02", set_csv(HEAD + 'FX-1,P,2027-01-04T08:00:00Z,97.5,"120,000",true\r\n'))
    assert s == "fail"


def test_dp02_boolean_other_spelling_fails(tmp_path):
    s, _ = st(tmp_path, "P1-DP-02", set_csv(HEAD + "FX-1,P,2027-01-04T08:00:00Z,97.5,1,yes\r\n"))
    assert s == "fail"


def test_dp02_row_with_extra_cells_fails(tmp_path):
    s, msg = st(tmp_path, "P1-DP-02", set_csv(CSV + "FX-0009,PRD-A,2027-01-07T08:00:00+00:00,90.0,1,true,extra\r\n"))
    assert s == "fail" and "7 cells" in msg


def test_dp02_header_mismatch(tmp_path):
    s, msg = st(tmp_path, "P1-DP-02", set_csv(CSV.replace("yield_pct", "yield")))
    assert s == "fail" and "header" in msg


def test_dp02_duplicate_primary_key(tmp_path):
    s, msg = st(tmp_path, "P1-DP-02", set_csv(CSV + "FX-0001,PRD-A,2027-01-07T08:00:00Z,90,1,true\r\n"))
    assert s == "fail" and "primary key" in msg


def test_dp02_missing_primary_key_value(tmp_path):
    s, msg = st(tmp_path, "P1-DP-02", set_csv(CSV + ",PRD-A,2027-01-07T08:00:00Z,90,1,true\r\n"))
    assert s == "fail" and "missing value" in msg


def test_dp02_missing_value_allowed(tmp_path):
    s, msg = st(tmp_path, "P1-DP-02", set_csv(CSV + "FX-0009,PRD-A,2027-01-07T08:00:00Z,,1,true\r\n"))
    assert s == "pass", msg


def test_dp02_no_primary_key_declared(tmp_path):
    def m(desc, files):
        del desc["resources"][0]["schema"]["primaryKey"]
    s, msg = st(tmp_path, "P1-DP-02", m)
    assert s == "fail" and "R5-07" in msg


def test_dp02_constraints(tmp_path):
    def m(desc, files):
        fld(desc, "yield_pct")["constraints"] = {"minimum": 0, "maximum": 95}
        fld(desc, "product_code")["constraints"] = {"pattern": "PRD-[A-Z]", "required": True}
    s, msg = st(tmp_path, "P1-DP-02", m)
    assert s == "fail" and "maximum" in msg and "pattern" not in msg


def test_dp02_enum_and_categories(tmp_path):
    def m(desc, files):
        fld(desc, "product_code")["categories"] = [{"value": "PRD-A", "label": "A"}]
    s, msg = st(tmp_path, "P1-DP-02", m)
    assert s == "fail" and "PRD-B" in msg

    def m2(desc, files):
        fld(desc, "product_code")["constraints"] = {"enum": ["PRD-A", "PRD-B"]}
    s, msg = st(tmp_path / "b", "P1-DP-02", m2)
    assert s == "pass", msg


def test_dp02_decimal_comma_option_fails(tmp_path):
    def m(desc, files):
        fld(desc, "yield_pct")["decimalChar"] = ","
    s, msg = st(tmp_path, "P1-DP-02", m)
    assert s == "fail" and "decimalChar" in msg


def test_dp02_foreign_key(tmp_path):
    products = "product_code,version\r\nPRD-A,1\r\n"

    def m(desc, files):
        b = products.encode()
        files["data/products.csv"] = b
        desc["resources"].append({
            "name": "products", "path": "data/products.csv", "type": "table", "format": "csv",
            "mediatype": "text/csv", "encoding": "utf-8", "bytes": len(b), "hash": "sha256:" + sha(b),
            "lusmid:role": "data",
            "schema": {"fields": [{"name": "product_code", "type": "string", "description": "Code"},
                                  {"name": "version", "type": "string", "description": "Version"}],
                       "primaryKey": ["product_code"], "missingValues": [""]}})
        desc["resources"][0]["schema"]["foreignKeys"] = [
            {"fields": ["product_code"], "reference": {"resource": "products", "fields": ["product_code"]}}]
    s, msg = st(tmp_path, "P1-DP-02", m)
    assert s == "fail" and "PRD-B" in msg


def test_dp02_findings_are_capped(tmp_path):
    rows = "".join(f"FX-{i},P,2027-01-04T08:00:00Z,bad,1,true\r\n" for i in range(20))
    c = run(tmp_path, set_csv(HEAD + rows))["P1-DP-02"]
    msgs = [f["message"] for f in c["findings"]]
    assert len(msgs) == 6 and "15 more" in msgs[-1]


def test_dp02_parquet_good_and_type_mismatch(tmp_path):
    def parquet(tablet_type):
        t = pa.table({
            "batch_id": ["FX-1", "FX-2"], "product_code": ["PRD-A", "PRD-B"],
            "started_at": pa.array([1798790400000000, 1798876800000000], pa.timestamp("us", tz="UTC")),
            "yield_pct": [97.5, 96.0], "tablet_count": pa.array([1, 2], tablet_type),
            "passed": [True, False]})
        sink = pa.BufferOutputStream()
        pq.write_table(t, sink)
        return sink.getvalue().to_pybytes()

    def make(tablet_type):
        def m(desc, files):
            b = parquet(tablet_type)
            del files["data/batches.csv"]
            files["data/batches.parquet"] = b
            r = desc["resources"][0]
            r.update(path="data/batches.parquet", format="parquet",
                     mediatype="application/vnd.apache.parquet", bytes=len(b), hash="sha256:" + sha(b))
            r.pop("encoding", None)
        return m
    c = run(tmp_path / "a", make(pa.int64()))
    assert c["P1-DP-02"]["status"] == "pass", c["P1-DP-02"]
    assert c["P1-TIME-01"]["status"] == "pass", c["P1-TIME-01"]
    s, msg = st(tmp_path / "b", "P1-DP-02", make(pa.float64()))
    assert s == "fail" and "Parquet" in msg


def test_dp02_parquet_timestamp_without_zone_fails_time01(tmp_path):
    def m(desc, files):
        t = pa.table({"batch_id": ["FX-1"], "product_code": ["PRD-A"],
                      "started_at": pa.array([1798790400000000], pa.timestamp("us")),
                      "yield_pct": [97.5], "tablet_count": [1], "passed": [True]})
        sink = pa.BufferOutputStream()
        pq.write_table(t, sink)
        b = sink.getvalue().to_pybytes()
        del files["data/batches.csv"]
        files["data/batches.parquet"] = b
        r = desc["resources"][0]
        r.update(path="data/batches.parquet", format="parquet",
                 mediatype="application/vnd.apache.parquet", bytes=len(b), hash="sha256:" + sha(b))
        r.pop("encoding", None)
    s, msg = st(tmp_path, "P1-TIME-01", m)
    assert s == "fail" and "time zone" in msg


# ---- P1-DP-03 ----------------------------------------------------------------------------------

def test_dp03_missing_description(tmp_path):
    def m(desc, files):
        del fld(desc, "yield_pct")["description"]
    s, msg = st(tmp_path, "P1-DP-03", m)
    assert s == "fail" and "description" in msg


def test_dp03_identifier_typed_integer_fails(tmp_path):
    csv = CSV.replace("FX-000", "100")

    def m(desc, files):
        fld(desc, "batch_id")["type"] = "integer"
    s, msg = st(tmp_path, "P1-DP-03", both(set_csv(csv), m))
    assert s == "fail" and "R7-09" in msg


def test_dp03_numbers_hidden_in_string_warn(tmp_path):
    def m(desc, files):
        fld(desc, "yield_pct")["type"] = "string"
        del fld(desc, "yield_pct")["lusmid:unit"]
    s, msg = st(tmp_path, "P1-DP-03", m)
    assert s == "warn" and "number" in msg


def test_dp03_x_vocabulary_alias_warns(tmp_path):
    def m(desc, files):
        fld(desc, "product_code")["x_vocabulary"] = "internal"
    s, msg = st(tmp_path, "P1-DP-03", m)
    assert s == "warn" and "R5-10" in msg


# ---- P1-UNIT-01 --------------------------------------------------------------------------------

def test_unit_missing_fails(tmp_path):
    def m(desc, files):
        del fld(desc, "yield_pct")["lusmid:unit"]
    s, msg = st(tmp_path, "P1-UNIT-01", m)
    assert s == "fail" and "yield_pct" in run(tmp_path / "x", m)["P1-UNIT-01"]["findings"][0]["where"]


def test_unit_currency_ok_and_bad(tmp_path):
    def m(desc, files):
        del fld(desc, "yield_pct")["lusmid:unit"]
        fld(desc, "yield_pct")["lusmid:currency"] = "EUR"
    assert st(tmp_path / "a", "P1-UNIT-01", m)[0] == "pass"

    def m2(desc, files):
        del fld(desc, "yield_pct")["lusmid:unit"]
        fld(desc, "yield_pct")["lusmid:currency"] = "euro"
    assert st(tmp_path / "b", "P1-UNIT-01", m2)[0] == "fail"


def test_unit_with_space_fails_and_alias_warns(tmp_path):
    def m(desc, files):
        fld(desc, "yield_pct")["lusmid:unit"] = "per cent"
    assert st(tmp_path / "a", "P1-UNIT-01", m)[0] == "fail"

    def m2(desc, files):
        f = fld(desc, "yield_pct")
        f["x_unit"] = f.pop("lusmid:unit")
    assert st(tmp_path / "b", "P1-UNIT-01", m2)[0] == "warn"


# ---- P1-TIME-01 --------------------------------------------------------------------------------

def test_time_datetime_without_offset_fails(tmp_path):
    s, msg = st(tmp_path, "P1-TIME-01", set_csv(CSV.replace("08:00:00+00:00", "08:00:00")))
    assert s == "fail" and "offset" in msg


def test_time_date_format_other_than_default_fails(tmp_path):
    def m(desc, files):
        fld(desc, "started_at")["format"] = "%d/%m/%Y %H:%M"
    s, _ = st(tmp_path, "P1-TIME-01", m)
    assert s == "fail"


def test_time_local_string_needs_timezone_assumed(tmp_path):
    csv = CSV.replace("08:00:00+00:00", "08:00:00")

    def m(desc, files):
        fld(desc, "started_at")["type"] = "string"
    s, msg = st(tmp_path / "a", "P1-TIME-01", both(set_csv(csv), m))
    assert s == "fail" and "R7-04a" in msg


def test_time_local_string_with_raw_and_derived_passes(tmp_path):
    head = "batch_id,product_code,started_local,started_at,yield_pct,tablet_count,passed\r\n"
    rows = ("FX-1,PRD-A,2027-01-04 08:00,2027-01-04T08:00:00+00:00,97.5,1,true\r\n"
            "FX-2,PRD-A,2027-01-05 08:00,2027-01-05T08:00:00+00:00,96.5,1,true\r\n")

    def m(desc, files):
        fields = desc["resources"][0]["schema"]["fields"]
        fields.insert(2, {"name": "started_local", "type": "string", "description": "Start time as written",
                          "lusmid:timezoneAssumed": "Europe/Dublin", "lusmid:origin": "raw"})
    c = run(tmp_path, both(set_csv(head + rows), m))
    assert c["P1-TIME-01"]["status"] == "pass", c["P1-TIME-01"]
    assert c["P1-DP-03"]["status"] == "pass", c["P1-DP-03"]


# ---- P1-CODE-01 --------------------------------------------------------------------------------

def codelist(version_col=True, resource_version=None):
    text = ("code,label,version\r\nPRD-A,Product A,2027.1\r\n" if version_col
            else "code,label\r\nPRD-A,Product A\r\n")

    def m(desc, files):
        b = text.encode()
        files["codelists/products.csv"] = b
        fields = [{"name": "code", "type": "string", "description": "Code"},
                  {"name": "label", "type": "string", "description": "Label"}]
        if version_col:
            fields.append({"name": "version", "type": "string", "description": "Code list version"})
        r = {"name": "products", "path": "codelists/products.csv", "type": "table", "format": "csv",
             "mediatype": "text/csv", "encoding": "utf-8", "bytes": len(b), "hash": "sha256:" + sha(b),
             "lusmid:role": "codelist",
             "schema": {"fields": fields, "primaryKey": ["code"], "missingValues": [""]}}
        if resource_version:
            r["version"] = resource_version
        desc["resources"].append(r)
    return m


def test_code_na_without_codelists(tmp_path):
    assert st(tmp_path, "P1-CODE-01")[0] == "pass"  # P14: nothing to check is a pass, not n/a-justified (R4-10)


def test_code_version_column_passes(tmp_path):
    assert st(tmp_path, "P1-CODE-01", codelist())[0] == "pass"


def test_code_resource_version_passes(tmp_path):
    assert st(tmp_path, "P1-CODE-01", codelist(False, "2027.1"))[0] == "pass"


def test_code_without_version_fails(tmp_path):
    s, msg = st(tmp_path, "P1-CODE-01", codelist(False))
    assert s == "fail" and "version" in msg


def test_code_file_not_listed_fails(tmp_path):
    def m(desc, files):
        files["codelists/x.csv"] = b"code\r\nA\r\n"
    s, msg = st(tmp_path, "P1-CODE-01", m)
    assert s == "fail" and "not listed" in msg


def test_readme_and_schema_untouched():
    # guard: the shared fixtures are not mutated by the tests above
    assert TABLE_SCHEMA["primaryKey"] == ["batch_id"] and README.startswith("---")
    assert copy.deepcopy(TABLE_SCHEMA) == TABLE_SCHEMA
