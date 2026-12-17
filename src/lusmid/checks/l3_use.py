"""Level 3 checks P3-INT-01, P3-INT-02, P3-INT-03, P3-SUB-01 (Stage 3, P32). See build/STAGE3_DESIGN.md.

Spec: clause 4.6 rows, R6-25 (6.13.1), R6-26 (6.13.2), R4-16, R6-13 b, R5-13. Decisions where the spec is silent:
build/spec_issues_P32.md. In short:
- P3-INT-01: the master is a QMS pointer ({ref_id}, listed in evidence/refs.json) or, unless the package is a
  gmp_record whose GMP scope decision is in_gmp, a published hash-bound record {uri, document_id, version, sha256}
  (R4-16). In the in_gmp case the pointer must carry its sha256 (R6-13 b) and resolve in the QMS index; without an
  index the check is not-run (unless it already fails for another reason, P32-3).
- P3-INT-02: the test-plan approval time is the `approved_at` of each evidence/refs.json pointer of kind test_plan,
  else that pointer's QMS index row (P32-5).
- P3-INT-03, P3-INT-04, P3-INT-05 (CODE01-B CC-20; spec 0.1 R6-25a to R6-25e, Table 6.13.1-A, Annex G; owner request
  and decision of 11 Dec 2026): the fail-safe model rules, per model component {model_family, model_class, role},
  read against the pinned baseline (data/model_families.json). P3-INT-03 is E: nothing clears a failing decision
  component (annex22_scope_ref is recorded evidence only). P3-INT-04 is the human-in-the-loop rule (E; W for a
  dynamic component in a non-critical use). P3-INT-05 checks each component against Table 6.13.1-A.
- P3-SUB-01 looks at the split tables (split.json `tables`, else every data table, P32-8).
P40 fixes (build/spec_issues_P40_A.md): outside in_gmp an unresolved master is left to P1-REF-01 and only a
mismatch fails P3-INT-01 (P40-A5); P3-INT-02 reports not-run when a test-plan pointer lacks approved_at and no QMS
index is given, unless it already fails (P40-A9), and fails unreadable acceptance-test times (P40-A2).
"""
import re

from .. import level2, level3, schemas
from ..registry import Finding, NotRun, check

IU = level3.INTENDED_USE
SHA_HEX = re.compile(r"[0-9a-f]{64}")


# ---- shared helpers (also used by checks/l3_data.py) -----------------------------------------------------------

def listed(pkg, ref_id):
    """True when ref_id is a pointer listed in evidence/refs.json (R5-13)."""
    refs_map, _ = level2.refs(pkg)
    return isinstance(ref_id, str) and ref_id.strip() in refs_map


def unlisted_finding(field, ref_id, where, sev="E"):
    return Finding(sev, f"{field} {ref_id!r} is not a pointer listed in {level2.REFS} (R5-13)", where)


def split_tables(pkg):
    """[(resource, schema)] of the split tables: the data tables named in split.json `tables`, else every data
    table (also when split.json is missing or names no known table; P32-8)."""
    tables = level2.data_tables(pkg)
    sp, _ = level3.split(pkg)
    names = sp.get("tables") if isinstance(sp, dict) else None
    if isinstance(names, list):
        chosen = [(r, s) for r, s in tables if r.get("name") in names]
        if chosen:
            return chosen
    return tables


def with_schema(pkg, rel, reader, iri):
    """(data, problems) from a level3 JSON reader with the schema problems recomputed: level2.read_json caches by
    path only and P1-REF-01 reads every evidence JSON without a schema first, so the cached problems can lack the
    schema errors (spec_issues_P32.md P32-1, shared fix proposed; same as l3_model P36-1)."""
    data, probs = reader(pkg)
    if data is None:
        return data, probs
    own = [f"{rel}: {p}: {m}" for p, m in level2.schema_errors(iri, data)]
    return data, list(dict.fromkeys(list(probs) + own))


def _iu_or_finding(pkg, rule):
    """(intended_use dict or None, [Finding]) - a missing or unreadable file is a fail."""
    iu, probs = level3.intended_use(pkg)
    if not isinstance(iu, dict):
        msg = probs[0] if probs else f"{IU} is not a JSON object"
        return None, [Finding("E", f"{msg}; the intended use is required at Level 3 ({rule})", IU)]
    return iu, []


def _gmp_in_scope(pkg):
    gov = pkg.lusmid.get("governance") if isinstance(pkg.lusmid.get("governance"), dict) else {}
    sd = gov.get("gmp_scope_decision") if isinstance(gov.get("gmp_scope_decision"), dict) else {}
    return pkg.record_class == "gmp_record" and sd.get("decision") == "in_gmp"


# ---- P3-INT-01 --------------------------------------------------------------------------------------------

def _published_problems(m):
    """Problems of a published, hash-bound decision record {uri, document_id, version, sha256} (R4-16)."""
    out = []
    for k in ("uri", "document_id", "version"):
        if not (isinstance(m.get(k), str) and m[k].strip()):
            out.append(f"has no {k}")
    s = m.get("sha256")
    if not (isinstance(s, str) and SHA_HEX.fullmatch(s)):
        out.append("has no sha256 of 64 lower-case hex digits")
    return out


def _master_findings(pkg, opts, iu):
    """(findings, needs_index) for the intended-use master (R6-25, R4-16, R6-13 b)."""
    m = iu.get("master")
    where = f"{IU}#master"
    if not isinstance(m, dict) or not m:
        return [Finding("E", "the intended use cites no master (QMS pointer or published decision record) "
                             "(R6-25, R6-13)", where)], False
    gmp_in = _gmp_in_scope(pkg)
    rid = m.get("ref_id")
    if not (isinstance(rid, str) and rid.strip()):
        if gmp_in:
            return [Finding("E", "record_class gmp_record with GMP scope decision in_gmp: the master must be a QMS "
                                 "pointer (ref_id), a published record is not enough (R4-16)", where)], False
        probs = _published_problems(m)
        if probs:
            return [Finding("E", f"the published master record {'; '.join(probs)} (R4-16)", where)], False
        return [], False
    rid = rid.strip()
    if not listed(pkg, rid):
        return [unlisted_finding("master.ref_id", rid, where)], False
    pointer = level2.refs(pkg)[0][rid]
    if gmp_in and not (isinstance(pointer.get("sha256"), str) and SHA_HEX.fullmatch(pointer["sha256"].lower())):
        return [Finding("E", f"master pointer {rid!r} carries no sha256; for a gmp_record in_gmp use the master's "
                             "sha256 must match the QMS index (R6-13 b, R4-16)", f"{level2.REFS}#{rid}")], False
    status, probs = level2.resolve(opts, pointer)
    if status == "resolved":
        return [], False
    if status == "no-index":
        return [], gmp_in
    if not gmp_in and status != "mismatch":
        return [], False  # unresolved outside in_gmp: P1-REF-01 reports it, with or without an index (P40-A5)
    return [Finding("E", f"master pointer {rid!r} does not resolve in the QMS index: {'; '.join(probs[:3])} "
                         f"({'R4-16' if gmp_in else 'R4-16, R13-10'})", where)], False


def _own_problem(p):
    """False for a schema problem inside a model component (P3-INT-05 owns its content, CC-20). A missing or empty
    model_components, or one that is not an array, stays with P3-INT-01 too (the file does not validate, R6-25)."""
    head = f"{IU}: $.model_components"
    return head not in p or f"{head}:" in p


@check("P3-INT-01", "intended_use.json validates, criticality takes an allowed value, and the approval has an "
       "individual sme_approver, a timestamp and a master (R6-25, R4-16)", level=3)
def int_01(pkg, opts):
    iu, out = _iu_or_finding(pkg, "R6-25")
    if iu is None:
        return out
    _, probs = with_schema(pkg, IU, level3.intended_use, schemas.INTENDED_USE_IRI)
    out += level3.findings_from([p for p in probs if _own_problem(p)], "R6-25", IU)
    who = iu.get("sme_approver")
    if isinstance(who, str):
        bad = level2.individual_id(pkg, who)
        why = {"empty": "is empty", "pattern": "does not match lusmid.actor_id_pattern",
               "system": "is a system account, not an individual"}
        if bad:
            out.append(Finding("E", f"sme_approver {who!r} {why[bad]}: the approval needs an individual "
                                    "(pseudonymous) ID (R6-25)", f"{IU}#sme_approver"))
    at = iu.get("approved_at")
    if isinstance(at, str) and level2.parse_datetime(at) is None:
        out.append(Finding("E", f"approved_at {at!r} is not a real RFC 3339 date-time with offset (R6-25)",
                           f"{IU}#approved_at"))
    for field in ("criticality_ref", "risk_assessment_ref"):
        v = iu.get(field)
        if isinstance(v, str) and v.strip() and not listed(pkg, v):
            out.append(unlisted_finding(field, v, f"{IU}#{field}"))
    mf, needs_index = _master_findings(pkg, opts, iu)
    out += mf
    if needs_index and not out:
        raise NotRun("record_class gmp_record with GMP scope decision in_gmp: the intended-use master must resolve "
                     "in the QMS index, and no index was given (--qms-index) (R4-16, R13-10)")
    return out


# ---- P3-INT-02 --------------------------------------------------------------------------------------------

def _test_plan_times(pkg, opts):
    """[(ref_id, aware datetime or None, source, no_index)] for every refs.json pointer of kind test_plan.
    no_index is True when no QMS index was given or it cannot be opened (a missing input, R15-05)."""
    refs_map, _ = level2.refs(pkg)
    index, _p, missing = level2.qms_index(opts)
    no_index = index is None and bool(missing)
    out = []
    for rid, p in refs_map.items():
        if p.get("kind") != "test_plan":
            continue
        t = level2.parse_datetime(p.get("approved_at"))
        src = f"{level2.REFS}#{rid}"
        if t is None and index:
            row = index.get(rid)
            if row is not None:
                t = level2.parse_datetime(str(row.get("approved_at") or "").strip())
                src = f"QMS index row {rid}"
        out.append((rid, t, src, no_index))
    return out


def acceptance_time_findings(pkg):
    """E findings for acceptance-test rows whose time cannot be read (R6-45a, P40-A2); shared with P3-PRE-01."""
    probs, limit = level3.acceptance_time_problems(pkg), 20
    out = [Finding("E", msg, rel) for rel, msg in probs[:limit]]
    if len(probs) > limit:
        out.append(Finding("E", f"{len(probs) - limit} more acceptance-test rows with an unreadable time (R6-45a)",
                           probs[limit][0]))
    return out


def _iu_approval(pkg, opts, iu, own):
    """(approval time, text shown, [E finding]) of the intended use (P53-B6). R6-13: the QMS document with its
    approval is the master, so the approval time is the latest of intended_use.json approved_at, the master
    pointer's approved_at in refs.json and the master's QMS index row approved_at (as P3C-TPL-02 does for the test
    plan, P49-B3). A pointer or QMS time that is given but cannot be read is E."""
    times, bad = [(own, str(iu.get("approved_at")))], []
    m = iu.get("master")
    rid = m.get("ref_id") if isinstance(m, dict) else None
    if isinstance(rid, str) and rid.strip():
        rid = rid.strip()
        pointer = level2.refs(pkg)[0].get(rid)
        index, _p, _m = level2.qms_index(opts)
        row = (index or {}).get(rid)
        for raw, src, where in ((pointer.get("approved_at") if isinstance(pointer, dict) else None,
                                 f"{level2.REFS}#{rid}", f"{level2.REFS}#{rid}"),
                                (row.get("approved_at") if isinstance(row, dict) else None,
                                 f"QMS index row {rid}", f"QMS index row {rid}")):
            text = str(raw or "").strip()
            if not text:
                continue
            t = level2.parse_datetime(text)
            if t is None:
                bad.append(Finding("E", f"the intended-use master's approved_at {text!r} ({src}) is not a real RFC "
                                        f"3339 date-time; the order of approval and test use cannot be shown (R6-25, "
                                        f"R6-13)", where))
            else:
                times.append((t, f"{text} ({src})"))
    t, shown = max(times, key=lambda x: x[0])
    return t, shown, bad


@check("P3-INT-02", "The intended use was approved before the first acceptance-test use and before the test-plan "
       "approval (R6-25, R6-45a)", level=3)
def int_02(pkg, opts):
    iu, out = _iu_or_finding(pkg, "R6-25")
    if iu is None:
        return out
    approved = level2.parse_datetime(iu.get("approved_at"))
    if approved is None:
        return [Finding("E", f"approved_at {iu.get('approved_at')!r} is missing or not a real RFC 3339 date-time; "
                             "the order of approval and test use cannot be shown (R6-25)", f"{IU}#approved_at")]
    approved, shown, bad = _iu_approval(pkg, opts, iu, approved)
    out += bad
    pending = []  # test-plan pointers without approved_at, and no QMS index to read it from (P40-A9)
    for rid, t, src, no_index in _test_plan_times(pkg, opts):
        if t is None and no_index:
            pending.append(rid)
        elif t is None:
            out.append(Finding("E", f"test-plan pointer {rid!r} gives no approval time (approved_at on the pointer or "
                                    "its QMS index row); the intended-use approval cannot be shown to precede it "
                                    "(R6-25)", f"{level2.REFS}#{rid}"))
        elif not approved < t:
            out.append(Finding("E", f"the intended use was approved at {shown}, not earlier than the "
                                    f"test-plan approval {t.isoformat()} ({src}) (R6-25)", f"{IU}#approved_at"))
    out += acceptance_time_findings(pkg)
    try:
        first, src = level3.first_test_use(pkg)
    except NotRun:
        if out:
            return out
        raise
    if not approved < first:
        out.append(Finding("E", f"the intended use was approved at {shown}, not earlier than the first "
                                f"acceptance-test use {first.isoformat()} ({src}) (R6-25, R6-45a)",
                           f"{IU}#approved_at"))
    if pending and not out:
        raise NotRun(f"test-plan pointer {', '.join(repr(r) for r in pending)} gives no approved_at and no QMS index "
                     "was given (--qms-index) to read the approval time from, so the order of intended-use approval "
                     "and test-plan approval cannot be shown (R6-25, R15-05)")
    return out


# ---- P3-INT-03, P3-INT-04, P3-INT-05 (CODE01-B CC-20) -----------------------------------------------------------

NOT_REGULATORY = "this is a LUSMID conformance result, not a regulatory finding (R15-07)"


def _baseline_text(pkg):
    """(baseline id, rules, text naming the baseline for a finding)."""
    base, rules, note = level3.model_rules(pkg)
    return base, rules, f"baseline {base}" + (f"; {note}" if note else "")


def _hitl_ok(iu):
    h = iu.get("human_in_the_loop") if isinstance(iu, dict) else None
    return isinstance(h, dict) and h.get("declared") is True


@check("P3-INT-03", "Fail-safe model rule for critical uses: every decision component is static_deterministic, and "
       "a dynamic, probabilistic or generative assist component has human in the loop declared (R6-25a, R6-25b)",
       level=3)
def int_03(pkg, opts):
    rule = "R6-25a, R6-25b"
    iu, _ = level3.intended_use(pkg)
    base, rules, btxt = _baseline_text(pkg)
    scope = rules["scope_sentence"]
    comps = level3.model_components(pkg)
    if not isinstance(iu, dict) or not comps:
        what = (f"{IU} is missing or cannot be read" if not isinstance(iu, dict)
                else "model_components is missing or empty")
        return [Finding("E", f"{what}: read as a critical use with one decision component that is not "
                             f"static_deterministic, which {scope} ({btxt}). Nothing clears this; {NOT_REGULATORY} "
                             f"({rule})", f"{IU}#model_components")]
    if not level3.is_critical(pkg):
        return []
    lead = ("the use is critical and" if level3.criticality(pkg) == level3.CRITICAL else
            f"criticality {iu.get('criticality')!r} cannot be read, so the use counts as critical (R6-25b), and")
    out = []
    hitl = _hitl_ok(iu)
    for i, c in enumerate(comps, start=1):
        role, cls = level3.component_role(c), level3.component_class(c, rules)
        name = level3.describe_component(i, c)
        where = f"{IU}#model_components[{i - 1}]"
        if role == level3.DECISION and cls not in rules["critical_decision_classes"]:
            read = []
            if not (isinstance(c, dict) and c.get("role") in (level3.DECISION, level3.ASSIST)):
                read.append("its missing or unknown role is read as decision")
            if cls is None:
                read.append("its missing or invalid model_class is read as not static_deterministic")
            out.append(Finding("E", f"{lead} {name} is a decision component that is not static_deterministic"
                                    f"{' (' + '; '.join(read) + ')' if read else ''}: {scope} ({btxt}). No pointer, "
                                    f"QA decision, declared human in the loop or validator option clears a failing "
                                    f"decision component; {NOT_REGULATORY} ({rule})", where))
        elif role == level3.ASSIST and (cls is None or cls in rules["critical_assist_classes_needing_hitl"]) \
                and not hitl:
            shown = cls or "of an invalid or missing class (read as not static_deterministic)"
            out.append(Finding("E", f"{lead} {name} is an assist component {shown} used without human in the loop "
                                    f"declared (human_in_the_loop.declared is not true): {scope} ({btxt}); LUSMID "
                                    f"allows such a component in a critical use only as an assist under human in the "
                                    f"loop; {NOT_REGULATORY} ({rule})", where))
    return out


@check("P3-INT-04", "Human in the loop: a probabilistic or generative component, or a dynamic assist component in a "
       "critical use, has human in the loop declared with a description and a listed operator-monitoring pointer "
       "(R6-25c; W for a dynamic component in a non-critical use)", level=3)
def int_04(pkg, opts):
    rule = "R6-25c"
    iu, _ = level3.intended_use(pkg)
    comps = level3.model_components(pkg)
    if not isinstance(iu, dict) or not comps:
        return []  # P3-INT-01, P3-INT-03 and P3-INT-05 report a missing file or missing components
    _base, rules, btxt = _baseline_text(pkg)
    critical = level3.is_critical(pkg)
    need, recommend = [], []
    for i, c in enumerate(comps, start=1):
        role, cls = level3.component_role(c), level3.component_class(c, rules)
        name = level3.describe_component(i, c)
        if cls in rules["classes_needing_hitl"]:
            if not critical or role == level3.ASSIST:  # in a critical use a decision component is P3-INT-03's
                need.append(name)
        elif cls in rules["classes_hitl_recommended"]:
            if critical and role == level3.ASSIST:
                need.append(name)
            elif not critical:
                recommend.append(name)
    if not need and not recommend:
        return []
    h = iu.get("human_in_the_loop") if isinstance(iu.get("human_in_the_loop"), dict) else {}
    gaps, out = [], []
    if h.get("declared") is not True:
        gaps.append("human_in_the_loop.declared is not true")
    if not (isinstance(h.get("description"), str) and h["description"].strip()):
        gaps.append("human_in_the_loop.description is empty (it states the operator's responsibility)")
    ref = h.get("operator_monitoring_ref")
    where = f"{IU}#human_in_the_loop"
    if not (isinstance(ref, str) and ref.strip()):
        gaps.append("human_in_the_loop.operator_monitoring_ref is empty")
    elif not listed(pkg, ref):
        gaps.append(f"operator_monitoring_ref {ref!r} is not a pointer listed in {level2.REFS} (R5-13)")
    else:
        status, probs = level2.resolve_ref_id(pkg, opts, ref.strip())
        if status not in ("resolved", "no-index"):  # without a QMS index the pointer is format-only (R6-25c)
            gaps.append(f"operator_monitoring_ref {ref!r} does not resolve in the QMS index: {'; '.join(probs[:2])}")
    if not gaps:
        return []
    if need:
        use = "critical use" if critical else "use"
        out.append(Finding("E", f"{'; '.join(need)} in this {use} need human in the loop, but "
                                f"{'; '.join(gaps)} ({btxt}; {rule}, R6-38)", where))
    else:
        out.append(Finding("W", f"{'; '.join(recommend)}: a dynamic component in a non-critical use should declare "
                                f"human in the loop, but {'; '.join(gaps)} ({btxt}; {rule})", where))
    return out


@check("P3-INT-05", "Model components agree with Table 6.13.1-A: each has a family of the table, a class in that "
       "family's allowed set and a role decision or assist; no top-level model_class or model_family; a model_family "
       "in model_bindings.csv is a component's family (R6-25d, R6-37a)", level=3)
def int_05(pkg, opts):
    rule = "R6-25d"
    iu, _ = level3.intended_use(pkg)
    _base, rules, btxt = _baseline_text(pkg)
    fams = rules["families"]
    if not isinstance(iu, dict):
        return [Finding("E", f"{IU} is missing or cannot be read, so its model components cannot be checked against "
                             f"Table 6.13.1-A ({btxt}; {rule})", IU)]
    out = []
    for key in ("model_class", "model_family"):
        if key in iu:
            out.append(Finding("E", f"top-level {key} {iu.get(key)!r}: classes and families are declared per model "
                                    f"component in model_components, never for the whole use ({rule})",
                               f"{IU}#{key}"))
    comps = iu.get("model_components")
    if not isinstance(comps, list) or not comps:
        out.append(Finding("E", f"model_components is {'missing' if comps is None else 'empty or not an array'}: it "
                                f"lists every model of the use, one object {{model_family, model_class, role}} each "
                                f"({rule})", f"{IU}#model_components"))
        comps = []
    families = set()
    for i, c in enumerate(comps, start=1):
        where = f"{IU}#model_components[{i - 1}]"
        name = level3.describe_component(i, c)
        if not isinstance(c, dict):
            out.append(Finding("E", f"{name}: each component is an object {{model_family, model_class, role}} "
                                    f"({rule})", where))
            continue
        fam, cls, role = c.get("model_family"), c.get("model_class"), c.get("role")
        if fam not in fams:
            out.append(Finding("E", f"{name}: model_family {fam!r} is not a family of Table 6.13.1-A "
                                    f"({', '.join(fams)}); there is no 'other' value ({btxt}; {rule})", where))
        else:
            families.add(fam)
            if cls not in fams[fam]:
                out.append(Finding("E", f"{name}: model_class {cls!r} is not allowed for family {fam} (allowed: "
                                        f"{', '.join(fams[fam])}) ({btxt}; {rule})", where))
        if fam not in fams and cls not in rules["classes"]:
            out.append(Finding("E", f"{name}: model_class {cls!r} is not one of {', '.join(rules['classes'])} "
                                    f"({rule})", where))
        if role not in rules["roles"]:
            out.append(Finding("E", f"{name}: role {'is missing' if role is None else repr(role) + ' is not'} "
                                    f"decision or assist ({rule})", where))
    # R6-37a: an optional model_family column in model_bindings.csv names a component's family
    rows, header, _ = level3.model_bindings(pkg)
    if rows is not None and "model_family" in header:
        for n, r in enumerate(rows, start=2):
            v = str(r.get("model_family") or "").strip()
            if not v:
                continue
            if v not in fams:
                out.append(Finding("E", f"{level3.MODEL_BINDINGS} row {n}: model_family {v!r} is not a family of "
                                        f"Table 6.13.1-A (R6-37a)", level3.MODEL_BINDINGS))
            elif v not in families:
                out.append(Finding("E", f"{level3.MODEL_BINDINGS} row {n}: model_family {v!r} is not the family of "
                                        f"any component in {IU} model_components (R6-37a)", level3.MODEL_BINDINGS))
    return out


# ---- P3-SUB-01 --------------------------------------------------------------------------------------------

def _marks(field):
    v = field.get("lusmid:subgroup")
    if isinstance(v, str):
        return [v]
    if isinstance(v, list):
        return [x for x in v if isinstance(x, str)]
    return []


@check("P3-SUB-01", "Each subgroup in intended_use.json has a per-record column marked lusmid:subgroup with its ID "
       "(R6-26)", level=3)
def sub_01(pkg, opts):
    iu, out = _iu_or_finding(pkg, "R6-26")
    if iu is None:
        return out
    ids = [s["id"] for s in level3.subgroups(pkg)]
    tables = split_tables(pkg)
    if ids and not tables:
        return [Finding("E", "the package has no data table to carry the subgroup columns (R6-26)", IU)]
    for r, s in tables:
        name = str(r.get("name"))
        marked = {}
        for f in level3.as_list(s.get("fields")):
            if isinstance(f, dict):
                for m in _marks(f):
                    marked.setdefault(m, []).append(str(f.get("name")))
        for sid in ids:
            if sid not in marked:
                out.append(Finding("E", f"subgroup {sid!r} from {IU} has no column marked lusmid:subgroup = "
                                        f"{sid!r} in table {name!r} (R6-26)", str(r.get("path") or name)))
            elif len(marked[sid]) > 1:
                out.append(Finding("W", f"subgroup {sid!r} is marked on several columns of table {name!r} "
                                        f"({', '.join(marked[sid])}); P3-COV-01 counts the first (R6-26)",
                                   str(r.get("path") or name)))
        for sid, cols in sorted(marked.items()):
            if sid not in ids:
                out.append(Finding("W", f"column {', '.join(cols)} of table {name!r} is marked lusmid:subgroup = "
                                        f"{sid!r}, which {IU} does not declare (R6-26)", str(r.get("path") or name)))
    return out
