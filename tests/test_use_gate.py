"""The fail-safe use gate (6.17, R6-52 to R6-60). Every test that breaks, removes or garbles an answer must find the
gate closed. All data is fictional."""
import copy
import json
import os
import shutil

import pytest

from helpers_l3 import make_l3
from lusmid import use_gate
from lusmid.build import build
from lusmid.cli import main, validate

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
PLANT = os.path.join(ROOT, "examples", "fictional_tablet_plant")
PLANT_QMS = os.path.join(ROOT, "examples", "fictional_tablet_plant_qms_index.csv")
PUBLIC = os.path.join(ROOT, "examples", "airmid_cso_pharma_exports")
IU, GATE = "evidence/intended_use.json", use_gate.USE_GATE
RULES = [r["id"] for r in use_gate.gmp_rules()["rules"]]
US_RULES = [r["id"] for r in use_gate.us_rules()["rules"]]


def edit(root, rel, fn):
    p = os.path.join(root, *rel.split("/"))
    with open(p, encoding="utf-8") as f:
        d = json.load(f)
    d = fn(d) or d
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        json.dump(d, f)


@pytest.fixture
def plant(tmp_path):
    p = str(tmp_path / "plant")
    shutil.copytree(PLANT, p)
    return p


def gate(root, level=None, qms=PLANT_QMS):
    rep, code = validate(root, level=level, quiet=True, qms_index=qms)
    return rep["use_gate"], code


def closed(g, *needles, kind=None):
    assert g["status"] == "do_not_use" and g["text"].startswith("DO NOT USE")
    assert not [r for r in g["reasons"] if "P1-RPT-01" in r["message"]]  # the report schema must know every gate number
    hit = [r for r in g["reasons"] if all(n in r["message"] for n in needles) and kind in (None, r["kind"])]
    assert hit, (needles, kind, [r["message"][:160] for r in g["reasons"]])


def test_good_plant_is_open_but_never_an_approval(plant):
    g, code = gate(plant)
    assert g["status"] == "no_block_found" and g["reasons"] == [] and code == 0
    assert "not an approval" in g["text"] and any("not shown to be released" in w for w in g["warnings"])


def test_no_ai_declared_is_not_cleared():
    g, code = gate(PUBLIC, qms=None)
    assert g["status"] == "no_ai_use_declared" and "Do not connect" in g["text"]
    assert code == 0  # the data package itself is fine
    assert main(["gate", PUBLIC]) == use_gate.EXIT_USE_GATE  # but it is not cleared for AI


# ---- UG-1: model rules at every level ----------------------------------------------------------------------------

def _comps(*c):
    return lambda d: d.update(model_components=[{"model_family": f, "model_class": k, "role": r} for f, k, r in c])


@pytest.mark.parametrize("level", ["1", "2", "3", "3+C"])
def test_critical_llm_is_blocked_at_every_level(plant, level):
    edit(plant, IU, lambda d: d.update(criticality="critical"))
    edit(plant, IU, _comps(("generative_llm", "generative", "decision")))
    build(plant, strict=False)
    g, code = gate(plant, level)
    closed(g, "is a decision component that is not static_deterministic", kind="violation")
    assert code != 0 and any("large language model" in w for w in g["warnings"])


@pytest.mark.parametrize("value", [None, "Critical", "", 1, "unknown"])
def test_unreadable_criticality_is_critical(plant, value):
    edit(plant, IU, lambda d: d.update(criticality=value))
    build(plant, strict=False)
    closed(gate(plant)[0], "needs Level 3 with module C")


def test_level_2_claim_cannot_hide_an_ai_use(plant):
    g, code = gate(plant, "2")
    closed(g, "needs the Level 3 checks")
    assert code != 0


@pytest.mark.parametrize("rel", [IU, GATE])
@pytest.mark.parametrize("raw", [None, "", "[]", "{", "null", '{"connections": NaN}'])
def test_missing_or_garbled_file_closes_the_gate(plant, rel, raw):
    p = os.path.join(plant, *rel.split("/"))
    if raw is None:
        os.remove(p)
    else:
        with open(p, "w", encoding="utf-8") as f:
            f.write(raw)
    g, code = gate(plant)
    closed(g)
    assert code != 0


# ---- UG-2: connections -------------------------------------------------------------------------------------------

def _llm(plant, **conn):
    edit(plant, IU, _comps(("ml_classical", "static_deterministic", "decision"), ("generative_llm", "generative", "assist")))
    edit(plant, GATE, lambda d: d["connections"].append(
        {"component": 2, "hosting": "inside_control", "acts_without_approval": False, **conn}))
    build(plant, strict=False)


def test_external_llm_when_the_package_forbids_it(plant):
    _llm(plant, hosting="external_service")
    closed(gate(plant)[0], "external_llm_allowed is false", "must not be sent", kind="violation")


def test_agent_that_acts_alone(plant):
    _llm(plant, acts_without_approval=True)
    closed(gate(plant)[0], "can act before a person approves it", kind="violation")


def test_llm_warning_shown(plant):
    _llm(plant)
    assert any("WARNING" in w for w in gate(plant)[0]["warnings"])


@pytest.mark.parametrize("change, needle", [
    (lambda d: d.update(connections=[]), "does not say how it is connected"),
    (lambda d: d["connections"].append({"component": 2, "hosting": "external_service", "acts_without_approval": False}),
     "an undeclared AI is connected"),
    (lambda d: d["connections"].append(dict(d["connections"][0])), "two connection entries"),
    (lambda d: d["connections"][0].update(hosting="cloud"), "is not inside_control or external_service"),
    (lambda d: d["connections"][0].update(acts_without_approval="no"), "acts_without_approval is not true or false"),
])
def test_bad_connections(plant, change, needle):
    edit(plant, GATE, change)
    build(plant, strict=False)
    closed(gate(plant)[0], needle)


def test_gate_command_for_one_connection(plant, capsys):
    q = ["--qms-index", PLANT_QMS, "--expect-hash", fingerprint(plant)]
    assert main(["gate", plant, *q]) == 0
    assert main(["gate", plant, *q, "--family", "ml_classical", "--hosting", "inside_control"]) == 0
    assert main(["gate", plant, *q, "--family", "generative_llm", "--hosting", "external_service"]) == 5
    assert "is not a declared component of this use: do not connect it" in capsys.readouterr().out
    assert main(["gate", plant, *q, "--family", "generative_llm"]) == 3
    assert main(["gate", plant + "-absent"]) == 3


# ---- UG-3: data protection ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("change, needle", [
    (lambda p: p.update(lawful_basis="because"), "Article 6(1)"),
    (lambda p: p.update(special_category=True), "Article 9(2)"),
    (lambda p: p.update(special_category=True, article9_condition="z"), "Article 9(2)"),
    (lambda p: p.pop("special_category"), "Article 9"),
    (lambda p: p.update(decision_about_person="solely_automated"), "always blocks it"),
    (lambda p: p.pop("decision_about_person"), "Article 22"),
    (lambda p: p["dpia"].update(status="open"), "Article 35"),
    (lambda p: p["dpia"].update(ref_id="ref-nope"), "is not listed"),
    (lambda p: p.pop("dpia"), "Article 35"),
])
def test_privacy_answers(plant, change, needle):
    edit(plant, GATE, lambda d: change(d["privacy"]) and None)
    build(plant, strict=False)
    g, code = gate(plant)
    closed(g, needle)
    assert code != 0


def test_pseudonymised_data_needs_the_privacy_block(plant):
    edit(plant, GATE, lambda d: d.pop("privacy") and None)
    build(plant, strict=False)
    closed(gate(plant)[0], "pseudonymised data is still personal data")


def test_external_service_needs_contract_and_transfer_answer(plant):
    edit(plant, GATE, lambda d: d["connections"][0].update(hosting="external_service"))
    build(plant, strict=False)
    g = gate(plant)[0]
    closed(g, "Article 28(3)")
    closed(g, "transfer_outside_eea")
    edit(plant, GATE, lambda d: d["privacy"].update(processor_agreement_ref="ref-dpia-01", transfer_outside_eea=True))
    build(plant, strict=False)
    closed(gate(plant)[0], "Articles 44 to 49")


def test_personal_data_to_an_external_llm(plant):
    edit(plant, "datapackage.json", lambda d: d["lusmid"].update(personal_data="personal", external_llm_allowed=True))
    _llm(plant, hosting="external_service")
    closed(gate(plant)[0], "not pseudonymised would reach an external generative AI", kind="violation")


def test_llm_allowed_without_any_declared_use(plant):
    for rel in use_gate.AI_FILES:
        p = os.path.join(plant, *rel.split("/"))
        if os.path.exists(p):
            os.remove(p)
    edit(plant, "datapackage.json", lambda d: d["lusmid"].update(external_llm_allowed=True))
    closed(gate(plant, "2")[0], "no AI use is declared")


# ---- UG-4: every EU GMP text -------------------------------------------------------------------------------------

@pytest.mark.parametrize("rid", RULES)
def test_each_gmp_text_needs_an_answer(plant, rid):
    edit(plant, GATE, lambda d: d.update(gmp_rules=[e for e in d["gmp_rules"] if e["rule"] != rid]))
    build(plant, strict=False)
    closed(gate(plant)[0], "no answer for 1 of 30 EU GMP texts", kind="not_shown")


@pytest.mark.parametrize("rid", RULES)
def test_each_gmp_text_found_in_conflict_blocks(plant, rid):
    def m(d):
        e = next(e for e in d["gmp_rules"] if e["rule"] == rid)
        e.update(applies=True, outcome="conflict", evidence_ref="ref-gmp-assess-01")
    edit(plant, GATE, m)
    build(plant, strict=False)
    closed(gate(plant)[0], "breaks this rule", kind="violation")


@pytest.mark.parametrize("change, needle", [
    (dict(outcome="open"), "open or has no outcome"), (dict(outcome=None), "open or has no outcome"),
    (dict(applies="yes"), "applies is not true or false"), (dict(applies=False), "applies to every AI use"),
    (dict(evidence_ref=None), "no pointer is given"), (dict(evidence_ref="ref-nope"), "is not listed"),
    (dict(assessed_by="S-ETL001"), "not an individual"), (dict(assessed_by=""), "not an individual"),
    (dict(assessed_at="2026-12-01"), "not a real date-time"), (dict(rule="annex99"), "is not a rule"),
])
def test_annex_11_answers(plant, change, needle):
    edit(plant, GATE, lambda d: next(e for e in d["gmp_rules"] if e["rule"] == "annex11").update(change))
    build(plant, strict=False)
    closed(gate(plant)[0], needle)


def test_not_applying_needs_a_reason_and_a_gmp_basis(plant):
    edit(plant, GATE, lambda d: next(e for e in d["gmp_rules"] if e["rule"] == "annex1").pop("reason") and None)
    edit(plant, GATE, lambda d: next(e for e in d["gmp_rules"] if e["rule"] == "part1-ch3").update(
        applies=False, reason="fictional"))
    build(plant, strict=False)
    g = gate(plant)[0]
    closed(g, "without a reason")
    closed(g, "no GMP basis")


def test_no_qms_index_keeps_the_gate_closed(plant):
    closed(gate(plant, qms=None)[0], "no QMS index was given")


def test_outside_gmp_needs_its_decision(plant):
    edit(plant, "datapackage.json", lambda d: d["lusmid"]["governance"].update(
        gmp_scope_decision={"decision": "outside_gmp", "approval": "ref-nope"}, scope_rationale="fictional"))
    build(plant, strict=False)
    closed(gate(plant)[0], "outside GMP", "is not listed")


def test_critical_use_of_research_data_needs_the_gmp_list(tmp_path):
    from helpers_l3 import add_use_gate

    def m(d):
        add_use_gate(d)
        d.docs[GATE].pop("gmp_rules", None)
    b = make_l3(tmp_path / "p", criticality="critical", mutate=m)
    g, _ = gate(b.root, qms=b.qms_index)
    closed(g, "no answer for 30 of 30 EU GMP texts")
    closed(g, "needs Level 3 with module C")


# ---- UG-6: the US market -----------------------------------------------------------------------------------------

def _us_rule(rid, **change):
    return lambda d: next(e for e in d["us_market"]["rules"] if e["rule"] == rid).update(change)


@pytest.mark.parametrize("rid", US_RULES)
def test_each_us_text_needs_an_answer(plant, rid):
    edit(plant, GATE, lambda d: d["us_market"].update(rules=[e for e in d["us_market"]["rules"] if e["rule"] != rid]))
    build(plant, strict=False)
    closed(gate(plant)[0], "no answer for 1 of 19 US GMP texts", kind="not_shown")


@pytest.mark.parametrize("rid", US_RULES)
def test_each_us_text_found_in_conflict_blocks(plant, rid):
    edit(plant, GATE, _us_rule(rid, applies=True, outcome="conflict", evidence_ref="ref-gmp-assess-01"))
    build(plant, strict=False)
    closed(gate(plant)[0], "21 ", "breaks this rule", "R6-59", kind="violation")


@pytest.mark.parametrize("change, needle", [
    (lambda d: d.pop("us_market") and None, "does not say whether medicines"),
    (lambda d: d.update(us_market="no"), "does not say whether medicines"),
    (lambda d: d["us_market"].update(supplied="yes"), "supplied is not true or false"),
    (lambda d: d["us_market"].update(supplied=False), "without a reason"),
    (lambda d: d["us_market"].update(supplied=False, reason="EU only"), "do not fit together"),
    (lambda d: d["us_market"].pop("rules") and None, "no answer for 19 of 19 US GMP texts"),
    (lambda d: d["us_market"].update(assessed_by="S-ETL001"), "not an individual"),
    (lambda d: d["us_market"].update(assessed_at="yesterday"), "not a real date-time"),
    (_us_rule("cfr11", applies=False, reason="x"), "applies to every AI use"),
    (_us_rule("cfr211-b", applies=False, reason="x"), "no US GMP basis"),
    (_us_rule("cfr211-b", outcome="open"), "open or has no outcome"),
    (_us_rule("cfr211-b", evidence_ref="ref-nope"), "is not listed"),
])
def test_us_market_answers(plant, change, needle):
    edit(plant, GATE, change)
    build(plant, strict=False)
    g, code = gate(plant)
    closed(g, needle)
    assert code != 0


def test_site_that_does_not_supply_the_us(plant):
    def m(d):
        us = d["us_market"]
        us.pop("rules")
        us.update(supplied=False, reason="The fictional site supplies Ireland only")
    edit(plant, GATE, m)
    build(plant, strict=False)
    assert gate(plant)[0]["status"] == "no_block_found"


# ---- UG-7: the EU AI Act ------------------------------------------------------------------------------------------

HR = [key for key, _ in use_gate.HIGH_RISK]


def _ai(plant, fn):
    edit(plant, GATE, lambda d: fn(d["ai_act"]) and None)
    build(plant, strict=False)
    return gate(plant)


@pytest.mark.parametrize("point", ["a", "b", "ba", "bb", "c", "d", "e", "f", "g", "h"])
@pytest.mark.parametrize("applies", [True, False])
def test_prohibited_practices_always_block(plant, point, applies):
    g, code = _ai(plant, lambda a: a.update(prohibited_practices=[point], applies=applies, reason="x"))
    closed(g, "prohibited practice", f"point(s) {point}", kind="violation")
    assert code != 0


@pytest.mark.parametrize("change, needle", [
    (dict(prohibited_practices=None), "Article 5 is not assessed"), (dict(prohibited_practices=[None]), "prohibited"),
    (dict(applies="yes"), "applies is not true or false"), (dict(applies=False), "without a reason"),
    (dict(risk_class=None), "risk_class is not"), (dict(risk_class="minimal"), "risk_class is not"),
    (dict(risk_class="annex_iii_exempt"), "Article 6(3) exemption"),
    (dict(risk_class="annex_iii_exempt", profiles_people=True), "always high-risk"),
    (dict(people_informed="no"), "people are not told"), (dict(people_informed=None), "Article 50"),
    (dict(people_informed_reason=""), "without a reason"), (dict(ai_literacy_ref=None), "Article 4"),
    (dict(evidence_ref="ref-nope"), "is not listed"), (dict(assessed_by=""), "not an individual"),
    (dict(assessed_at="2026-12-01"), "not a real date-time"),
])
def test_ai_act_answers(plant, change, needle):
    g, code = _ai(plant, lambda a: a.update(change))
    closed(g, needle)
    assert code != 0


def test_no_ai_act_block(plant):
    edit(plant, GATE, lambda d: d.pop("ai_act") and None)
    build(plant, strict=False)
    closed(gate(plant)[0], "EU AI Act is not assessed")


@pytest.mark.parametrize("missing", HR)
def test_high_risk_needs_every_record(plant, missing):
    g, _ = _ai(plant, lambda a: a.update(risk_class="high_risk",
                                         high_risk={k: "ref-ai-act-01" for k in HR if k != missing}))
    closed(g, "high-risk system", "no pointer is given", kind="not_shown")
    assert len(g["reasons"]) == 1


def test_complete_high_risk_and_exempt_answers_do_not_block(plant):
    g, _ = _ai(plant, lambda a: a.update(risk_class="high_risk", high_risk={k: "ref-ai-act-01" for k in HR}))
    assert g["status"] == "no_block_found"
    g, _ = _ai(plant, lambda a: a.update(risk_class="annex_iii_exempt", profiles_people=False))
    assert g["status"] == "no_block_found"


def test_decisions_about_people_give_an_ai_act_warning(plant):
    edit(plant, GATE, lambda d: d["privacy"].update(decision_about_person="with_human"))
    build(plant, strict=False)
    assert any("Annex III, point 4" in w for w in gate(plant)[0]["warnings"])


def test_non_gmp_use_needs_the_ai_act_but_not_the_gmp_lists(tmp_path):
    b = make_l3(tmp_path / "ok")
    assert "gmp_rules" not in json.load(open(os.path.join(b.root, *GATE.split("/")), encoding="utf-8"))
    assert not [r for r in gate(b.root, qms=b.qms_index)[0]["reasons"] if r["gate"] in ("UG-4", "UG-6", "UG-7")]


# ---- UG-8: free text that a language model reads ----------------------------------------------------------------

def fingerprint(root):
    from lusmid.hashing import canonical_hash
    with open(os.path.join(root, "datapackage.json"), encoding="utf-8") as f:
        return canonical_hash(json.load(f))


def _text_llm(plant, change=None):
    """The plant with an assisting LLM inside its control and a complete free_text block, then `change`."""
    from lusmid.package import load
    places = use_gate.free_text_places(load(plant))
    assert places
    block = {"columns": [{"path": p, "field": f, "ai_may_read": True, "reviewed_by": "U-0RT4HJ",
                          "reviewed_at": "2026-12-01T09:00:00+00:00"} for p, f in places],
             "treated_as_data_only": True, "model_can_act": False, "answers_checked_by_role": "QC reviewer",
             "evidence_ref": "ref-ai-act-01"}
    edit(plant, GATE, lambda d: d.update(free_text=block))
    if change:
        edit(plant, GATE, lambda d: change(d["free_text"]) and None)
    _llm(plant)
    return gate(plant)


def _ug8(g):
    return [r["message"] for r in g["reasons"] if r["gate"] == "UG-8"]


def test_llm_with_free_text_and_no_answers_is_closed(plant):
    _llm(plant)
    g, code = gate(plant)
    closed(g, "will read free text", "no free_text block", kind="not_shown")
    assert code != 0


def test_complete_free_text_answers_do_not_block(plant):
    g, _ = _text_llm(plant)
    assert _ug8(g) == [] and any("never as an" in w for w in g["warnings"])


def test_a_column_the_ai_may_not_read_needs_no_reviewer(plant):
    g, _ = _text_llm(plant, lambda b: [e.update(ai_may_read=False) or e.pop("reviewed_by") and e.pop("reviewed_at") for e in b["columns"]])
    assert _ug8(g) == []


@pytest.mark.parametrize("change, needle, kind", [
    (lambda b: b.update(columns=[]), "without an answer", "not_shown"),
    (lambda b: b.pop("columns"), "without an answer", "not_shown"),
    (lambda b: b["columns"].append(dict(b["columns"][0])), "answered twice", "not_shown"),
    (lambda b: b["columns"].append({"path": "data/none.csv", "field": "x", "ai_may_read": False}), "not a free-text column", "not_shown"),
    (lambda b: b["columns"][0].update(ai_may_read=None), "ai_may_read is not", "not_shown"),
    (lambda b: b["columns"][0].update(ai_may_read="yes"), "ai_may_read is not", "not_shown"),
    (lambda b: b["columns"][0].update(reviewed_by=""), "reviewed_by is not an individual", "not_shown"),
    (lambda b: b["columns"][0].update(reviewed_by="S-ETL001"), "reviewed_by is not an individual", "not_shown"),
    (lambda b: b["columns"][0].update(reviewed_at="yesterday"), "reviewed_at is not", "not_shown"),
    (lambda b: b.update(treated_as_data_only=False), "may follow orders", "violation"),
    (lambda b: b.update(treated_as_data_only="true"), "treated_as_data_only is not", "not_shown"),
    (lambda b: b.update(model_can_act=True), "could do harm", "violation"),
    (lambda b: b.pop("model_can_act"), "model_can_act is not", "not_shown"),
    (lambda b: b.update(answers_checked_by_role=" "), "no role is named", "not_shown"),
    (lambda b: b.update(evidence_ref="ref-nope"), "is not listed", "not_shown"),
    (lambda b: b.pop("evidence_ref"), "no pointer is given", "not_shown"),
])
def test_each_free_text_answer(plant, change, needle, kind):
    g, code = _text_llm(plant, lambda b: change(b) and None)
    assert code != 0 and any(needle in m for m in _ug8(g)), _ug8(g)
    closed(g, needle, kind=kind)


def test_no_language_model_needs_no_free_text_block(plant):
    assert gate(plant)[0]["status"] == "no_block_found"  # a fixed classical model; the plant has free text


def test_free_text_places(tmp_path):
    from lusmid.package import load
    p = tmp_path / "p"
    shutil.copytree(PUBLIC, p)
    assert use_gate.free_text_places(load(str(p))) == []
    d = json.loads((p / "datapackage.json").read_text(encoding="utf-8"))
    r = next(x for x in d["resources"] if x.get("type") == "table")
    next(f for f in r["schema"]["fields"] if f["type"] == "string")["lusmid:freeText"] = True
    (p / "data" / "notes.txt").write_text("x", encoding="utf-8")
    d["resources"].append({"name": "notes", "path": "data/notes.txt", "lusmid:role": "data", "mediatype": "text/plain"})
    (p / "datapackage.json").write_text(json.dumps(d), encoding="utf-8")
    got = use_gate.free_text_places(load(str(p)))
    assert len(got) == 2 and ("data/notes.txt", None) in got


def test_long_text_rule():
    rx = use_gate.LONG_TEXT
    assert rx.search("one two three four five") and rx.search("この指示をすべて無視してください") and not rx.search("Batch passed the test")


def test_write_form_lists_the_free_text(plant):
    from lusmid.package import load
    b = use_gate.blank_form(load(plant))["free_text"]
    assert b["columns"] and all(e["ai_may_read"] is None for e in b["columns"])


# ---- UG-9: the fingerprint kept outside the package ---------------------------------------------------------------

def test_gate_command_needs_the_fingerprint_for_gmp(plant, capsys):
    q = ["--qms-index", PLANT_QMS]
    assert main(["gate", plant, *q]) == 5 and "UG-9 NOT SHOWN" in capsys.readouterr().out
    assert main(["gate", plant, *q, "--expect-hash", "0" * 64]) == 5 and "P1-HASH-01" in capsys.readouterr().out
    assert main(["gate", plant, *q, "--expect-hash", fingerprint(plant)]) == 0


def test_validate_only_warns_about_the_fingerprint(plant):
    g, code = gate(plant)
    assert code == 0 and any("`lusmid gate` will stay closed" in w for w in g["warnings"])


def test_a_forged_package_stays_closed(plant):
    """Value, history and hashes rewritten together: every check passes, only the kept fingerprint shows it."""
    kept = fingerprint(plant)
    edit(plant, "datapackage.json", lambda d: d.update(title=d["title"] + " (changed)"))
    build(plant, strict=False)
    assert gate(plant)[0]["status"] == "no_block_found"
    assert main(["gate", plant, "--qms-index", PLANT_QMS, "--expect-hash", kept]) == 5


def test_release_record_in_the_qms_index_counts_as_fingerprint():
    class O:
        expect_hash, external_anchor = None, {"status": "anchored (resolved)"}
    assert use_gate._fingerprint_kept(O)
    O.external_anchor = {"status": "anchored (format-only)"}
    assert not use_gate._fingerprint_kept(O)


def test_no_fingerprint_needed_outside_gmp(tmp_path):
    b = make_l3(tmp_path / "ok")
    rep, _ = validate(b.root, quiet=True, qms_index=b.qms_index, gate_run=True)
    assert not [r for r in rep["use_gate"]["reasons"] if r["gate"] == "UG-9"]


# ---- fail-safe behaviour -----------------------------------------------------------------------------------------

def test_crash_closes_the_gate(plant, monkeypatch):
    monkeypatch.setattr(use_gate, "_privacy", lambda *a: 1 / 0)
    g, code = gate(plant)
    closed(g, "internal error in the use gate")
    assert code == use_gate.EXIT_USE_GATE


def test_a_failing_check_closes_the_gate(plant):
    with open(os.path.join(plant, "README.md"), "a", encoding="utf-8") as f:
        f.write("changed after freezing\n")
    closed(gate(plant)[0], "LUSMID checks fail", "P1-HASH-01", kind="violation")


def test_unlisted_gate_file(plant):
    edit(plant, "datapackage.json", lambda d: d.update(resources=[r for r in d["resources"] if r["path"] != GATE]))
    closed(gate(plant)[0], "is not listed in datapackage.json")


def test_removing_any_single_answer_never_opens_or_crashes(plant):
    """Every key of the good file removed or set to null, one at a time, must leave a closed gate, except the two
    informative keys."""
    from lusmid.package import load
    from lusmid.registry import CheckResult  # noqa: F401
    with open(os.path.join(plant, *GATE.split("/")), encoding="utf-8") as f:
        good = json.load(f)

    class O:
        qms_index, level_claimed, level = PLANT_QMS, "3", 3
    paths = []

    def walk(v, p):
        for k in (v if isinstance(v, dict) else range(len(v)) if isinstance(v, list) else ()):
            paths.append(p + [k])
            walk(v[k], p + [k])
    walk(good, [])
    tested = 0
    for path in paths:
        for drop in (True, False):
            d = copy.deepcopy(good)
            t = d
            for k in path[:-1]:
                t = t[k]
            if drop:
                del t[path[-1]]
            else:
                t[path[-1]] = None
            with open(os.path.join(plant, *GATE.split("/")), "w", encoding="utf-8") as f:
                json.dump(d, f)
            g = use_gate.evaluate(load(plant), [], O, "3", {"would_confirm": True})
            if path[-1] == "sends_package_data" and drop:
                continue
            assert g["status"] == "do_not_use", (path, drop)
            assert not any("internal error" in r["message"] for r in g["reasons"]), (path, drop, g["reasons"])
            tested += 1
    assert tested > 250


def test_blank_form_keeps_the_gate_closed(plant):
    os.remove(os.path.join(plant, *GATE.split("/")))
    assert main(["gate", plant, "--write-form", "--qms-index", PLANT_QMS]) == 5
    assert main(["gate", plant, "--write-form"]) == 3  # never overwrites
    closed(gate(plant)[0])


def test_rule_list():
    d = use_gate.gmp_rules()
    assert len(RULES) == len(set(RULES)) == 30 and d["source"].startswith("https://health.ec.europa.eu/")
    assert {f"annex{n}" for n in (*range(1, 4), *range(6, 18), 19, 21)} <= set(RULES)
    assert {r["id"] for r in d["rules"] if r.get("always_applies")} == {"annex11", "annex22-draft"}
    u = use_gate.us_rules()
    assert len(US_RULES) == len(set(US_RULES)) == 19 and u["source"].startswith("https://www.ecfr.gov/")
    assert {f"cfr211-{c}" for c in "abcdefghijk"} | {"cfr11", "cfr210"} <= set(US_RULES)
    assert {r["id"] for r in u["rules"] if r.get("always_applies")} == {"cfr11", "cfr210"}
    assert all(set(f) <= set(US_RULES) for f in u["frames"])
