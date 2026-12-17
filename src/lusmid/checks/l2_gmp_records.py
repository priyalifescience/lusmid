"""Level 2 checks P2-GOV-01, P2-GOV-02, P2-AUD-01, P2-RET-01, P2-HYB-01, P2-SDV-01, P2-TXT-01, P2-REL-01 (spec 4.5).
Owner: P23.

Governance block (6.6, R6-10, R6-13), audit-trail linkage (6.7, R6-11, R6-12), retention (6.9, R6-15, R6-16),
paper and hybrid records (R6-05b), source verification (R9-04a), free-text redaction (R13-06) and the QA release
record (6.8, R6-14, R5-38). See build/STAGE2_DESIGN.md and build/spec_issues_P23.md for the decisions taken where
the spec is silent. Scoping by record class and scope decision is done centrally (lusmid/scoping.py).
"""
import datetime as dt
import re

from .. import cards, level2, tables, values
from ..report import PRE_RELEASE, REPORTED_MAX, content_sha256
from ..registry import Finding, NotRun, check
from .l2_gmp_alcoa import (actor_pattern, alcoa_map, field_names, lineage_sources, pointer_problems, role_column,
                           system_ids, table_name)
from .p1_tables import ID_NAME, Capped, _fields, _is_missing, _missing_values, row_no
from .p2_gmp_l1 import _gmp_tables, actor_fields

GOV = "datapackage.json lusmid.governance"


def _gov(pkg):
    g = pkg.lusmid.get("governance")
    return g if isinstance(g, dict) else None


def _decision(pkg):
    g = _gov(pkg) or {}
    sd = g.get("gmp_scope_decision")
    return sd.get("decision") if isinstance(sd, dict) else None


def _norm(v):
    return str(v if v is not None else "").strip()


def _dt(s):
    return values._parse_datetime(s) if isinstance(s, str) else None


def _date(s):
    if not (isinstance(s, str) and values.DATE.match(s.strip())):
        return None
    try:
        return dt.date.fromisoformat(s.strip())
    except ValueError:
        return None


# ---- P2-GOV-01 ------------------------------------------------------------------------------------------------

def _merged_pointer(ref, listed):
    """refs.json pointer, with the sha256 the governance reference carries when refs.json has none."""
    p = dict(listed)
    if not p.get("sha256") and isinstance(ref, dict) and ref.get("sha256"):
        p["sha256"] = ref["sha256"]
    return p


def _first_start(pkg):
    """(earliest provenance activity started_at as a datetime, its text) or (None, None)."""
    prov, _ = level2.provenance(pkg)
    starts = [(_dt(a.get("started_at")), a.get("started_at")) for a in (prov.get("activities") or [])
              if isinstance(a, dict)] if isinstance(prov, dict) else []
    starts = [x for x in starts if x[0] is not None]
    return min(starts, key=lambda x: x[0]) if starts else (None, None)


def _scope_before_work(pkg, opts, listed):
    """R6-14: the GMP scope decision is made before work starts. The approval time (approved_at of the refs.json
    pointer and of the QMS index row, and the QMS row's effective_from) is no later than the earliest provenance
    activity started_at (spec_issues_P28_gmp). Times that are not given are not checked."""
    start, start_txt = _first_start(pkg)
    if start is None:
        return []
    times = []
    if _dt(listed.get("approved_at")):
        times.append(("approved_at in evidence/refs.json", listed.get("approved_at"), _dt(listed["approved_at"])))
    index, _, _ = level2.qms_index(opts)
    row = (index or {}).get(_norm(listed.get("ref_id")))
    if row:
        if _dt(row.get("approved_at")):
            times.append(("QMS index approved_at", row.get("approved_at"), _dt(row["approved_at"])))
        eff = _date(row.get("effective_from"))
        if eff is not None and eff > start.date():
            times.append(("QMS index effective_from", row.get("effective_from"), None))
    out = []
    for label, txt, t in times:
        if t is None or t > start:
            out.append(Finding("E", f"gmp_scope_decision approval: {label} {txt} is later than the start of the first "
                                    f"provenance activity ({start_txt}); the scope decision is made before work starts "
                                    "(R6-14)", f"{GOV}.gmp_scope_decision"))
    return out


@check("P2-GOV-01", "gmp_record: the governance block is complete; each class has a rationale and a pointer; the "
       "scope-decision and criticality pointers carry sha256 and resolve (R6-10, R6-13)", level=2)
def gov_01(pkg, opts):
    gov = _gov(pkg)
    if gov is None:
        return [Finding("E", "lusmid.governance is missing (R6-10)", GOV)]
    out = []
    refs_map, _ = level2.refs(pkg)
    rx, _ = actor_pattern(pkg)
    sd = gov.get("gmp_scope_decision") if isinstance(gov.get("gmp_scope_decision"), dict) else None
    if sd is None or sd.get("decision") not in ("in_gmp", "outside_gmp"):
        out.append(Finding("E", "gmp_scope_decision with decision in_gmp or outside_gmp is missing (R6-10)",
                           f"{GOV}.gmp_scope_decision"))
    to_resolve = []  # (label, governance ref, kind expected)
    if sd is not None:
        appr = sd.get("approval")
        probs = pointer_problems(refs_map, appr, ("approval",), "gmp_scope_decision approval", "R6-10")
        out += [Finding("E", p, f"{GOV}.gmp_scope_decision") for p in probs]
        if not probs:
            to_resolve.append(("gmp_scope_decision approval", appr, "approval", f"{GOV}.gmp_scope_decision"))
            out += _scope_before_work(pkg, opts, refs_map[appr if isinstance(appr, str) else appr["ref_id"]])
    for key in ("data_criticality", "data_risk"):
        w = f"{GOV}.{key}"
        d = gov.get(key)
        if not isinstance(d, dict):
            out.append(Finding("E", f"{key} is missing: class on the site's scale, rationale and pointer (R6-10)", w))
            continue
        if not _norm(d.get("class")):
            out.append(Finding("E", f"{key} has no class (R6-10)", w))
        if not _norm(d.get("rationale")):
            out.append(Finding("E", f"{key} has no rationale (R6-10)", w))
        probs = pointer_problems(refs_map, d.get("pointer"), None, f"{key} pointer", "R6-10")
        out += [Finding("E", p, w) for p in probs]
        if key == "data_criticality" and not probs:
            to_resolve.append(("data_criticality pointer", d.get("pointer"), None, w))
    for key in ("data_owner", "process_sme", "qa_approver"):
        w = f"{GOV}.{key}"
        d = gov.get(key)
        if not (isinstance(d, dict) and _norm(d.get("role"))):
            out.append(Finding("E", f"{key} is missing or has no role (R6-10)", w))
        elif d.get("id") is not None and rx is not None and not rx.fullmatch(_norm(d.get("id"))):
            out.append(Finding("E", f"{key} id {d.get('id')!r} is not an individual ID matching actor_id_pattern "
                                    "(R6-10, R6-07)", w))
        elif d.get("id") is not None and level2.individual_id(pkg, d.get("id")) == "system":
            out.append(Finding("E", f"{key} id {d.get('id')!r} is a system account the package declares, not an "
                                    "individual (R6-10, R6-07, owner decision 5)", w))
    ru = gov.get("regulated_user")
    if not (isinstance(ru, dict) and _norm(ru.get("name"))):
        out.append(Finding("E", "regulated_user (legal entity name) is missing (R6-10)", f"{GOV}.regulated_user"))
    sup = gov.get("supplier")
    if sup is not None:
        w = f"{GOV}.supplier"
        if not (isinstance(sup, dict) and _norm(sup.get("legal_entity"))):
            out.append(Finding("E", "supplier has no legal_entity (R6-10)", w))
        out += [Finding("E", p, w) for p in pointer_problems(
            refs_map, sup.get("quality_agreement") if isinstance(sup, dict) else None, None,
            "supplier quality_agreement", "R6-10")]
    # R6-13 b: the two decisions held as pointers carry the master's sha256 and resolve in the QMS index
    no_index = False
    for label, ref, kind, w in to_resolve:
        listed = refs_map[ref["ref_id"]]
        gsha, lsha = _norm(ref.get("sha256")).lower(), _norm(listed.get("sha256")).lower()
        if not gsha and not lsha:
            out.append(Finding("E", f"{label} carries no sha256 of the QMS master (R6-13 b, R6-10)", w))
            continue
        if gsha and lsha and gsha != lsha:
            out.append(Finding("E", f"{label}: sha256 in the descriptor differs from evidence/refs.json (R6-13 b)", w))
            continue
        status, probs = level2.resolve(opts, _merged_pointer(ref, listed), expect_kind=kind,
                                       require_active=True)
        if status == "no-index":
            no_index = True
        elif status != "resolved":
            out += [Finding("E", f"{label} does not resolve: {p} (R6-13, R13-10)", w) for p in probs]
    if no_index and not any(f.severity == "E" for f in out):
        _, problem, _ = level2.qms_index(opts)
        raise NotRun(f"cannot resolve the scope-decision and criticality pointers: {problem}")
    return out


# ---- P2-GOV-02 ------------------------------------------------------------------------------------------------

# Words that name a GMP decision in a card's "Not for" list (spec_issues_P23 row 3).
GMP_DECISION = re.compile(
    r"\bgmp\b|batch release|\brelease\b|disposition|\bqp\b|certification|\boos\b|\boot\b|out[ -]of[ -]specification|"
    r"out[ -]of[ -]trend|deviation|\bcapa\b|investigation|change control|validation|stability|complaint|recall|"
    r"product quality review|\bpqr\b|in-process control|\bipc\b|quality control decision|qc decision", re.I)


def _gov02_applies(pkg):
    d = _decision(pkg)
    if d == "outside_gmp":
        return True, ""
    return False, f"governance.gmp_scope_decision is {d or 'not set'}, not outside_gmp"


@check("P2-GOV-02", "gmp_record used outside_gmp: scope_rationale present and the card's Not for list names the GMP "
       "decisions the data must not support (6.1)", level=2, applies=_gov02_applies)
def gov_02(pkg, opts):
    out = []
    gov = _gov(pkg) or {}
    if not _norm(gov.get("scope_rationale")):
        out.append(Finding("W", "gmp_scope_decision is outside_gmp but scope_rationale is missing: say why the use is "
                                "outside GMP and which GMP decisions it must not support (R6-10, 6.1)",
                           f"{GOV}.scope_rationale"))
    _, _, secs, err = cards.read(pkg)
    items = cards.not_for_items(secs.get("uses", "")) if not err else []
    if not items:
        out.append(Finding("W", "the card has no Not for list naming the GMP decisions the data must not support "
                                "(6.1, R11-04)", "README.md"))
    elif not any(GMP_DECISION.search(i) for i in items):
        out.append(Finding("W", "no item of the card's Not for list names a GMP decision (for example batch release, "
                                "QP certification, OOS investigation) that the data must not support (6.1)",
                           "README.md"))
    return out


# ---- P2-AUD-01 ------------------------------------------------------------------------------------------------

def source_systems(pkg):
    """Source systems of the package: provenance source entities, plus source_system_id constants and column values
    of the ALCOA maps."""
    out = set()
    prov, _ = level2.provenance(pkg)
    for a in (prov.get("activities") or []) if isinstance(prov, dict) else []:
        for u in (a.get("used") or []) if isinstance(a, dict) else []:
            if isinstance(u, dict) and _norm(u.get("source_system_id")):
                out.add(_norm(u["source_system_id"]))
    for r, s in _gmp_tables(pkg):
        v = alcoa_map(s).get("source_system_id")
        if isinstance(v, dict) and _norm(v.get("constant")):
            out.add(_norm(v["constant"]))
        elif isinstance(v, str):
            t = tables.read(pkg, r)
            mv = _missing_values(s, {})
            for x in (t.column(v) or []) if not t.error else []:
                if not _is_missing(x, mv) and _norm(x):
                    out.add(_norm(x))
    return out


def _activities_using(pkg, system):
    prov, _ = level2.provenance(pkg)
    out = []
    for a in (prov.get("activities") or []) if isinstance(prov, dict) else []:
        if isinstance(a, dict) and any(isinstance(u, dict) and _norm(u.get("source_system_id")) == system
                                       for u in a.get("used") or []):
            out.append(a)
    return out


@check("P2-AUD-01", "gmp_record: audit_trail_refs.json gives items a) to d) of R6-11 for each source system (presence, "
       "form and pointer binding only: the audit trail itself is not checked, R6-12)", level=2)
def aud_01(pkg, opts):
    rel = level2.AUDIT_TRAIL
    data, probs = level2.audit_trail_refs(pkg)
    if data is None:
        return [Finding("E", f"{probs[0] if probs else rel + ' not found'} (R6-11)", rel)]
    out = [Finding("E", f"{p} (R6-11)", rel) for p in probs]
    refs_map, _ = level2.refs(pkg)
    rx, _ = actor_pattern(pkg)
    sys_ids = system_ids(pkg)
    entries = {}
    for e in data.get("systems") or [] if isinstance(data, dict) else []:
        if isinstance(e, dict) and _norm(e.get("source_system_id")):
            sid = _norm(e["source_system_id"])
            if sid in entries:
                out.append(Finding("E", f"source system {sid!r} is listed more than once (R6-11)", rel))
            entries[sid] = e
    for sid in sorted(source_systems(pkg)):
        e = entries.get(sid)
        w = f"{rel} {sid}"
        if e is None:
            out.append(Finding("E", f"source system {sid!r} has no entry: items a) to d) are required for each source "
                                    "system in GMP scope (R6-11)", rel))
            continue
        out += [Finding("E", p, w) for p in pointer_problems(
            refs_map, e.get("review_procedure_ref"), ("sop",), "a) audit-trail review procedure", "R6-11 a")]
        rr = e.get("routine_review") if isinstance(e.get("routine_review"), dict) else {}
        rrefs = rr.get("refs") if isinstance(rr.get("refs"), list) else []
        if not rrefs:
            out.append(Finding("E", "b) no evidence of the routine audit-trail and data review before final status "
                                    "(R6-11 b)", w))
        for x in rrefs:
            out += [Finding("E", p, w) for p in pointer_problems(refs_map, x, None, "b) routine review", "R6-11 b")]
        xr = e.get("extraction_review") if isinstance(e.get("extraction_review"), dict) else None
        if xr is None:
            out.append(Finding("E", "c) no targeted review of the extraction and transfer (R6-11 c)", w))
        else:
            out += [Finding("E", p, w) for p in pointer_problems(
                refs_map, xr.get("ref"), None, "c) extraction review", "R6-11 c")]
            reviewer = _norm(xr.get("reviewer"))
            if not reviewer or (rx is not None and not rx.fullmatch(reviewer)):
                out.append(Finding("E", f"c) extraction reviewer {reviewer!r} is not an individual ID matching "
                                        "actor_id_pattern (R6-11 c)", w))
            elif reviewer in sys_ids:
                out.append(Finding("E", f"c) extraction reviewer {reviewer!r} is a system account the package declares "
                                        "(a provenance agent of kind system or a system actor), not an individual "
                                        "(R6-11 c)", w))
            ws, we, ra = _dt(xr.get("window_start")), _dt(xr.get("window_end")), _dt(xr.get("reviewed_at"))
            for a in _activities_using(pkg, sid):
                s0, e0 = _dt(a.get("started_at")), _dt(a.get("ended_at"))
                if (ws and s0 and s0 < ws) or (we and e0 and e0 > we):
                    out.append(Finding("E", f"c) the reviewed window does not cover extraction activity {a.get('id')!r} "
                                            f"({a.get('started_at')} to {a.get('ended_at')}) (R6-11 c)", w))
            if ra and we and ra < we:
                out.append(Finding("E", "c) the extraction review is dated before the end of the reviewed window "
                                        "(R6-11 c)", w))
        ec = e.get("electronic_copy") if isinstance(e.get("electronic_copy"), dict) else None
        if ec is None or ec.get("obtainable") is not True:
            out.append(Finding("E", "d) no confirmation that a complete, searchable and sortable electronic copy of the "
                                    "audit trail can be obtained (R6-11 d)", w))
        if ec is not None:
            out += [Finding("E", p, w) for p in pointer_problems(
                refs_map, ec.get("ref"), None, "d) electronic copy", "R6-11 d")]
    return out


# ---- P2-RET-01 ------------------------------------------------------------------------------------------------

BATCH_RECORD = ("batch_record_commercial", "batch_record_imp")
DRAFT_PRESETS = ("batch_record_commercial", "batch_record_imp")  # R6-16: presets labelled as draft values
SPECIAL_PRODUCTS = ("atmp", "blood_plasma")
CLASS_PRODUCT = {"batch_record_commercial": ("commercial",), "batch_record_imp": ("imp",)}


SITE_PERIOD_CLASSES = ("batch_record_special", "site_defined")
DURATION = re.compile(r"^P(?=\d)(?:(\d+)Y)?(?:(\d+)M)?(?:(\d+)W)?(?:(\d+)D)?$", re.A)  # ASCII digits (P53-A4)


def _plus_years(d, n):
    try:
        return d.replace(year=d.year + n)
    except ValueError:  # 29 February
        return d.replace(year=d.year + n, day=28)


def _period(s):
    """(years, months, weeks, days) of an ISO 8601 date duration such as P30Y or P10Y6M, or None."""
    m = DURATION.match(s.strip()) if isinstance(s, str) else None
    return tuple(int(x or 0) for x in m.groups()) if m else None


def _plus_period(d, years, months, weeks, days):
    total = d.month - 1 + months
    year, month = d.year + years + total // 12, total % 12 + 1
    last = (dt.date(year + (month == 12), month % 12 + 1, 1) - dt.timedelta(days=1)).day
    return dt.date(year, month, min(d.day, last)) + dt.timedelta(weeks=weeks, days=days)


def package_batches(pkg):
    """Batch IDs in the package: batch_id columns and batch_or_material_id columns that name a batch or lot."""
    out = set()
    for r, s in _gmp_tables(pkg):
        cols = {n for n in field_names(s) if n == "batch_id"}
        m = role_column(s, "batch_or_material_id")
        if m and re.search(r"batch|lot", m, re.I):
            cols.add(m)
        t = tables.read(pkg, r)
        if t.error:
            continue
        for col in cols:
            mv = _missing_values(s, {})
            out |= {_norm(v) for v in t.column(col) or [] if not _is_missing(v, mv) and _norm(v)}
    return out


@check("P2-RET-01", "gmp_record: retention class valid for product_type; retain_until is the maximum over "
       "retention_inputs.csv and not before the class minimum; read_only; restore-test date (R6-15)", level=2)
def ret_01(pkg, opts):
    rel = level2.RETENTION
    data, probs = level2.retention(pkg)
    if data is None:
        return [Finding("E", f"{probs[0] if probs else rel + ' not found'} (R6-15)", rel)]
    out = [Finding("E", f"{p} (R6-15)", rel) for p in probs]
    entries = [e for e in (data.get("entries") or []) if isinstance(e, dict)] if isinstance(data, dict) else []
    batches = package_batches(pkg)
    rows, rprobs = level2.retention_inputs(pkg)
    inputs = {}
    all_dates = []
    ri = level2.RETENTION_INPUTS
    if rows is None:
        if batches or any(e.get("retention_class") in BATCH_RECORD for e in entries):
            out.append(Finding("E", f"{ri} not found: retain_until is computed from the per-batch inputs (R6-15)", ri))
    else:
        out += [Finding("E", f"{p} (R6-15)", ri) for p in rprobs]
        for i, r in enumerate(rows):
            b = _norm(r.get("batch_id"))
            got = {}
            for k in ("expiry_date", "qp_certification_date", "last_trial_end_date"):
                v = _norm(r.get(k))
                if not v:
                    continue
                d = _date(v)
                if d is None:
                    out.append(Finding("E", f"row {i + 2}: {k} {v!r} is not an RFC 3339 full-date (R6-15)", ri))
                    continue
                got[k] = d
                all_dates.append(d)
            if b:
                prev = inputs.setdefault(b, {})
                for k, d in got.items():
                    prev[k] = max(prev.get(k, d), d)
        for b in sorted(batches - set(inputs)):
            out.append(Finding("E", f"batch {b!r} in the package has no row in {ri}; retain_until must be the maximum "
                                    "over all batches (R6-15)", ri))
    created = _dt(pkg.lusmid.get("created_at"))
    by_class = {}
    for n, e in enumerate(entries):
        cls, prod = e.get("retention_class"), e.get("product_type")
        w = f"{rel} entries[{n}] {cls}"
        if prod in SPECIAL_PRODUCTS and cls not in ("batch_record_special", "site_defined"):
            out.append(Finding("E", f"product_type {prod} requires retention class batch_record_special or site_defined, "
                                    f"not {cls} (R6-15)", w))
        if cls in CLASS_PRODUCT and prod not in CLASS_PRODUCT[cls]:
            out.append(Finding("E", f"retention class {cls} does not fit product_type {prod!r} (R6-15)", w))
        if e.get("read_only") is not True:
            out.append(Finding("E", "read_only must be true (R6-15)", w))
        lrt = _date(e.get("last_restore_test"))
        if lrt is None:
            out.append(Finding("E", "no valid last_restore_test date (R6-15)", w))
        elif created and lrt > created.date():
            out.append(Finding("E", f"last_restore_test {lrt} is after the package creation time (R6-15)", w))
        if cls in DRAFT_PRESETS and "draft" not in _norm(e.get("basis")).lower():
            out.append(Finding("E", "basis does not label the preset as a draft value (R6-16)", w))
        until = _date(e.get("retain_until"))
        if until is None:
            out.append(Finding("E", "retain_until is not an RFC 3339 full-date (R6-15)", w))
            continue
        by_class.setdefault(cls, []).append(until)
        minimum, how = None, ""
        if cls == "batch_record_commercial":
            per = []
            for b, d in sorted(inputs.items()):
                cand = [_plus_years(d[k], y) for k, y in (("expiry_date", 1), ("qp_certification_date", 5)) if k in d]
                if not cand:
                    out.append(Finding("E", f"batch {b!r} has neither expiry_date nor qp_certification_date; the "
                                            "batch_record_commercial preset cannot be computed (R6-15)", w))
                else:
                    if "qp_certification_date" not in d:
                        out.append(Finding("W", f"batch {b!r} has no qp_certification_date: the "
                                                "batch_record_commercial minimum is computed from expiry + 1 year "
                                                "only; a released batch carries its QP certification date (R6-15)",
                                           ri))
                    per.append(max(cand))
            minimum, how = (max(per) if per else None), "longer of expiry + 1 year and QP certification + 5 years"
        elif cls in SITE_PERIOD_CLASSES:
            sp = e.get("site_period")
            period = _period(sp)
            if period is None:
                out.append(Finding("E", f"site_period {sp!r} is not an ISO 8601 duration in years, months, weeks or "
                                        "days (for example P30Y); retain_until cannot be checked (R6-15)", w))
            else:
                base, base_how = (max(all_dates), "latest date in the per-batch inputs") if all_dates else \
                    ((created.date(), "package creation date (no per-batch input dates)") if created else (None, ""))
                if base is not None:
                    minimum, how = _plus_period(base, *period), f"{base_how} {base} + site_period {sp}"
        elif cls == "batch_record_imp":
            per = []
            for b, d in sorted(inputs.items()):
                if "last_trial_end_date" not in d:
                    out.append(Finding("E", f"batch {b!r} has no last_trial_end_date; the batch_record_imp preset "
                                            "cannot be computed (R6-15)", w))
                else:
                    per.append(_plus_years(d["last_trial_end_date"], 5))
            minimum, how = (max(per) if per else None), "last trial end + 5 years"
        elif all_dates:
            minimum, how = max(all_dates), "latest date in the per-batch inputs"
        if minimum and until < minimum:
            out.append(Finding("E", f"retain_until {until} is earlier than {minimum}, the maximum over {ri} "
                                    f"({how}) (R6-15)", w))
    longest_batch = max((d for c in BATCH_RECORD + ("batch_record_special",) for d in by_class.get(c, [])),
                        default=None)
    for cls in ("process_validation_raw", "ai_test_evidence"):
        for d in by_class.get(cls, []):
            if longest_batch and d < longest_batch:
                out.append(Finding("E", f"{cls} retain_until {d} is earlier than the batch-record retain_until "
                                        f"{longest_batch} it must cover (R6-15)", rel))
    return out


# ---- P2-HYB-01 ------------------------------------------------------------------------------------------------

CAPTURE_METHODS = ("manual_transcription", "ocr_verified", "scanned_true_copy")


PAPER = ("paper", "hybrid")


def _table_systems(pkg, r, s):
    """Source system IDs of a table: its source_system_id constant or column values."""
    v = alcoa_map(s).get("source_system_id")
    if isinstance(v, dict) and _norm(v.get("constant")):
        return {_norm(v["constant"])}
    if isinstance(v, str) and v:
        t = tables.read(pkg, r)
        mv = _missing_values(s, {})
        return {_norm(x) for x in (t.column(v) or []) if not _is_missing(x, mv) and _norm(x)} if not t.error else set()
    return set()


def table_sources(pkg, r, s, lineage=None):
    """Provenance source items feeding a table (spec_issues_P28_gmp): the sources in the table's lineage, narrowed to
    the table's own source systems when the table names them (provenance does not tie a source to one output)."""
    lineage = lineage_sources(pkg) if lineage is None else lineage
    srcs = lineage.get(str(r.get("path")), [])
    systems = _table_systems(pkg, r, s)
    return [u for u in srcs if _norm(u.get("source_system_id")) in systems] if systems else srcs


def _prov_paper(u):
    """True when a source item says the original is on paper (R6-05b): original_medium paper or hybrid, or manual
    transcription from a source whose original medium is not stated as electronic (spec_issues_P28_gmp)."""
    medium = _norm(u.get("original_medium")).lower()
    return medium in PAPER or (u.get("extraction_method") == "manual_transcription" and medium != "electronic")


def _paper_tables(pkg):
    """[(resource, schema, sources)] of tables declared paper or hybrid, or fed (by provenance) from a paper or
    hybrid original."""
    lineage = lineage_sources(pkg)
    out = []
    for r, s in _gmp_tables(pkg):
        srcs = table_sources(pkg, r, s, lineage)
        if s.get("lusmid:originalMedium") in PAPER or any(_prov_paper(u) for u in srcs):
            out.append((r, s, srcs))
    return out


def _hyb_applies(pkg):
    if _paper_tables(pkg):
        return True, ""
    return False, ("no table declares lusmid:originalMedium paper or hybrid, and provenance records no paper or hybrid "
                   "original feeding a table")


@check("P2-HYB-01", "gmp_record paper or hybrid tables: derived_extract; capture-procedure and verification-record "
       "pointers; true-copy procedure for scanned true copies (R6-05b)", level=2, applies=_hyb_applies)
def hyb_01(pkg, opts):
    out = []
    refs_map, _ = level2.refs(pkg)
    for r, s, srcs in _paper_tables(pkg):
        where = str(r.get("path"))
        medium = s.get("lusmid:originalMedium")
        if medium not in PAPER:
            u = next(u for u in srcs if _prov_paper(u))
            said = _norm(u.get("original_medium")) or "not stated"
            out.append(Finding("E", f"provenance records source {u.get('entity')!r} feeding this table with original "
                                    f"medium {said} and extraction method {u.get('extraction_method')!r}, but the "
                                    f"table declares lusmid:originalMedium {medium!r}; declare paper or hybrid "
                                    "(R6-05b)", where))
            medium = _norm(u.get("original_medium")).lower() if _norm(u.get("original_medium")).lower() in PAPER \
                else "hybrid"
        rs = s.get("lusmid:recordStatus")
        c = alcoa_map(s).get("record_status")
        if isinstance(c, dict) and "constant" in c:
            rs = c["constant"]
        if rs != "derived_extract":
            out.append(Finding("E", f"original medium {medium}: record status must be derived_extract, not {rs!r} "
                                    "(R6-05b)", where))
        out += [Finding("E", p, where) for p in pointer_problems(
            refs_map, s.get("lusmid:captureProcedure"), ("capture_procedure",),
            f"{medium} table capture procedure (lusmid:captureProcedure)", "R6-05b")]
        out += [Finding("E", p, where) for p in pointer_problems(
            refs_map, s.get("lusmid:verificationRecord"), ("verification_record",),
            f"{medium} table second-person or validated-OCR verification (lusmid:verificationRecord)", "R6-05b")]
        methods = {str(u["extraction_method"]) for u in srcs if u.get("extraction_method")}
        if not methods & set(CAPTURE_METHODS):
            out.append(Finding("E", f"provenance names no capture method ({', '.join(CAPTURE_METHODS)}) for this "
                                    f"{medium} table (R6-05b)", where))
        if "scanned_true_copy" in methods:
            out += [Finding("E", p, where) for p in pointer_problems(
                refs_map, s.get("lusmid:trueCopyProcedure"), ("true_copy_procedure",),
                "scanned images used as true copies (lusmid:trueCopyProcedure)", "R6-05b")]
    return out


# ---- P2-SDV-01 ------------------------------------------------------------------------------------------------

EXTRACTION_TYPES = ("extraction", "transfer", "retrieval", "transcription")


def _extraction_agents(prov):
    """Agent IDs of activities that read a source system or are typed as extraction / transfer (R9-04a)."""
    out = set()
    for a in (prov.get("activities") or []) if isinstance(prov, dict) else []:
        if not isinstance(a, dict):
            continue
        reads_source = any(isinstance(u, dict) and u.get("source_system_id") for u in a.get("used") or [])
        if reads_source or a.get("activity_type") in EXTRACTION_TYPES:
            for g in a.get("agents") or []:
                gid = _norm(g.get("id") if isinstance(g, dict) else g if isinstance(g, str) else None)
                if gid:
                    out.add(gid)
    return out


@check("P2-SDV-01", "gmp_record: provenance.json holds a source_verification record by a verifier independent of the "
       "extraction (R9-04a)", level=2)
def sdv_01(pkg, opts):
    rel = level2.PROVENANCE
    prov, _ = level2.provenance(pkg)
    if not isinstance(prov, dict):
        return [Finding("E", f"{rel} not found or not readable: source_verification is required (R9-04a)", rel)]
    sv = prov.get("source_verification")
    w = f"{rel}#source_verification"
    if not isinstance(sv, dict):
        return [Finding("E", "provenance.json has no source_verification record (R9-04a)", w)]
    out = []
    n = sv.get("sample_size")
    if not (isinstance(n, int) and not isinstance(n, bool) and n >= 1):
        out.append(Finding("E", "sample_size must be a positive integer (R9-04a)", w))
    else:
        total = sum(level2.row_count(pkg, r) or 0 for r, _ in _gmp_tables(pkg))
        if total and n > total:
            out.append(Finding("E", f"sample_size {n} is larger than the {total} records in the package (R9-04a)", w))
    if not _norm(sv.get("selection")):
        out.append(Finding("E", "selection basis (method and justification by data criticality) is missing (R9-04a)", w))
    fields = sv.get("fields")
    if not (isinstance(fields, list) and fields):
        out.append(Finding("E", "fields compared are missing (R9-04a)", w))
    else:
        known = set()
        for r, s in _gmp_tables(pkg):
            for nme in field_names(s):
                known |= {nme, f"{table_name(r)}.{nme}"}
        for f in fields:
            if _norm(f) not in known:
                out.append(Finding("E", f"compared field {f!r} is not a field of any table in the package (R9-04a)", w))
    d = sv.get("differences")
    if not (isinstance(d, int) and not isinstance(d, bool) and d >= 0):
        out.append(Finding("E", "the result (differences, an integer >= 0) is missing (R9-04a)", w))
    verifier = _norm(sv.get("verifier"))
    rx, _ = actor_pattern(pkg)
    if not verifier:
        out.append(Finding("E", "verifier ID is missing (R9-04a)", w))
    else:
        if rx is not None and not rx.fullmatch(verifier):
            out.append(Finding("E", f"verifier {verifier!r} is not an individual ID matching actor_id_pattern (R9-04a)",
                               w))
        if verifier in _extraction_agents(prov):
            out.append(Finding("E", f"verifier {verifier!r} is an agent of the extraction; the person must be "
                                    "independent of the extraction (R9-04a)", w))
        elif verifier in system_ids(pkg):
            out.append(Finding("E", f"verifier {verifier!r} is a system account the package declares (a provenance "
                                    "agent of kind system or a system actor), not a person independent of the "
                                    "extraction (R9-04a)", w))
    refs_map, _ = level2.refs(pkg)
    out += [Finding("E", p, w) for p in pointer_problems(refs_map, sv.get("record_ref"), ("verification_record",),
                                                          "source verification record", "R9-04a")]
    return out


# ---- P2-TXT-01 ------------------------------------------------------------------------------------------------

RESERVED = {"lusmid_record_id", "is_synthetic", "source_id", "licence_id", "retrieved_at", "redaction_status",
            "value_kind", "tz_ambiguous"}
# R13-06: free text is pseudonymised before packaging. Values saying it was done, or that the record was checked and
# held nothing to remove (spec_issues_P28_gmp). Anything else ("pending", "not_redacted", "original") fails.
REDACTION_SHOWN = ("pseudonymised", "redacted", "partially_redacted", "anonymised", "not_needed", "no_personal_data")
REDACTION_VALUES = set(REDACTION_SHOWN) | {"pseudonymized", "partially-redacted", "anonymized", "not-needed",
                                           "no-personal-data"}
NOT_FREE_SUFFIX = re.compile(r"_(ref|version|uri|url|path|hash|sha256|tag|unit)$", re.I)
SPACE = re.compile(r"\S\s+\S")


# P53-A10: a constraints.pattern makes a field a code field (not free text, P23-11) only when it bounds the value
# set: it must reject every one of these sample texts (words separated by spaces). A pattern that accepts them
# (".*", "[\s\S]*", ".{0,500}") leaves the field to the value test below; an invalid pattern bounds nothing.
FREE_TEXT_SAMPLES = ("a b", "Ab cd", "Free text, several words.", "Line one\nline two")


def _pattern_bounds(pattern):
    try:
        rx = re.compile(str(pattern))
    except (re.error, TypeError):
        return False
    return not any(rx.fullmatch(s) for s in FREE_TEXT_SAMPLES)


def free_text_fields(pkg):
    """[(resource, schema, field)] of free-text fields (spec_issues_P23 row 8): a field with lusmid:freeText = true,
    or a string field that is not an identifier, code, reference, version, actor, ALCOA-mapped, vocabulary,
    categories, enum or bounding-pattern field (_pattern_bounds, P53-A10), and whose values contain words separated
    by spaces. lusmid:freeText = false opts a field out."""
    out = []
    for r, s in _gmp_tables(pkg):
        mapped = {v for v in alcoa_map(s).values() if isinstance(v, str)}
        actors = set(actor_fields(s))
        t = None
        for f in _fields(s):
            name = str(f.get("name", ""))
            flag = f.get("lusmid:freeText")
            if flag is True:
                out.append((r, s, f))
                continue
            if flag is False or f.get("type") != "string" or name in RESERVED or name in mapped or name in actors:
                continue
            if ID_NAME.search(name) or NOT_FREE_SUFFIX.search(name) or name.endswith("_id"):
                continue
            cons = f.get("constraints") if isinstance(f.get("constraints"), dict) else {}
            if any(k in f for k in ("lusmid:vocabulary", "categories", "enum", "lusmid:timezoneAssumed")) or \
                    "enum" in cons or ("pattern" in cons and _pattern_bounds(cons["pattern"])):
                continue
            if t is None:
                t = tables.read(pkg, r)
            if t.error:
                break
            mv = _missing_values(s, f)
            if any(isinstance(v, str) and not _is_missing(v, mv) and SPACE.search(v.strip())
                   for v in t.column(name) or []):
                out.append((r, s, f))
    return out


def _txt_applies(pkg):
    if free_text_fields(pkg):
        return True, ""
    return False, "no free-text fields in the GMP tables"


def _redaction_steps(pre):
    steps = pre.get("steps") if isinstance(pre, dict) else None
    return [st for st in steps or [] if isinstance(st, dict) and "redact" in _norm(st.get("kind")).lower()]


def _redaction_claims(q):
    out = []
    for cl in (q.get("claims") or []) if isinstance(q, dict) else []:
        if isinstance(cl, dict) and any("redact" in _norm(cl.get(k)).lower()
                                        for k in ("measure", "method_ref", "id", "sub_dimension")):
            out.append(cl)
    return out


@check("P2-TXT-01", "gmp_record: every free-text field has a per-record redaction_status column, and redaction is a "
       "step in evidence/preprocessing.json (R13-06)", level=2, applies=_txt_applies)
def txt_01(pkg, opts):
    c = Capped()
    pre_rel = level2.PREPROCESSING
    pre, pprobs = level2.preprocessing(pkg)
    for p in pprobs:
        c.add("E", f"{p} (R13-06)", pre_rel, "pre")
    steps = _redaction_steps(pre)
    prov, _ = level2.provenance(pkg)
    act_ids = {a.get("id") for a in (prov.get("activities") or []) if isinstance(a, dict)} \
        if isinstance(prov, dict) else set()
    for st in steps:
        if not st.get("parameters"):
            c.add("E", f"redaction step {st.get('id')!r} records no parameters (R13-06)", pre_rel, "params")
        if st.get("activity") and st["activity"] not in act_ids:
            c.add("E", f"redaction step {st.get('id')!r} names activity {st['activity']!r}, which provenance.json does "
                       "not list (R13-06)", pre_rel, "act")
    q, _ = level2.quality(pkg)
    claims = _redaction_claims(q)
    for r, s, f in free_text_fields(pkg):
        where, name, tname = str(r.get("path")), str(f.get("name")), table_name(r)
        fw = f"{where}#{name}"
        if "redaction_status" not in field_names(s):
            c.add("E", f"free-text field {name!r} has no per-record redaction_status column in its table (R13-06)", fw,
                  "col")
        else:
            t = tables.read(pkg, r)
            if not t.error:
                mvf, mvr = _missing_values(s, f), _missing_values(s, {})
                rs = t.column("redaction_status") or []
                for i, v in enumerate(t.column(name) or []):
                    if not _is_missing(v, mvf) and (i >= len(rs) or _is_missing(rs[i], mvr) or not _norm(rs[i])):
                        c.add("E", f"row {row_no(t.kind, i)}: free text in {name!r} has no redaction_status (R13-06)",
                              fw, "row")
                for i, v in enumerate(rs):
                    if _is_missing(v, mvr) or not _norm(v):
                        continue
                    if _norm(v).lower() not in REDACTION_VALUES:
                        c.add("E", f"row {row_no(t.kind, i)}: redaction_status {_norm(v)!r} does not say the free text "
                                   f"was pseudonymised before packaging; allowed: {', '.join(REDACTION_SHOWN)} (R13-06)",
                              f"{where}#redaction_status", "value")
        if pre is not None and not any(not st.get("fields") or f"{tname}.{name}" in st.get("fields") or
                                       name in st.get("fields") for st in steps):
            c.add("E", f"redaction of free-text field {tname}.{name} is not a step in {pre_rel} (R13-06)", fw, "step")
        if not any(not isinstance(cl.get("scope"), dict) or cl["scope"].get("table") in (None, tname)
                   for cl in claims):
            c.add("E", f"quality.json has no redaction-quality claim (false-redaction rate on a verified sample) for "
                       f"{tname} (R13-06)", fw, "claim")
    return c.done()


# ---- P2-REL-01 ------------------------------------------------------------------------------------------------

REPORT = "conformance_report.json"


def _report_problems(pkg, opts, canon):
    """The bound pre-release report is a report on this package that confirms the level being released
    (spec_issues_P28_gmp): canonical_hash equal to the recomputed canonical hash; record class and, when the report
    carries them, package name and dataset_version equal; level_confirmed at least the level of this run, capped
    at REPORTED_MAX (2) while Level 3 is provisional (R4-17, P40-C1)."""
    w = REPORT
    data, probs = level2.read_json(pkg, REPORT)
    if not isinstance(data, dict):
        return [Finding("E", f"the pre-release report cannot be read: {probs[0] if probs else 'not a JSON object'} "
                             "(R6-14 b)", w)]
    out = []
    p = data.get("package") if isinstance(data.get("package"), dict) else {}
    rh = _norm(p.get("canonical_hash")).lower()
    if not canon or rh != _norm(canon).lower():
        out.append(Finding("E", f"the pre-release report is for canonical hash {rh or 'none'!r}, not this package's "
                                f"{_norm(canon) or 'unknown'!r}: the release record cites a report on another package "
                                "or version (R6-14 b)", w))
    if p.get("record_class") is not None and p.get("record_class") != pkg.record_class:
        out.append(Finding("E", f"the pre-release report is for record_class {p.get('record_class')!r}, not "
                                f"{pkg.record_class!r} (R6-14 b)", w))
    for key, mine in (("name", pkg.descriptor.get("name")), ("dataset_version", pkg.lusmid.get("dataset_version"))):
        if p.get(key) is not None and _norm(p.get(key)) != _norm(mine):
            out.append(Finding("E", f"the pre-release report is for package {key} {p.get(key)!r}, not {mine!r} "
                                    "(R6-14 b)", w))
    lvl = data.get("level_confirmed")
    # R4-17: level_confirmed never exceeds REPORTED_MAX (2) while Level 3 is provisional, and the pre-release
    # report of a 3 / 3+C claim correctly says would_confirm false when R4-03 caps a critical package, for every
    # 3+C claim (module C not built) or when a P3 check failed. P2-REL-01 is a Level 2 check: it needs the report to
    # confirm Level 2 only; Level 3 is judged again by this run's own P3 checks (spec_issues_P40_C.md P40-C1).
    need = min(getattr(opts, "level", None) or 0, REPORTED_MAX)
    if not (isinstance(lvl, int) and not isinstance(lvl, bool) and lvl >= need):
        out.append(Finding("E", f"the pre-release report confirms level {lvl!r}, less than the level {need} being "
                                "released (R6-14 b)", w))
    return out


@check("P2-REL-01", "gmp_record in_gmp: release_ref.json holds a resolving package_release pointer bound to the "
       "package hash and citing the pre-release report (release-verification run, R6-14)", level=2)
def rel_01(pkg, opts):
    if not getattr(opts, "verify_release", False):
        raise NotRun(f"{PRE_RELEASE}: P2-REL-01 runs only in a release-verification run (--verify-release); the "
                     "package is not released for GMP use (R6-14)")
    rel = level2.RELEASE_REF
    data, probs = level2.release_ref(pkg)
    if data is None:
        return [Finding("E", f"{probs[0] if probs else rel + ' not found'}: the QA release record must be recorded "
                             "there (R6-14 b)", rel)]
    out = [Finding("E", f"{p} (R6-14)", rel) for p in probs]
    ptr = data.get("pointer") if isinstance(data.get("pointer"), dict) else {}
    if ptr.get("kind") != "package_release":
        out.append(Finding("E", f"release pointer is of kind {ptr.get('kind')!r}, not package_release (R6-14 b)", rel))
    ph = _norm(pkg.lusmid.get("package_hash")).lower()
    bound = _norm(ptr.get("bound_sha256")).lower()
    if not ph:
        out.append(Finding("E", "lusmid.package_hash is missing; the release record cannot be bound (R6-14 b)", rel))
    elif bound != ph:
        out.append(Finding("E", "release pointer bound_sha256 does not equal lusmid.package_hash (R6-14 b, R5-38)",
                           rel))
    canon = getattr(pkg, "canonical_hash", None)
    if canon and bound and bound != _norm(canon).lower():
        out.append(Finding("E", "release pointer bound_sha256 does not equal the recomputed canonical hash (R6-14 b)",
                           rel))
    appr, created = _dt(ptr.get("approved_at")), _dt(pkg.lusmid.get("created_at"))
    if appr and created and appr < created:
        out.append(Finding("E", f"release pointer approved_at {ptr.get('approved_at')} is earlier than lusmid.created_at "
                                f"{pkg.lusmid.get('created_at')}: a release cannot precede the package it releases "
                                "(R6-14 b)", rel))
    # owner decision 3 (9 Dec 2026, M3): the release binds the canonical content hash of the pre-release report
    # (no run time, no validator build fields); a plain file sha256, if also cited, must match the file
    report_sha = _norm(data.get("report_content_sha256")).lower()
    plain_sha = _norm(data.get("report_sha256")).lower()
    if not report_sha:
        out.append(Finding("E", "release_ref.json does not cite report_content_sha256, the content hash of the "
                                "pre-release report (R6-14 b, owner decision 3)", rel))
    elif not pkg.exists(REPORT):
        out.append(Finding("E", f"the pre-release report {REPORT} is not in the package folder; the release record "
                                "cites it and it is archived with the package (R6-14 b, c)", rel))
    else:
        rep, why = level2.read_json(pkg, REPORT)
        try:
            actual = content_sha256(rep) if isinstance(rep, dict) else None
            no_form = None
        except ValueError as e:  # P50: NaN, Infinity or a lone surrogate in the report has no RFC 8785 form
            actual, no_form = None, str(e)
        if no_form:
            out.append(Finding("E", f"the pre-release report {REPORT} has no RFC 8785 canonical form, so its content "
                                    f"hash cannot be computed: {no_form} (R6-14 b)", rel))
        elif actual is None:
            out.append(Finding("E", f"the pre-release report {REPORT} cannot be read as a JSON object, so its content "
                                    f"hash cannot be computed: {'; '.join(why)} (R6-14 b)", rel))
        elif actual != report_sha:
            out.append(Finding("E", "report_content_sha256 does not match the content hash of the pre-release "
                                    "conformance_report.json in the package folder (R6-14 b, owner decision 3)", rel))
        elif _norm(rep.get("report_content_sha256")).lower() not in ("", actual):
            out.append(Finding("E", "the pre-release report's own report_content_sha256 does not match its content: "
                                    "the report was edited after it was written (R6-14 b)", REPORT))
        elif plain_sha and level2.file_sha256(pkg, REPORT) != plain_sha:
            out.append(Finding("E", "report_sha256 does not match the pre-release conformance_report.json in the "
                                    "package folder (R6-14 b)", rel))
        else:
            out += _report_problems(pkg, opts, canon)
    if not ptr.get("ref_id"):
        return out
    status, rprobs = level2.resolve(opts, ptr, expect_kind="package_release", require_active=True)
    if status == "no-index":
        if any(f.severity == "E" for f in out):
            return out
        raise NotRun(f"cannot resolve the package_release pointer: {rprobs[0] if rprobs else 'no QMS index'}")
    if status != "resolved":
        out += [Finding("E", f"release pointer does not resolve: {p} (R6-14 b)", rel) for p in rprobs]
    elif report_sha:
        index, _, _ = level2.qms_index(opts)
        row = (index or {}).get(_norm(ptr["ref_id"]), {})
        cited = {b.strip().lower() for b in _norm(row.get("bound_sha256")).split(";") if b.strip()}
        if report_sha not in cited:
            out.append(Finding("E", "the QMS release record does not cite the content hash of the pre-release "
                                    "report (report_content_sha256) (R6-14 b, owner decision 3)", rel))
    return out
