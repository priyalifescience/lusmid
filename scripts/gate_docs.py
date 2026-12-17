"""Filled evidence/use_gate.json documents for the FICTIONAL fixtures and examples (spec 6.17). The fictional site is an
oral-tablet plant in Ireland; every answer is invented and says nothing about a real site."""
import json
import os

SCHEMA = "https://w3id.org/lusmid/schemas/0.1/use_gate.schema.json"
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "lusmid", "data")


def _load(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as f:
        return json.load(f)["rules"]


RULES, US_RULES = _load("gmp_rules.json"), _load("us_gmp_rules.json")
NOT_APPLYING = {
    "part2": "The fictional site makes no active substances", "part4": "No advanced therapy medicinal products",
    "annex1": "No sterile products", "annex2": "No biological products", "annex3": "No radiopharmaceuticals",
    "annex6": "No medicinal gases", "annex7": "No herbal products", "annex9": "No liquids, creams or ointments",
    "annex10": "No inhalation aerosols", "annex12": "No ionising radiation is used",
    "annex13": "No investigational products", "annex14": "No products from human blood or plasma",
    "us-active-ingredients": "The fictional site makes no active substances", "cfr212": "No PET drugs",
    "cfr213": "No medical gases", "cfr4": "No combination products", "cfr600-680": "No biological products",
    "cfr1271": "No cell or tissue products",
    "annex17": "No real time release testing or parametric release", "annex21": "Nothing is imported",
}


def _answers(rules, who, ref, at):
    return [{"rule": r["id"], "applies": False, "reason": NOT_APPLYING[r["id"]], "assessed_by": who, "assessed_at": at}
            if r["id"] in NOT_APPLYING else
            {"rule": r["id"], "applies": True, "outcome": "no_conflict_found", "evidence_ref": ref, "assessed_by": who,
             "assessed_at": at} for r in rules]


def filled(components, gmp=False, who=None, ref=None, at="2026-12-01T09:00:00+00:00", privacy=None, us=True,
           ai_act_ref=None):
    """Every component runs inside the site's control and never acts without approval. The site also supplies the US
    (`us=False`: it does not)."""
    doc = {"$schema": SCHEMA, "connections": [
        {"component": i, "hosting": "inside_control", "acts_without_approval": False, "sends_package_data": False}
        for i in range(1, components + 1)]}
    if privacy:
        doc["privacy"] = privacy
    if gmp:
        doc["gmp_rules"] = _answers(RULES, who, ref, at)
        doc["us_market"] = ({"supplied": True, "assessed_by": who, "assessed_at": at,
                             "rules": _answers(US_RULES, who, ref, at)} if us else
                            {"supplied": False, "reason": "The fictional site supplies Ireland only",
                             "assessed_by": who, "assessed_at": at})
    ai = ai_act_ref or ref
    doc["ai_act"] = {"applies": True, "prohibited_practices": [], "risk_class": "not_high_risk",
                     "people_informed": "not_needed",
                     "people_informed_reason": "Only trained staff see the output, inside a system labelled as AI",
                     "ai_literacy_ref": ai, "assessed_by": who, "assessed_at": at, "evidence_ref": ai}
    return doc
