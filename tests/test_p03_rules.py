import json

from helpers import README, write_package
from lusmid import rules, schemas
from lusmid.cli import validate


# ---- placeholders (R7-01) ---------------------------------------------------------------

def test_placeholder_starter_list_matches_spec():
    assert rules.placeholders() == ["N/A", "NA", "-", "Unknown", "null", "None",
                                    "#N/A", "#VALUE!", "#REF!", "#DIV/0!", "#NAME?", "#NUM!", "#NULL!"]


def test_placeholder_matching_is_case_insensitive_and_trimmed():
    for v in ("n/a", " UNKNOWN ", "none", "NULL", "-", "#n/a", " #DIV/0! ", "   "):
        assert rules.is_placeholder(v)
    for v in ("", "Nan-Ostomy", "none of these", "0", "N.A."):
        assert not rules.is_placeholder(v)


# ---- media types (P1-FMT-01 basis) ------------------------------------------------------

def test_media_classes():
    assert rules.media_class("data/x.parquet")[0] == "table"
    assert rules.media_class("data/x.CSV")[0] == "table"
    assert rules.media_class("images/a.tiff")[0] == "capture"
    assert rules.media_class("SHA256SUMS")[0] == "text"
    assert rules.media_class("data/x.xlsx") == (None, None)
    assert rules.media_class("data/x.docx") == (None, None)
    assert rules.media_class("evidence/sop.pdf")[0] == "document"


# ---- wording lint (R15-11, R15-12) ------------------------------------------------------

def lint_terms(text):
    return [t for _, t, _ in rules.lint(text)[0]]


def test_lint_hits_starter_terms():
    assert lint_terms("This dataset is Annex 22 compliant.") == ["compliant"]
    assert "certified" in lint_terms("Fully CERTIFIED data")
    assert "validated with lusmid" in lint_terms("Validated with  LUSMID 0.1")
    assert "GMP-validated" in lint_terms("GMP-validated pipeline")
    assert "zertifiziert" in lint_terms("Die Daten sind zertifiziert")
    assert "certifié" in lint_terms("jeu de données certifié")


def test_lint_whole_words_only():
    assert lint_terms("noncompliant") == []  # inside another word
    assert lint_terms("approved_at is a column") == []  # JSON-like key / underscore
    assert lint_terms("disapproved") == []


def test_lint_allow_list_exempts_and_reports():
    hits, used = rules.lint("A certified true copy was made. QP certification follows the approval record.")
    assert hits == []
    assert used == ["QP certification", "certified true copy"]  # "approval record" covers no term (P14 B10)


def test_lint_allow_list_does_not_hide_other_hits():
    hits, used = rules.lint("Certified copy attached; the dataset is certified.")
    assert [t for _, t, _ in hits] == ["certified"]
    assert used == ["certified copy"]


def test_lint_self_checked_wording_is_clean():
    assert lint_terms("Self-checked with lusmid-validate 0.1.0 on 2027-03-01") == []


# ---- card front matter (11.1, 11.3) -----------------------------------------------------

def test_card_front_matter_parses_and_validates():
    fm, body, err = rules.split_card(README)
    assert err == "" and body.lstrip().startswith("# Fictional")
    assert fm["lusmid_review_date"] == "2027-01-10"  # YAML date turned into ISO text
    assert schemas.errors(schemas.CARD_IRI, fm) == []


def test_card_front_matter_missing_roles():
    fm, _, _ = rules.split_card(README.replace("lusmid_reviewer_role: qa_reviewer\n", ""))
    assert any("lusmid_reviewer_role" in m for _, m in schemas.errors(schemas.CARD_IRI, fm))


def test_card_without_front_matter():
    fm, _, err = rules.split_card("# Title only\n")
    assert fm is None and "front matter" in err


def test_card_bad_yaml():
    fm, _, err = rules.split_card("---\nkey: [unclosed\n---\nbody\n")
    assert fm is None and "YAML" in err


# ---- report schema (P1-RPT-01 basis) ----------------------------------------------------

def test_report_schema_accepts_tool_output(tmp_path):
    write_package(str(tmp_path))
    rep, _ = validate(str(tmp_path), quiet=True)
    assert schemas.errors(schemas.REPORT_IRI, rep) == []


def test_report_schema_rejects_changed_disclaimer(tmp_path):
    write_package(str(tmp_path))
    rep, _ = validate(str(tmp_path), quiet=True)
    rep = json.loads(json.dumps(rep))
    rep["disclaimer"] = rep["disclaimer"].replace("not a certification", "a certification")
    assert schemas.errors(schemas.REPORT_IRI, rep)
