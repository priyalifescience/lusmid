"""P35: Level 3 data checks P3-SYN-01, P3-SYN-02, P3-SYN-03, P3-PRE-01, P3-COV-01 (spec 4.6; R6-34, R6-34a, R6-35,
R6-30, R6-40, R5-13). FICTIONAL data only. Each rule of each row has a mutated copy that fails with a message
naming the rule."""
import csv
import io

import pytest

from helpers_l2 import csv_bytes
from helpers_l3 import COMMIT, TABLE, make_l3
from lusmid.cli import validate

DATA = f"data/{TABLE}.csv"
PRE = "evidence/preprocessing.json"


def result(b, cid, index=True):
    rep, _ = validate(b.root, quiet=True, qms_index=b.qms_index if index else None)
    return {c["id"]: c for c in rep["checks"]}[cid]


def msgs(c):
    return [f["message"] for f in c.get("findings", [])]


def status(b, cid, want, *needles):
    c = result(b, cid)
    assert c["status"] == want, c
    if needles:
        assert any(all(n in m for n in needles) for m in msgs(c)), msgs(c)
    return c


def fails(b, cid, *needles):
    return status(b, cid, "fail", *needles)


def passes(b, cid):
    c = result(b, cid)
    assert c["status"] == "pass" and not c.get("findings"), c
    return c


# ---- draft helpers --------------------------------------------------------------------------------------------

def data(d):
    rows = list(csv.reader(io.StringIO(d.files[DATA].decode("utf-8"))))
    return rows[0], rows[1:]


def set_data(d, header, rows):
    d.files[DATA] = csv_bytes(header, rows)


def set_col(d, col, fn):
    """Set column `col` of every data row to fn(row dict, split)."""
    h, rows = data(d)
    split = {r["batch_id"]: r["split"] for r in d.notes["rows"]}
    if col not in h:
        h = h + [col]
        rows = [r + [""] for r in rows]
    i = h.index(col)
    for r in rows:
        r[i] = fn(dict(zip(h, r)), split[r[0]])
    set_data(d, h, rows)


def drop_col(d, col):
    h, rows = data(d)
    i = h.index(col)
    set_data(d, h[:i] + h[i + 1:], [r[:i] + r[i + 1:] for r in rows])


def res0(d):
    return d.desc["resources"][0]


def fields(d):
    return res0(d)["schema"]["fields"]


def field(d, name):
    return next(f for f in fields(d) if f["name"] == name)


def act(d, aid):
    return next(a for a in d.docs["provenance.json"]["activities"] if a["id"] == aid)


def cov(d):
    return d.docs["quality.json"]["coverage"]


def pre(d):
    return d.docs[PRE]


def no_test_events(d):
    d.files.pop("evidence/test_events.csv")
    d.desc["resources"] = [r for r in d.desc["resources"] if r["name"] != "test_events"]


def gmp(example):
    def mut(d):
        d.desc["lusmid"]["record_class"] = "gmp_record"
        d.desc["lusmid"]["synthetic_example"] = example
    return mut


def chain(*fns):
    def mut(d):
        for f in fns:
            f(d)
    return mut


def label_synthetic(d):
    """No synthetic records; a label column flags the test labels as synthetic (labels.json synthetic_field)."""
    set_col(d, "is_synthetic", lambda r, s: "false")
    set_col(d, "label_is_synthetic", lambda r, s: "true" if s == "test" else "false")
    fields(d).append({"name": "label_is_synthetic", "type": "boolean", "description": "Label is synthetic",
                      "lusmid:origin": "raw", "trueValues": ["true"], "falseValues": ["false"]})
    d.docs["evidence/labels.json"]["labels"][0]["synthetic_field"] = f"{TABLE}.label_is_synthetic"


# ---- good package -------------------------------------------------------------------------------------------

@pytest.mark.parametrize("cid", ["P3-SYN-03", "P3-PRE-01", "P3-COV-01"])
def test_good_package_passes(tmp_path, cid):
    passes(make_l3(tmp_path / "pkg"), cid)


def test_good_package_syn01_reports_train_and_tune(tmp_path):
    """Synthetic records in train and tune are reported (A); the justified synthetic test records pass."""
    c = status(make_l3(tmp_path / "pkg"), "P3-SYN-01", "advisory")
    assert sorted(msgs(c)) == ["24 synthetic records or labels in the train split (reported, R6-34)",
                               "8 synthetic records or labels in the tune split (reported, R6-34)"]
    assert {f["severity"] for f in c["findings"]} == {"A"}


def test_good_package_syn02_outside_gmp(tmp_path):
    c = passes(make_l3(tmp_path / "pkg"), "P3-SYN-02")
    assert "research" in c["reason"] and "R6-34a" in c["reason"]


@pytest.mark.parametrize("role", ["development", "test", "monitoring"])
def test_good_package_every_role(tmp_path, role):
    b = make_l3(tmp_path / "pkg", role=role)
    rep, _ = validate(b.root, quiet=True, qms_index=b.qms_index)
    by = {c["id"]: c for c in rep["checks"]}
    for cid in ("P3-SYN-01", "P3-SYN-02", "P3-SYN-03", "P3-PRE-01", "P3-COV-01"):
        assert by[cid]["status"] in ("pass", "advisory", "not-run"), by[cid]
        assert by[cid]["status"] != "not-run" or "R4-18" in by[cid]["reason"]


# ---- P3-SYN-01 ----------------------------------------------------------------------------------------------

def test_syn01_test_records_need_listed_justification(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=lambda d: act(d, "act-generate-01")["synthetic"].__setitem__(
        "justification_ref", "ref-syn-just-99"))
    c = fails(b, "P3-SYN-01", "16 synthetic records", "test split", "R6-34")
    assert any("ref-syn-just-99" in m and "R5-13" in m for m in msgs(c))


def test_syn01_no_generator_recorded(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=lambda d: act(d, "act-generate-01").pop("synthetic"))
    fails(b, "P3-SYN-01", "generator", "R6-34")


def test_syn01_train_only_synthetic_without_generator_fails(tmp_path):
    def mut(d):
        act(d, "act-generate-01").pop("synthetic")
        set_col(d, "is_synthetic", lambda r, s: "true" if s == "train" else "false")
    c = fails(make_l3(tmp_path / "pkg", mutate=mut), "P3-SYN-01", "generator", "R6-34")
    assert any("24 synthetic records" in m and "train" in m for m in msgs(c))


def test_syn01_no_synthetic_content_passes(tmp_path):
    def mut(d):
        act(d, "act-generate-01").pop("synthetic")
        set_col(d, "is_synthetic", lambda r, s: "false")
    passes(make_l3(tmp_path / "pkg", mutate=mut), "P3-SYN-01")


def test_syn01_synthetic_test_labels(tmp_path):
    """R6-34: a synthetic label (labels.json synthetic_field) in the test split needs the justification too."""
    b = make_l3(tmp_path / "pkg", mutate=chain(label_synthetic, lambda d: act(d, "act-generate-01")["synthetic"]
                                               .__setitem__("justification_ref", "ref-syn-just-99")))
    fails(b, "P3-SYN-01", "16 synthetic records or labels", "test split", "R6-34")


def test_syn01_synthetic_test_labels_justified(tmp_path):
    status(make_l3(tmp_path / "pkg", mutate=label_synthetic), "P3-SYN-01", "pass")


def _no_splits(d):
    d.files.pop("evidence/splits.csv")
    d.desc["resources"] = [r for r in d.desc["resources"] if r["name"] != "splits"]


def test_syn01_missing_splits(tmp_path):
    fails(make_l3(tmp_path / "pkg", mutate=_no_splits), "P3-SYN-01", "splits.csv", "R6-34")


def test_syn01_monitoring_package_needs_no_splits(tmp_path):
    """R4-18: a monitoring package holds baseline data only; synthetic records still need a generator record."""
    passes(make_l3(tmp_path / "pkg", role="monitoring", mutate=_no_splits), "P3-SYN-01")
    b = make_l3(tmp_path / "pkg2", role="monitoring",
                mutate=chain(_no_splits, lambda d: act(d, "act-generate-01").pop("synthetic")))
    fails(b, "P3-SYN-01", "generator", "R6-34")


# ---- P3-SYN-02 ----------------------------------------------------------------------------------------------

def test_syn02_fictional_example_is_na(tmp_path):
    c = status(make_l3(tmp_path / "pkg", mutate=gmp(True)), "P3-SYN-02", "n/a-justified")
    assert "fictional example" in c["reason"] and "R6-34a" in c["reason"]


def test_syn02_synthetic_rows_in_gmp_table(tmp_path):
    fails(make_l3(tmp_path / "pkg", mutate=gmp(False)), "P3-SYN-02", "48 rows", TABLE, "_synthetic", "R6-34a")


def test_syn02_gmp_table_without_synthetic_rows_passes(tmp_path):
    mut = chain(gmp(False), lambda d: set_col(d, "is_synthetic", lambda r, s: "false"))
    passes(make_l3(tmp_path / "pkg", mutate=mut), "P3-SYN-02")


def _rename_synthetic(d):
    res0(d)["name"] = TABLE + "_synthetic"


def test_syn02_synthetic_resource_passes(tmp_path):
    passes(make_l3(tmp_path / "pkg", mutate=chain(gmp(False), _rename_synthetic)), "P3-SYN-02")


def test_syn02_synthetic_resource_must_declare_flag(tmp_path):
    mut = chain(gmp(False), _rename_synthetic, lambda d: res0(d).pop("lusmid:synthetic"))
    fails(make_l3(tmp_path / "pkg", mutate=mut), "P3-SYN-02", "lusmid:synthetic", "R6-34a")


def test_syn02_synthetic_resource_every_row_true(tmp_path):
    mut = chain(gmp(False), _rename_synthetic,
                lambda d: set_col(d, "is_synthetic", lambda r, s: "false" if r["batch_id"] == "FX-B-0001" else "true"))
    fails(make_l3(tmp_path / "pkg", mutate=mut), "P3-SYN-02", "1 rows", "FX-B-0001", "R6-34a")


# ---- P3-SYN-03 ----------------------------------------------------------------------------------------------

def test_syn03_field_missing(tmp_path):
    def mut(d):
        drop_col(d, "is_synthetic")
        res0(d)["schema"]["fields"] = [f for f in fields(d) if f["name"] != "is_synthetic"]
    fails(make_l3(tmp_path / "pkg", mutate=mut), "P3-SYN-03", "no 'is_synthetic' field", "R6-34")


def test_syn03_not_boolean_type(tmp_path):
    def mut(d):
        f = field(d, "is_synthetic")
        f["type"] = "string"
        f.pop("trueValues")
        f.pop("falseValues")
    fails(make_l3(tmp_path / "pkg", mutate=mut), "P3-SYN-03", "not boolean", "R6-34")


def test_syn03_empty_cell(tmp_path):
    mut = lambda d: set_col(d, "is_synthetic", lambda r, s: "" if r["batch_id"] == "FX-B-0003" else "true")  # noqa
    fails(make_l3(tmp_path / "pkg", mutate=mut), "P3-SYN-03", "empty", "R6-34")


def test_syn03_not_a_boolean_value(tmp_path):
    mut = lambda d: set_col(d, "is_synthetic", lambda r, s: "yes" if r["batch_id"] == "FX-B-0003" else "true")  # noqa
    fails(make_l3(tmp_path / "pkg", mutate=mut), "P3-SYN-03", "not a boolean", "R6-34")


def test_syn03_label_flag_must_exist(tmp_path):
    mut = lambda d: d.docs["evidence/labels.json"]["labels"][0].__setitem__("synthetic_field",  # noqa
                                                                            f"{TABLE}.label_is_synthetic")
    fails(make_l3(tmp_path / "pkg", mutate=mut), "P3-SYN-03", "label_is_synthetic", "synthetic_field", "R6-34")


def test_syn03_label_flag_present_passes(tmp_path):
    passes(make_l3(tmp_path / "pkg", mutate=label_synthetic), "P3-SYN-03")


# ---- P3-PRE-01 ----------------------------------------------------------------------------------------------

def test_pre01_missing_file(tmp_path):
    def mut(d):
        d.docs.pop(PRE)
        d.desc["resources"] = [r for r in d.desc["resources"] if r["name"] != "preprocessing"]
    fails(make_l3(tmp_path / "pkg", mutate=mut), "P3-PRE-01", "not found", "R6-35")


def test_pre01_invalid_file(tmp_path):
    fails(make_l3(tmp_path / "pkg", mutate=lambda d: pre(d).__setitem__("steps", [])), "P3-PRE-01", "steps", "R6-35")


def test_pre01_rationale_required(tmp_path):
    fails(make_l3(tmp_path / "pkg", mutate=lambda d: pre(d).pop("rationale")), "P3-PRE-01", "rationale", "R6-35")


def test_pre01_code_hash_mismatch(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=lambda d: pre(d)["steps"][0].__setitem__("code_hash", "abcdef1234"))
    fails(b, "P3-PRE-01", "code_hash", "act-normalise-01", "R6-35")


@pytest.mark.parametrize("h", [COMMIT, COMMIT[:7]])
def test_pre01_code_hash_full_or_abbreviated(tmp_path, h):
    passes(make_l3(tmp_path / "pkg", mutate=lambda d: pre(d)["steps"][0].__setitem__("code_hash", h)), "P3-PRE-01")


def test_pre01_step_without_activity(tmp_path):
    fails(make_l3(tmp_path / "pkg", mutate=lambda d: pre(d)["steps"][0].pop("activity")),
          "P3-PRE-01", "names no provenance activity", "R6-35")


def test_pre01_unknown_activity(tmp_path):
    fails(make_l3(tmp_path / "pkg", mutate=lambda d: pre(d)["steps"][0].__setitem__("activity", "act-nope-01")),
          "P3-PRE-01", "act-nope-01", "not in provenance.json", "R6-35")


def test_pre01_activity_without_code_version(tmp_path):
    fails(make_l3(tmp_path / "pkg", mutate=lambda d: act(d, "act-normalise-01").__setitem__("code", {})),
          "P3-PRE-01", "names no code version", "R6-35")


@pytest.mark.parametrize("at", ["2026-10-21T10:00:00+00:00", "2026-10-20T10:00:00+00:00"])
def test_pre01_specified_after_first_test_use(tmp_path, at):
    fails(make_l3(tmp_path / "pkg", mutate=lambda d: pre(d).__setitem__("specified_at", at)),
          "P3-PRE-01", "not earlier than the first test use", "R6-35")


def test_pre01_not_run_without_test_use(tmp_path):
    c = status(make_l3(tmp_path / "pkg", mutate=no_test_events), "P3-PRE-01", "not-run")
    assert "R6-45a" in c["reason"]


def test_pre01_failure_reported_without_test_use(tmp_path):
    mut = chain(no_test_events, lambda d: pre(d).pop("rationale"))
    fails(make_l3(tmp_path / "pkg", mutate=mut), "P3-PRE-01", "rationale", "R6-35")


# ---- P3-COV-01 ----------------------------------------------------------------------------------------------

def test_cov01_no_coverage(tmp_path):
    fails(make_l3(tmp_path / "pkg", mutate=lambda d: d.docs["quality.json"].pop("coverage")),
          "P3-COV-01", "no coverage section", "R6-30")


def test_cov01_by_split_wrong(tmp_path):
    fails(make_l3(tmp_path / "pkg", mutate=lambda d: cov(d)["by_split"].__setitem__("test", 15)),
          "P3-COV-01", "by_split 'test' is 15", "recount", "16", "R6-30")


@pytest.mark.parametrize("sp", ["train", "tune"])
def test_cov01_by_split_train_and_tune_required(tmp_path, sp):
    fails(make_l3(tmp_path / "pkg", mutate=lambda d: cov(d)["by_split"].pop(sp)),
          "P3-COV-01", f"no {sp!r} count", "R6-40")


def test_cov01_by_subgroup_missing_entry(tmp_path):
    def mut(d):
        cov(d)["by_subgroup"] = [e for e in cov(d)["by_subgroup"]
                                 if not (e["subgroup"] == "line" and e["value"] == "L2" and e["split"] == "tune")]
    fails(make_l3(tmp_path / "pkg", mutate=mut), "P3-COV-01", "line = 'L2'", "tune", "R6-40")


def test_cov01_by_subgroup_wrong_n(tmp_path):
    def mut(d):
        e = next(e for e in cov(d)["by_subgroup"] if e["subgroup"] == "product" and e["split"] == "test")
        e["n"] += 1
    fails(make_l3(tmp_path / "pkg", mutate=mut), "P3-COV-01", "by_subgroup product", "recount is 8", "R6-30")


def test_cov01_by_subgroup_value_not_in_data(tmp_path):
    mut = lambda d: cov(d)["by_subgroup"].append({"subgroup": "line", "value": "L9", "split": "test", "n": 3})  # noqa
    fails(make_l3(tmp_path / "pkg", mutate=mut), "P3-COV-01", "'L9'", "recount is 0", "R6-30")


def test_cov01_rare_variation_missing(tmp_path):
    fails(make_l3(tmp_path / "pkg", mutate=lambda d: cov(d).__setitem__("rare_variations", [])),
          "P3-COV-01", "API moisture above 2.5 %", "R6-30")


def test_cov01_rare_variation_split_count_missing(tmp_path):
    fails(make_l3(tmp_path / "pkg", mutate=lambda d: cov(d)["rare_variations"][0]["n_by_split"].pop("tune")),
          "P3-COV-01", "no tune count", "R6-40")


def test_cov01_class_balance_wrong(tmp_path):
    def mut(d):
        e = next(e for e in cov(d)["class_balance"] if e["split"] == "train")
        e["counts"]["true"] += 1
    fails(make_l3(tmp_path / "pkg", mutate=mut), "P3-COV-01", "class_balance", "train", "differ", "R6-30")


def test_cov01_class_balance_missing_split(tmp_path):
    mut = lambda d: cov(d).__setitem__("class_balance", [e for e in cov(d)["class_balance"] if e["split"] != "tune"])  # noqa
    fails(make_l3(tmp_path / "pkg", mutate=mut), "P3-COV-01", "class_balance", "tune", "R6-40")


def test_cov01_labels_missing(tmp_path):
    def mut(d):
        d.docs.pop("evidence/labels.json")
        d.desc["resources"] = [r for r in d.desc["resources"] if r["name"] != "labels"]
    fails(make_l3(tmp_path / "pkg", mutate=mut), "P3-COV-01", "labels.json", "R6-30")


def test_cov01_splits_missing(tmp_path):
    def mut(d):
        d.files.pop("evidence/splits.csv")
        d.desc["resources"] = [r for r in d.desc["resources"] if r["name"] != "splits"]
    fails(make_l3(tmp_path / "pkg", mutate=mut), "P3-COV-01", "splits.csv", "R6-30")


def test_cov01_subgroup_without_column(tmp_path):
    fails(make_l3(tmp_path / "pkg", mutate=lambda d: field(d, "line_id").pop("lusmid:subgroup")),
          "P3-COV-01", "'line'", "cannot be recounted", "R6-30")


def test_cov01_recount_follows_splits(tmp_path):
    """Moving one record from train to unused changes the recount, so the unchanged coverage fails."""
    def mut(d):
        rows = list(csv.reader(io.StringIO(d.files["evidence/splits.csv"].decode("utf-8"))))
        for r in rows[1:]:
            if r[0] == "FX-B-0001":
                r[1], r[4] = "unused", "fictional: sensor fault"
        d.files["evidence/splits.csv"] = csv_bytes(rows[0], rows[1:])
    fails(make_l3(tmp_path / "pkg", mutate=mut), "P3-COV-01", "by_split 'train' is 24", "23", "R6-30")
