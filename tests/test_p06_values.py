"""P06: value checks P1-VAL-01 to P1-VAL-04. FICTIONAL data only."""
from helpers import CSV
from test_p05_tables import HEAD, both, fld, run, set_csv, st


def test_good_package_value_checks(tmp_path):
    c = run(tmp_path)
    for cid in ("P1-VAL-01", "P1-VAL-02", "P1-VAL-04"):
        assert c[cid]["status"] == "pass", c[cid]
    assert c["P1-VAL-03"]["status"] == "pass"  # P14: no list fields, nothing to check (R4-10)


# ---- P1-VAL-01 ----

def test_val01_placeholder_in_cell_fails(tmp_path):
    s, msg = st(tmp_path, "P1-VAL-01", set_csv(CSV.replace("PRD-B", "N/A")))
    assert s == "fail" and "N/A" in msg


def test_val01_placeholder_case_insensitive(tmp_path):
    s, _ = st(tmp_path, "P1-VAL-01", set_csv(CSV.replace("PRD-B", "unknown")))
    assert s == "fail"


def test_val01_declared_category_passes(tmp_path):
    def m(desc, files):
        fld(desc, "product_code")["categories"] = ["PRD-A", {"value": "NA", "label": "not applicable: no product"}]
    s, msg = st(tmp_path, "P1-VAL-01", both(set_csv(CSV.replace("PRD-B", "NA")), m))
    assert s == "pass", msg


def test_val01_table_level_placeholder_fails(tmp_path):
    def m(desc, files):
        desc["resources"][0]["schema"]["missingValues"] = ["", "NA"]
    s, msg = st(tmp_path, "P1-VAL-01", m)
    assert s == "fail" and "table-level" in msg


def test_val01_legacy_needs_date_then_warns(tmp_path):
    csv = CSV.replace("PRD-B", "-")

    def m(desc, files):
        fld(desc, "product_code")["missingValues"] = ["", "-"]
    s, msg = st(tmp_path / "a", "P1-VAL-01", both(set_csv(csv), m))
    assert s == "fail" and "retire" in msg

    def m2(desc, files):
        fld(desc, "product_code")["missingValues"] = ["", "-"]
        fld(desc, "product_code")["lusmid:missingRetireBy"] = "2027-12-31"
    s, msg = st(tmp_path / "b", "P1-VAL-01", both(set_csv(csv), m2))
    assert s == "warn" and "2027-12-31" in msg


# ---- P1-VAL-02 ----

def _with_made(rows, precision=None):
    head = HEAD.rstrip("\r\n") + ",made" + (",made_precision" if precision is not None else "") + "\r\n"
    body = ""
    for k, made in enumerate(rows):
        p = f",{precision[k]}" if precision is not None else ""
        body += f"FX-{k},PRD-A,2027-01-04T08:00:00Z,97.5,1,true,{made}{p}\r\n"

    def m(desc, files):
        fields = desc["resources"][0]["schema"]["fields"]
        fields.append({"name": "made", "type": "string", "description": "Manufacture date as published"})
        if precision is not None:
            fields.append({"name": "made_precision", "type": "string", "description": "Precision of made"})
    return both(set_csv(head + body), m)


def test_val02_partial_dates_without_precision_fail(tmp_path):
    s, msg = st(tmp_path, "P1-VAL-02", _with_made(["2027", "2027-03"]))
    assert s == "fail" and "made_precision" in msg


def test_val02_with_precision_passes(tmp_path):
    s, msg = st(tmp_path, "P1-VAL-02", _with_made(["2027", "2027-03", "2027-03-04"], ["year", "month", "day"]))
    assert s == "pass", msg


def test_val02_precision_mismatch_fails(tmp_path):
    s, msg = st(tmp_path, "P1-VAL-02", _with_made(["2027", "2027-03"], ["year", "day"]))
    assert s == "fail" and "mismatch" not in msg and "precision month" in msg


def test_val02_full_dates_only_not_flagged(tmp_path):
    s, _ = st(tmp_path, "P1-VAL-02", _with_made(["2027-03-04", "2027-03-05"]))
    assert s == "pass"


# ---- P1-VAL-03 ----

def _with_tags(cells, delimiter=";", item_type=None):
    head = HEAD.rstrip("\r\n") + ",tags\r\n"
    body = "".join(f'FX-{k},PRD-A,2027-01-04T08:00:00Z,97.5,1,true,{v}\r\n' for k, v in enumerate(cells))

    def m(desc, files):
        f = {"name": "tags", "type": "list", "description": "Fictional tags"}
        if delimiter is not None:
            f["delimiter"] = delimiter
        if item_type:
            f["itemType"] = item_type
        desc["resources"][0]["schema"]["fields"].append(f)
    return both(set_csv(head + body), m)


def test_val03_clean_list_passes(tmp_path):
    s, msg = st(tmp_path, "P1-VAL-03", _with_tags(["a;b", "c"]))
    assert s == "pass", msg


def test_val03_no_delimiter_declared_fails(tmp_path):
    s, msg = st(tmp_path, "P1-VAL-03", _with_tags(["a;b"], delimiter=None))
    assert s == "fail" and "delimiter" in msg


def test_val03_escaped_or_empty_item_fails(tmp_path):
    assert st(tmp_path / "a", "P1-VAL-03", _with_tags([r"a\;b;c"]))[0] == "fail"
    assert st(tmp_path / "b", "P1-VAL-03", _with_tags(["a;;c"]))[0] == "fail"
    assert st(tmp_path / "c", "P1-VAL-03", _with_tags(["a; b"]))[0] == "fail"


def test_val03_item_type(tmp_path):
    assert st(tmp_path / "a", "P1-VAL-03", _with_tags(["1;2", "3"], item_type="integer"))[0] == "pass"
    assert st(tmp_path / "b", "P1-VAL-03", _with_tags(["1;2.5"], item_type="integer"))[0] == "fail"


# ---- P1-VAL-04 ----

def test_val04_non_nfc_fails(tmp_path):
    s, msg = st(tmp_path, "P1-VAL-04", set_csv(CSV.replace("PRD-B", "PRDé")))
    assert s == "fail" and "NFC" in msg


def test_val04_control_char_fails_line_feed_ok(tmp_path):
    s, msg = st(tmp_path / "a", "P1-VAL-04", set_csv(CSV.replace("PRD-B", "PRD\tB")))
    assert s == "fail" and "U+0009" in msg
    s, msg = st(tmp_path / "b", "P1-VAL-04", set_csv(CSV.replace("PRD-B", '"PRD\nB"')))
    assert s == "pass", msg


def test_val04_html_entity_warns(tmp_path):
    s, msg = st(tmp_path, "P1-VAL-04", set_csv(CSV.replace("PRD-B", "PRD&amp;B")))
    assert s == "warn" and "&amp;" in msg
