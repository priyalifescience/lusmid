"""The use gate (spec 6.17, R6-52 to R6-62): may data of this package be used with the declared AI?

Fail-safe: the gate starts closed (`do_not_use`) and opens only when nothing blocks it. Anything missing, unknown,
unreadable or crashed keeps it closed. An open gate (`no_block_found`) is no approval and no statement that a GMP or
data-protection rule is met: the tool reads what the site declared, QA decides. The result is the `use_gate` block of
the report. The gate runs at every claimed level, so a Level 1 or 2 claim cannot hide an AI use.

Reason kinds: `violation` (a declared fact breaks a rule) and `not_shown` (an answer is missing or not resolved).
Both close the gate.
"""
import functools
import json
import os
import re

from . import level2, level3, schemas

USE_GATE = "evidence/use_gate.json"
DO_NOT_USE, NO_AI, OPEN = "do_not_use", "no_ai_use_declared", "no_block_found"
EXIT_USE_GATE = 5
AI_FILES = (level3.INTENDED_USE, USE_GATE, level3.MODEL_BINDINGS, level3.HITL_LOG, level3.MONITORING_BASELINE,
            "evidence/predictions.parquet")
EXTERNAL, INSIDE = "external_service", "inside_control"
GENERATIVE = ("generative_llm", "generative_media")
TEXT = {
    DO_NOT_USE: "DO NOT USE: data of this package must not be used with, or connected to, this AI. Every reason below "
                "must be solved first.",
    NO_AI: "NOT CLEARED FOR AI: no AI use is declared. Do not connect an LLM or any other AI to this package until the "
           "use is declared and this gate finds no block.",
    OPEN: "No blocking rule was found in what the package declares. This is not an approval and not a statement that "
          "any GMP or data-protection rule is met: QA decides before use.",
}
TEXT_WARNING = ("WARNING: this package holds free text, and a language model will read it. Treat every text as data, never as an "
                "instruction: the wording check (P1-SEC-01) knows common tricks only and misses others. Give the model no power to "
                "send, change or approve anything, and let a person compare every answer with the source (R6-61).")
LLM_WARNING = ("WARNING: a large language model or other generative AI is part of this use. It must never decide a "
               "critical GMP step, and a qualified person is responsible for every output (Annex 22 draft, July 2025, "
               "s.1).")


@functools.lru_cache(maxsize=None)
def _rules(name):
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", name), encoding="utf-8") as f:
        return json.load(f)


def gmp_rules():
    return _rules("gmp_rules.json")


def us_rules():
    return _rules("us_gmp_rules.json")


def _text(v):
    return isinstance(v, str) and bool(v.strip())


class _Reasons(list):
    def add(self, gate, kind, message):
        self.append({"gate": gate, "kind": kind, "message": message})


def _gmp_use(pkg):
    """True unless the package shows that the use is outside GMP. A gmp_record without a readable decision counts as
    GMP."""
    gov = pkg.lusmid.get("governance")
    sd = gov.get("gmp_scope_decision") if isinstance(gov, dict) else None
    decision = sd.get("decision") if isinstance(sd, dict) else None
    if pkg.exists(level3.INTENDED_USE) and level3.is_critical(pkg):
        return True  # a critical use is a GMP use, whatever the record class of the data
    if pkg.record_class in ("public_reference", "research"):
        return decision == "in_gmp"
    return decision != "outside_gmp"


def _personal_fields(pkg):
    n = 0
    from . import tables
    for r in pkg.resources:
        try:
            sch = tables.table_schema(pkg, r)
        except Exception:  # noqa: BLE001 - an unreadable schema is reported by P1-DP-01
            continue
        for f in (sch.get("fields") if isinstance(sch, dict) and isinstance(sch.get("fields"), list) else []):
            n += isinstance(f, dict) and bool(f.get("lusmid:personal"))
    return n


def _ref(pkg, opts, out, gate, label, rid):
    """A pointer must be listed in evidence/refs.json and resolve in the QMS index."""
    if not _text(rid):
        out.add(gate, "not_shown", f"{label}: no pointer is given")
        return
    if rid.strip() not in level2.refs(pkg)[0]:
        out.add(gate, "not_shown", f"{label}: pointer {rid!r} is not listed in {level2.REFS}")
        return
    status, probs = level2.resolve_ref_id(pkg, opts, rid.strip(), require_active=True)
    if status == "no-index":
        out.add(gate, "not_shown", f"{label}: pointer {rid!r} cannot be resolved, no QMS index was given (--qms-index)")
    elif status != "resolved":
        out.add(gate, "not_shown", f"{label}: pointer {rid!r} does not resolve: {'; '.join(probs[:2])}")


def _models(pkg, opts, out):
    """UG-1: the model rules of 6.13.1, at every claimed level."""
    from .checks import l3_use
    iu, probs = level3.intended_use(pkg)
    if not isinstance(iu, dict):
        out.add("UG-1", "not_shown", f"the AI use is not described: {probs[0] if probs else level3.INTENDED_USE} (R6-53)")
        return
    for func in (l3_use.int_03, l3_use.int_04, l3_use.int_05):
        for f in func(pkg, opts) or []:
            if f.severity == "E":
                out.add("UG-1", "violation", f.message)


def _connections(pkg, gate, out):
    """UG-2: how each component is connected. Returns (any external, any generative)."""
    rules = level3.model_rules(pkg)[1]
    comps = level3.model_components(pkg) or []
    entries = gate.get("connections") if isinstance(gate, dict) else None
    entries = entries if isinstance(entries, list) else []
    by_no, external = {}, False
    for e in entries:
        n = e.get("component") if isinstance(e, dict) else None
        if not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= len(comps):
            out.add("UG-2", "violation", f"{USE_GATE} connects component {n!r}, which {level3.INTENDED_USE} does not "
                                         f"declare: an undeclared AI is connected (R6-54)")
        elif n in by_no:
            out.add("UG-2", "not_shown", f"component {n} has two connection entries (R6-54)")
        else:
            by_no[n] = e
    critical = level3.is_critical(pkg)
    allowed = pkg.lusmid.get("external_llm_allowed")
    restricted = pkg.access != "public"
    generative = False
    for i, c in enumerate(comps, start=1):
        name, cls = level3.describe_component(i, c), level3.component_class(c, rules)
        fam = c.get("model_family") if isinstance(c, dict) else None
        gen = fam in GENERATIVE or cls == "generative"
        generative = generative or gen
        e = by_no.get(i)
        if e is None:
            external = True
            out.add("UG-2", "not_shown", f"{name}: {USE_GATE} does not say how it is connected, so it is read as an "
                                         f"external service that acts without approval (R6-54)")
            continue
        host, acts = e.get("hosting"), e.get("acts_without_approval")
        if host not in (EXTERNAL, INSIDE):
            out.add("UG-2", "not_shown", f"{name}: hosting {host!r} is not inside_control or external_service (R6-54)")
        if host != INSIDE:
            external = True
            if gen and allowed is not True and (restricted or allowed is False):
                out.add("UG-2", "violation", f"{name} runs at an external service, but lusmid.external_llm_allowed is "
                                             f"{json.dumps(allowed)}: the data must not be sent to it (R13-08, R6-54)")
        if not isinstance(acts, bool):
            out.add("UG-2", "not_shown", f"{name}: acts_without_approval is not true or false (R6-54)")
        elif acts and (gen or cls is None or cls in rules["classes_needing_hitl"]
                       or (critical and cls != "static_deterministic")):
            out.add("UG-2", "violation", f"{name} can act before a person approves it. A generative or probabilistic "
                                         f"model, or a dynamic one in a critical use, never acts alone (R6-54)")
    return external, generative


def _privacy(pkg, opts, gate, external, generative, out):
    """UG-3: data protection (GDPR, Regulation (EU) 2016/679)."""
    pd, marked = pkg.lusmid.get("personal_data"), _personal_fields(pkg)
    if pd == "none" and not marked:
        return
    if pd == "none":
        out.add("UG-3", "violation", f"personal_data is none, but {marked} field(s) are marked lusmid:personal (R13-04)")
    elif pd not in ("pseudonymised", "personal"):
        out.add("UG-3", "not_shown", "personal_data is not declared, so it is read as personal (R13-04)")
    p = gate.get("privacy") if isinstance(gate, dict) else None
    if not isinstance(p, dict):
        out.add("UG-3", "not_shown", f"the package holds personal data (pseudonymised data is still personal data) and "
                                     f"{USE_GATE} has no privacy block (R6-55)")
        p = {}
    else:
        if p.get("lawful_basis") not in ("consent", "contract", "legal_obligation", "vital_interests", "public_task",
                                         "legitimate_interests"):
            out.add("UG-3", "violation", "no lawful basis of GDPR Article 6(1) is declared (R6-55)")
        sc = p.get("special_category")
        if not isinstance(sc, bool):
            out.add("UG-3", "not_shown", "special_category is not true or false (GDPR Article 9) (R6-55)")
        elif sc and p.get("article9_condition") not in tuple("abcdefghij"):
            out.add("UG-3", "violation", "special-category data (for example health data) without a condition of GDPR "
                                         "Article 9(2) (R6-55)")
        d = p.get("decision_about_person")
        if d == "solely_automated":
            out.add("UG-3", "violation", "a decision about a person is made by automated processing alone. GDPR Article "
                                         "22 allows this only in narrow cases; LUSMID always blocks it (R6-55)")
        elif d not in ("none", "with_human"):
            out.add("UG-3", "not_shown", "decision_about_person is not none, with_human or solely_automated (GDPR "
                                         "Article 22) (R6-55)")
        dpia = p.get("dpia") if isinstance(p.get("dpia"), dict) else {}
        if dpia.get("status") not in ("done", "not_required"):
            out.add("UG-3", "not_shown", "the data protection impact assessment (GDPR Article 35) is open or missing "
                                         "(R6-55)")
        else:
            _ref(pkg, opts, out, "UG-3", "data protection impact assessment, or the decision that none is needed (GDPR "
                                         "Article 35)", dpia.get("ref_id"))
        if external:
            _ref(pkg, opts, out, "UG-3", "external service: contract with the processor (GDPR Article 28(3))",
                 p.get("processor_agreement_ref"))
            t = p.get("transfer_outside_eea")
            if not isinstance(t, bool):
                out.add("UG-3", "not_shown", "transfer_outside_eea is not true or false (GDPR Chapter V) (R6-55)")
            elif t:
                _ref(pkg, opts, out, "UG-3", "transfer outside the EEA: basis (GDPR Articles 44 to 49)",
                     p.get("transfer_basis_ref"))
    if external and generative and pd != "pseudonymised":
        out.add("UG-3", "violation", "personal data that is not pseudonymised would reach an external generative AI "
                                     "(R13-05, R6-55)")


def _who_when(pkg, gate_no, title, e, out, req):
    who, at = e.get("assessed_by"), e.get("assessed_at")
    if not _text(who) or level2.individual_id(pkg, who):
        out.add(gate_no, "not_shown", f"{title}: assessed_by is not an individual person's ID ({req})")
    if not _text(at) or level2.parse_datetime(at) is None:
        out.add(gate_no, "not_shown", f"{title}: assessed_at is not a real date-time with offset ({req})")


def _answers(pkg, opts, entries, data, file, group, gate_no, req, no_frame, out):
    """One answer for every text of a rule list (UG-4 and UG-6)."""
    known = {r["id"]: r for r in data["rules"]}
    answers = {}
    for e in entries if isinstance(entries, list) else []:
        rid = e.get("rule") if isinstance(e, dict) else None
        if not isinstance(rid, str) or rid not in known:
            out.add(gate_no, "not_shown", f"{group}: {rid!r} is not a rule of data/{file} ({req})")
        elif rid in answers:
            out.add(gate_no, "not_shown", f"{known[rid]['title']}: answered twice ({req})")
        else:
            answers[rid] = e
    missing = [r["title"].split(":")[0] for r in data["rules"] if r["id"] not in answers]
    if missing:
        out.add(gate_no, "not_shown", f"no answer for {len(missing)} of {len(known)} {group}: {', '.join(missing)} "
                                      f"({req})")
    applied = set()
    for rid, e in answers.items():
        title, ap = known[rid]["title"], e.get("applies")
        _who_when(pkg, gate_no, title, e, out, req)
        if ap is True:
            applied.add(rid)
            o = e.get("outcome")
            if o == "conflict":
                out.add(gate_no, "violation", f"{title}: the site's own assessment found that the AI use breaks this rule "
                                              f"({req})")
            elif o != "no_conflict_found":
                out.add(gate_no, "not_shown", f"{title}: the assessment is open or has no outcome ({req})")
            else:
                _ref(pkg, opts, out, gate_no, f"{title}: assessment record", e.get("evidence_ref"))
        elif ap is False:
            if known[rid].get("always_applies"):
                out.add(gate_no, "violation", f"{title}: marked as not applying, but it applies to every AI use of GMP "
                                              f"data ({req})")
            elif not _text(e.get("reason")):
                out.add(gate_no, "not_shown", f"{title}: marked as not applying without a reason ({req})")
        else:
            out.add(gate_no, "not_shown", f"{title}: applies is not true or false ({req})")
    if answers and not missing and not any(set(f) <= applied for f in data["frames"]):
        out.add(gate_no, "not_shown", f"{no_frame} ({req})")


def _gmp(pkg, opts, gate, out):
    """UG-4: an answer for every EU GMP text (data/gmp_rules.json)."""
    _answers(pkg, opts, gate.get("gmp_rules") if isinstance(gate, dict) else None, gmp_rules(), "gmp_rules.json",
             "EU GMP texts", "UG-4", "R6-56",
             "none of Part I (all nine chapters), Part II or Part IV is marked as applying, so no GMP basis is declared", out)


def _us(pkg, opts, gate, out):
    """UG-6: medicines for the US market need an answer for every US GMP text (data/us_gmp_rules.json)."""
    us = gate.get("us_market") if isinstance(gate, dict) else None
    if not isinstance(us, dict):
        out.add("UG-6", "not_shown", f"{USE_GATE} does not say whether medicines made under these records are for the US "
                                     f"market (R6-59)")
        return
    _who_when(pkg, "UG-6", "US market", us, out, "R6-59")
    supplied = us.get("supplied")
    if supplied is False:
        if not _text(us.get("reason")):
            out.add("UG-6", "not_shown", "US market: marked as not supplied without a reason (R6-59)")
        if us.get("rules"):
            out.add("UG-6", "not_shown", "US market: marked as not supplied, but US rules are answered; the two do not "
                                         "fit together (R6-59)")
        return
    if supplied is not True:
        out.add("UG-6", "not_shown", "US market: supplied is not true or false, so the US rules are read as applying "
                                     "(R6-59)")
    _answers(pkg, opts, us.get("rules"), us_rules(), "us_gmp_rules.json", "US GMP texts", "UG-6", "R6-59",
             "none of Part 211 (Subparts A, B and J), active ingredients, Part 212, Part 213 or Part 1271 is marked as "
             "applying, so no US GMP basis is declared", out)


HIGH_RISK = (("conformity_ref", "conformity assessment and EU declaration of conformity (Articles 43 and 47)"),
             ("oversight_ref", "use under the instructions, with human oversight (Article 26(1) and (2))"),
             ("input_data_ref", "relevant and representative input data (Article 26(4))"),
             ("monitoring_ref", "monitoring of operation (Article 26(5))"),
             ("logs_ref", "logs kept for at least six months (Article 26(6))"),
             ("workers_informed_ref", "workers and their representatives informed (Article 26(7))"))


def _ai_act(pkg, opts, gate, out, warnings):
    """UG-7: EU AI Act, Regulation (EU) 2024/1689, for every declared AI use."""
    a = gate.get("ai_act") if isinstance(gate, dict) else None
    if not isinstance(a, dict):
        out.add("UG-7", "not_shown", f"{USE_GATE} has no ai_act block: the EU AI Act is not assessed (R6-60)")
        return
    _who_when(pkg, "UG-7", "EU AI Act", a, out, "R6-60")
    _ref(pkg, opts, out, "UG-7", "EU AI Act: assessment record", a.get("evidence_ref"))
    pp = a.get("prohibited_practices")
    if not isinstance(pp, list):
        out.add("UG-7", "not_shown", "EU AI Act: prohibited_practices is not a list, so Article 5 is not assessed (R6-60)")
    elif pp:
        out.add("UG-7", "violation", f"EU AI Act: the use is a prohibited practice, Article 5(1) point(s) "
                                     f"{', '.join(str(x) for x in pp)}. LUSMID always blocks it (R6-60)")
    applies = a.get("applies")
    if applies is False:
        if not _text(a.get("reason")):
            out.add("UG-7", "not_shown", "EU AI Act: marked as not applying without a reason (R6-60)")
        return
    if applies is not True:
        out.add("UG-7", "not_shown", "EU AI Act: applies is not true or false, so it is read as applying (R6-60)")
    _ref(pkg, opts, out, "UG-7", "EU AI Act: AI literacy of the people who use the system (Article 4)",
         a.get("ai_literacy_ref"))
    risk = a.get("risk_class")
    if risk == "high_risk":
        hr = a.get("high_risk") if isinstance(a.get("high_risk"), dict) else {}
        for key, label in HIGH_RISK:
            _ref(pkg, opts, out, "UG-7", f"EU AI Act, high-risk system: {label}", hr.get(key))
    elif risk == "annex_iii_exempt":
        if a.get("profiles_people") is not False:
            out.add("UG-7", "violation" if a.get("profiles_people") is True else "not_shown",
                    "EU AI Act: the Article 6(3) exemption is claimed, but the system profiles people or the answer is "
                    "missing. A system of Annex III that profiles people is always high-risk (R6-60)")
    elif risk != "not_high_risk":
        out.add("UG-7", "not_shown", "EU AI Act: risk_class is not high_risk, annex_iii_exempt or not_high_risk "
                                     "(Article 6) (R6-60)")
    p = gate.get("privacy")
    if risk == "not_high_risk" and isinstance(p, dict) and p.get("decision_about_person") not in (None, "none"):
        warnings.append("The use takes part in decisions about people, but is declared not high-risk under the EU AI Act. "
                        "Check Annex III, point 4 (employment and workers' management), with a lawyer.")
    told = a.get("people_informed")
    if told == "no":
        out.add("UG-7", "violation", "EU AI Act: people are not told that they deal with an AI or with AI-made content "
                                     "(Article 50) (R6-60)")
    elif told == "not_needed":
        if not _text(a.get("people_informed_reason")):
            out.add("UG-7", "not_shown", "EU AI Act: informing people is marked as not needed without a reason (Article "
                                         "50) (R6-60)")
    elif told != "yes":
        out.add("UG-7", "not_shown", "EU AI Act: people_informed is not yes, not_needed or no (Article 50) (R6-60)")


def _evidence(pkg, results, claim, level3_block, gmp, out):
    """UG-5: the LUSMID evidence behind the use."""
    failed = sorted(r.check_id for r in results if r.status == "fail")
    if failed:
        out.add("UG-5", "violation", f"LUSMID checks fail: {', '.join(failed)} (R6-57)")
    crashed = sorted(r.check_id for r in results if r.internal_error)
    if crashed:
        out.add("UG-5", "not_shown", f"checks ended in an internal error: {', '.join(crashed)} (R6-57)")
    critical = level3.is_critical(pkg)
    if gmp and critical and claim != "3+C":
        out.add("UG-5", "not_shown", f"the use is critical, or its criticality cannot be read, but the package was "
                                     f"checked at Level {claim}: a critical use needs Level 3 with module C (R4-03, "
                                     f"R6-57)")
    elif gmp and claim not in ("3", "3+C"):
        out.add("UG-5", "not_shown", f"an AI use of GMP data needs the Level 3 checks, but the package was checked at "
                                     f"Level {claim} (R6-57)")
    elif claim in ("3", "3+C") and not failed and not (level3_block or {}).get("would_confirm"):
        out.add("UG-5", "not_shown", f"the Level {claim} evidence is not complete: "
                                     f"{(level3_block or {}).get('reason')} (R6-57)")


def ai_declared(pkg, claim):
    return claim in ("3", "3+C") or any(pkg.exists(f) for f in AI_FILES)


def _result(status, out, warnings):
    return {"status": status, "text": TEXT[status], "reasons": list(out), "warnings": warnings}


def evaluate(pkg, results, opts, claim, level3_block):
    """The `use_gate` block. Never raises: a crash closes the gate."""
    out, warnings = _Reasons(), []
    try:
        if not isinstance(pkg.descriptor, dict):
            out.add("UG-0", "not_shown", "datapackage.json is missing or cannot be read (R6-52)")
            return _result(DO_NOT_USE, out, [])
        gmp = _gmp_use(pkg)
        llm = pkg.lusmid.get("external_llm_allowed") is True
        if not ai_declared(pkg, claim):
            if llm and (gmp or pkg.lusmid.get("personal_data") != "none"):
                out.add("UG-1", "not_shown", "external_llm_allowed is true, but no AI use is declared: GMP or personal "
                                             "data could reach an LLM that nobody assessed (R6-53)")
                return _result(DO_NOT_USE, out, [LLM_WARNING])
            return _result(NO_AI, out, [])
        gate, probs = level2.read_json(pkg, USE_GATE, schemas.USE_GATE_IRI)
        for p in probs[:10]:
            out.add("UG-0", "not_shown", f"{p} (R6-52)")
        if pkg.exists(USE_GATE) and USE_GATE not in {r.get("path") for r in pkg.resources}:
            out.add("UG-0", "not_shown", f"{USE_GATE} is not listed in datapackage.json, so it is not bound to the "
                                         f"package hash (R6-52)")
        _models(pkg, opts, out)
        external, generative = _connections(pkg, gate, out)
        _privacy(pkg, opts, gate, external, generative, out)
        if gmp:
            _gmp(pkg, opts, gate, out)
            _us(pkg, opts, gate, out)
        elif pkg.record_class == "gmp_record":  # a GMP record used outside GMP: the decision itself must be shown
            a = pkg.lusmid["governance"]["gmp_scope_decision"].get("approval")
            _ref(pkg, opts, out, "UG-4", "decision that this use of GMP records is outside GMP (R6-10)",
                 a.get("ref_id") if isinstance(a, dict) else a)
        _ai_act(pkg, opts, gate, out, warnings)
        _evidence(pkg, results, claim, level3_block, gmp, out)
        if generative or llm:
            warnings.insert(0, LLM_WARNING)
        if generative and _free_text(pkg, opts, gate, out) or llm and not generative and free_text_places(pkg):
            warnings.insert(1, TEXT_WARNING)
        if gmp and not _fingerprint_kept(opts):  # R6-62: the gate command closes; a plain validate run says so
            if getattr(opts, "gate_run", False):
                out.add("UG-9", "not_shown", f"{NO_FINGERPRINT} (R6-62)")
            else:
                warnings.append(f"`lusmid gate` will stay closed: {NO_FINGERPRINT} (R6-62).")
        if any(r.check_id == "P2-REL-01" and r.status == "not-run" for r in results) and pkg.record_class == "gmp_record":
            warnings.append("The package is not shown to be released: no GMP use before QA release is verified "
                            "(--verify-release, R6-14).")
        return _result(DO_NOT_USE if out else OPEN, out, warnings)
    except Exception as e:  # noqa: BLE001 - fail-safe: no answer means no use
        out.add("UG-0", "not_shown", f"internal error in the use gate: {type(e).__name__}: {e} (R6-52)")
        return _result(DO_NOT_USE, out, [])


def _blank_answers(data):
    return [{"rule": r["id"], "applies": None, "outcome": "open", "reason": None, "evidence_ref": None,
             "assessed_by": None, "assessed_at": None} for r in data["rules"]]


def blank_form(pkg):
    """A use_gate.json with every question and no answer. It keeps the gate closed until people fill it in."""
    n = len(level3.model_components(pkg) or []) or 1
    return {"$schema": schemas.USE_GATE_IRI,
            "connections": [{"component": i, "hosting": None, "acts_without_approval": None} for i in range(1, n + 1)],
            "privacy": {"lawful_basis": None, "special_category": None, "decision_about_person": None,
                        "dpia": {"status": "open", "ref_id": None}, "transfer_outside_eea": None},
            "gmp_rules": _blank_answers(gmp_rules()),
            "us_market": {"supplied": None, "reason": None, "assessed_by": None, "assessed_at": None,
                          "rules": _blank_answers(us_rules())},
            "ai_act": {"applies": None, "reason": None, "prohibited_practices": None, "risk_class": None,
                       "profiles_people": None, "people_informed": None, "people_informed_reason": None,
                       "ai_literacy_ref": None, "high_risk": {key: None for key, _ in HIGH_RISK}, "assessed_by": None,
                       "assessed_at": None, "evidence_ref": None},
            "free_text": {"columns": [{"path": p, "field": f, "ai_may_read": None, "reviewed_by": None, "reviewed_at": None}
                                      for p, f in free_text_places(pkg)],
                          "treated_as_data_only": None, "model_can_act": None, "answers_checked_by_role": None,
                          "evidence_ref": None}}


LONG_TEXT = re.compile(r"(?:\S+\s+){4}\S|[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]{10}")  # five words; scripts without spaces
TEXT_FILES = (".md", ".txt", ".html", ".xml", ".json", ".jsonl", ".yaml", ".yml", ".pdf", ".docx", ".rtf")


def free_text_places(pkg):
    """[(path, field or None)]: each string column with a value of five words or more, or marked lusmid:freeText, and each
    data file that is a text document (R6-61). lusmid:freeText = false does not take a column off the list."""
    from . import tables
    out = []
    for r, schema in tables.table_resources(pkg):
        t = tables.read(pkg, r)
        for f in (schema.get("fields") or []) if isinstance(schema, dict) else []:
            if isinstance(f, dict) and (f.get("lusmid:freeText") is True or f.get("type") == "string" and not t.error and any(
                    isinstance(v, str) and LONG_TEXT.search(v) for v in t.column(f.get("name")) or [])):
                out.append((r.get("path"), f.get("name")))
    for r in pkg.resources:
        if r.get("lusmid:role") == "data" and not tables.is_table(r) and str(r.get("path", "")).lower().endswith(TEXT_FILES):
            out.append((r.get("path"), None))
    return out


def _free_text(pkg, opts, gate, out):
    """UG-8: a language model will read free text. No word list finds every order hidden in a text, so the site shows that a
    missed one can do no harm (R6-61)."""
    places = free_text_places(pkg)
    if not places:
        return False
    name = lambda p: p[0] + (f"#{p[1]}" if p[1] else "")
    b = gate.get("free_text") if isinstance(gate, dict) else None
    if not isinstance(b, dict):
        shown = ", ".join(name(p) for p in places[:8]) + (f" and {len(places) - 8} more" if len(places) > 8 else "")
        out.add("UG-8", "not_shown", f"a language model will read free text ({shown}), but {USE_GATE} has no free_text block: "
                                     f"which texts it may read, who read them first, and what stops a hidden order (R6-61)")
        return True
    seen = {}
    for e in b.get("columns") if isinstance(b.get("columns"), list) else []:
        key = (e.get("path"), e.get("field")) if isinstance(e, dict) else None
        if key not in places:
            out.add("UG-8", "not_shown", f"free_text names {key!r}, which is not a free-text column or text file of this package "
                                         f"(R6-61)")
        elif key in seen:
            out.add("UG-8", "not_shown", f"{name(key)}: answered twice in free_text (R6-61)")
        else:
            seen[key] = e
    missing = [name(p) for p in places if p not in seen]
    if missing:
        out.add("UG-8", "not_shown", f"free text without an answer whether the AI may read it: {', '.join(missing[:8])}"
                                     f"{f' and {len(missing) - 8} more' if len(missing) > 8 else ''} (R6-61)")
    for key, e in seen.items():
        if e.get("ai_may_read") is True:
            who, at = e.get("reviewed_by"), e.get("reviewed_at")
            if not _text(who) or level2.individual_id(pkg, who):
                out.add("UG-8", "not_shown", f"{name(key)}: reviewed_by is not an individual person's ID: a person reads the text "
                                             f"before the AI does (R6-61)")
            if not _text(at) or level2.parse_datetime(at) is None:
                out.add("UG-8", "not_shown", f"{name(key)}: reviewed_at is not a real date-time with offset (R6-61)")
        elif e.get("ai_may_read") is not False:
            out.add("UG-8", "not_shown", f"{name(key)}: ai_may_read is not true or false (R6-61)")
    for key, good, bad in (("treated_as_data_only", True, "the model may follow orders that it reads in the data"),
                           ("model_can_act", False, "the model can send, change or release something, so an order hidden in a "
                                                    "text could do harm")):
        if not isinstance(b.get(key), bool):
            out.add("UG-8", "not_shown", f"free_text: {key} is not true or false (R6-61)")
        elif b[key] is not good:
            out.add("UG-8", "violation", f"free_text: {bad} (R6-61)")
    if not _text(b.get("answers_checked_by_role")):
        out.add("UG-8", "not_shown", "free_text: no role is named that compares every answer with the source (R6-61)")
    _ref(pkg, opts, out, "UG-8", "free text: record of these protections", b.get("evidence_ref"))
    return True


def _fingerprint_kept(opts):
    """True when this run compared the package with a fingerprint that the site keeps outside it: given with --expect-hash (a
    different one fails P1-HASH-01, so UG-5 closes the gate), or cited by a release record found in the QMS index (R5-38)."""
    anchor = getattr(opts, "external_anchor", None)
    return bool(getattr(opts, "expect_hash", None)) or isinstance(anchor, dict) and anchor.get("status") == "anchored (resolved)"


NO_FINGERPRINT = ("this run did not compare the package with a fingerprint kept in the quality system, so nothing shows that the "
                  "whole package was not replaced. Give --expect-hash, or --qms-index with the release record of this package")


def connection_problem(pkg_path, family, hosting):
    """`lusmid gate --family F --hosting H`: the message when the AI about to be connected is not the declared one."""
    from .package import load
    pkg = load(pkg_path)
    gate, _ = level2.read_json(pkg, USE_GATE, schemas.USE_GATE_IRI)
    entries = gate.get("connections") if isinstance(gate, dict) else None
    host = {e.get("component"): e.get("hosting") for e in entries or [] if isinstance(e, dict)}
    for i, c in enumerate(level3.model_components(pkg) or [], start=1):
        if isinstance(c, dict) and c.get("model_family") == family and host.get(i) == hosting:
            return None
    return f"{family} at {hosting} is not a declared component of this use: do not connect it (R6-58)"
