"""Module C checks, builder B (P45): test plan, usage log, predictions, deviations. See build/STAGE4_DESIGN.md
section 5 ("Builder B") and the decisions in build/spec_issues_P45.md.

- P3C-LOG-01  The usage log is chronological with consistent counts; every model version in predictions and
              bindings appears in it; loader events reconcile with it (R6-45)
- P3C-TPL-01  The test plan's bound hash equals the sealed test package hash; on a mismatch the check fails with the
              message "dataset changed since approval: change-control reference required" (R6-46, R6-18)
- P3C-TPL-02  Every subgroup has an acceptance-criterion pointer; a baseline (or a justified n/a) is present; the
              test-plan approval precedes the first usage entry (R6-46)
- P3C-PRD-01  Every test record has a prediction row or a justified "unused" entry; confidence, threshold and
              decision columns are present; attribution_ref is present (R6-47)
- P3C-DEV-01  Every failure or unused-data entry has a deviation pointer or a justification (R6-48)

Inputs come through lusmid.level3c (and level2 / level3). The registry runs a P3C check only for a 3+C claim and
scoping only on a development package. LOG-01, TPL-01, PRD-01 and DEV-01 need the sealed test package
(level3c.sealed_package raises NotRun outside a custody run, R15-05); TPL-02 runs on the development package alone.
A pointer that cannot be resolved because no QMS index was given is reported format-only (W), never a silent pass.

P49 fixes (build/spec_issues_P49_B.md): a test_plan_ref.json that is not a JSON object is an E, never a crash
(P49-B1, P49-B9). TPL-02 compares approved_at with the test-plan pointer's approved_at in refs.json and its QMS index
row, and the latest of these times must precede the first use (P49-B3). DEV-01 fails when the authoritative log has no
outcome column or a row with an empty outcome: a failure could not be seen (P49-B5). LOG-01 checks that every user_id
is a pseudonymous individual ID (P49-B7). PRD-01 requires coverage of every test record per model version tested in
an acceptance run (P49-B12). Findings about sealed records name positions and counts, never a test record ID, because
they appear in the development package's report (R6-43, P48-1, P49-B10).
"""
import datetime as dt
import math
from collections import Counter

from .. import level2, level3, level3c
from ..registry import Finding, check
from .p1_tables import Capped
from .p2_gmp_l1 import EMAIL, PERSON, TITLED

LOG, PLAN, PRED = level3c.TEST_USAGE_LOG, level3c.TEST_PLAN_REF, level3c.PREDICTIONS
EVENTS, BINDINGS = level3c.TEST_EVENTS, level3.MODEL_BINDINGS
# spec row P3C-TPL-01 (4.7): the exact message on a mismatch of the bound hash
DATASET_CHANGED = "dataset changed since approval: change-control reference required"
OUTCOMES = ("pass", "fail")  # test_usage_log.csv optional column outcome (P42-4); empty = not recorded
FAIL = "fail"


# ---- shared helpers (this module only) ----------------------------------------------------------------------

def _s(v):
    """A cell as stripped text; None and NaN are empty."""
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return ""
    return str(v).strip()


def _time(v):
    """An aware datetime from RFC 3339 text with offset or a native aware timestamp, else None."""
    if isinstance(v, dt.datetime):
        return v if v.tzinfo is not None and v.tzinfo.utcoffset(v) is not None else None
    return level2.parse_datetime(_s(v))


class Pointers:
    """Resolves pointers named by ref_id in the development package's evidence/refs.json (R5-13) against the QMS
    index (R13-10). E for an empty, unlisted, wrong-kind, unresolved or mismatched pointer; pointers that could not
    be resolved because no QMS index was given are collected and reported as one format-only W (R15-03)."""

    def __init__(self, dev, opts, rule):
        self.dev, self.opts, self.rule = dev, opts, rule
        self.offline = []

    def check(self, ref_id, label, where, kind=None):
        """[Finding] for one pointer (E only); a no-index pointer is remembered for done()."""
        rid = _s(ref_id)
        if not rid:
            return [Finding("E", f"{label}: no pointer given ({self.rule})", where)]
        if rid not in level2.refs(self.dev)[0]:
            return [Finding("E", f"{label} {rid!r} is not listed in {level2.REFS} ({self.rule}, R5-13)", where)]
        status, probs = level2.resolve_ref_id(self.dev, self.opts, rid, expect_kind=kind)
        if status == "resolved":
            return []
        if status == "no-index":
            if rid not in self.offline:
                self.offline.append(rid)
            return []
        return [Finding("E", f"{label} {rid!r} does not resolve: {'; '.join(probs[:3])} ({self.rule}, R13-10)",
                        where)]

    def done(self, where):
        if not self.offline:
            return []
        names = ", ".join(repr(r) for r in self.offline)
        return [Finding("W", f"no QMS index given (--qms-index), or it cannot be opened: the pointer(s) {names} are "
                             f"listed in {level2.REFS} but were checked for format only, not resolved ({self.rule}, "
                             f"R13-10)", where)]


def _sealed_missing(rel, problems, rule, what):
    """E when a test-run output of the sealed test package cannot be read."""
    why = problems[0] if problems else f"{rel} cannot be read"
    return Finding("E", f"the sealed test package's {rel} is needed to check {what}, but: {why} ({rule})",
                   f"sealed:{rel}")


# ---- P3C-LOG-01 (R6-45) ---------------------------------------------------------------------------------------

def _use_time_raw(r):
    """The time of a use as written: the first non-empty column of level3.USE_TIME_COLUMNS (used_at, or its alias
    first_acceptance_test_at, R6-45a; CODE01-B CC-36)."""
    for col in level3.USE_TIME_COLUMNS:
        if _s(r.get(col)):
            return _s(r.get(col))
    return ""


def _event_key(r):
    raw = _use_time_raw(r)
    t = _time(raw)
    return (t.astimezone(dt.timezone.utc) if t else raw, _s(r.get("model_id")),
            _s(r.get("model_version")), _s(r.get("purpose")))


def _pair(r):
    """The model of a row: the pair (model_id, model_version) (6.14, R6-45, R6-47; P56b Z2, CODE01-B CC-25)."""
    return (_s(r.get("model_id")), _s(r.get("model_version")))


def _show_pair(p):
    return f"model {p[0] or '(no model_id)'} version {p[1] or '(no model_version)'}"


def plan_models(dev):
    """[(model_id, model_version)] the test plan names (test_plan_ref.json `models_under_test`, CODE01-B CC-25: the
    text names no key, build decision), or None when the plan names none."""
    tp, _ = level3c.test_plan_ref(dev)
    v = tp.get("models_under_test") if isinstance(tp, dict) else None
    if not isinstance(v, list) or not v:
        return None
    return [_pair(m) for m in v if isinstance(m, dict)]


def _show_key(k):
    t, mid, ver, purpose = k
    t = t.isoformat() if isinstance(t, dt.datetime) else t
    return f"used_at {t}, model {mid} {ver}, purpose {purpose}"


def _user_id_problem(dev, uid):
    """Why a usage-log user_id is not a pseudonymous individual ID (R6-45, 3.17, owner decision 5), or ''. A value
    that looks like a name or an e-mail address is not repeated in the message (P49-B7)."""
    if not uid:
        return "user_id is empty; each use names the individual who ran it by a pseudonymous user ID"
    if EMAIL.search(uid):
        return "user_id looks like an e-mail address, not a pseudonymous user ID (3.17)"
    if PERSON.fullmatch(uid) or TITLED.search(uid):
        return "user_id looks like a person's name, not a pseudonymous user ID (3.17)"
    why = level2.individual_id(dev, uid)
    if why == "pattern":
        return f"user_id {uid!r} does not match lusmid.actor_id_pattern, so it is not an individual ID of the site"
    if why == "system":
        return f"user_id {uid!r} is a declared system ID, not an individual"
    return ""


@check("P3C-LOG-01", "The usage log is chronological with consistent counts; every model version in predictions and "
       "bindings appears in it; loader events reconcile with it (R6-45)", level=3)
def log_01(dev, opts):
    rule = "R6-45"
    sealed = level3c.sealed_package(opts)
    c = Capped()
    rows, header, problems = level3c.usage_log(sealed)
    if rows is None:
        return [_sealed_missing(LOG, problems, rule, "the authoritative usage log")]
    where = f"sealed:{LOG}"
    for p in problems:
        c.add("E", f"the authoritative usage log: {p}", where, "columns")  # p names its clause (R6-45)
    # the development package carries a byte-identical copy (build/spec_issues_P42.md P42-3)
    own, theirs = level2.file_sha256(dev, LOG), level2.file_sha256(sealed, LOG)
    if own is None:
        c.add("E", f"the development package has no copy of {LOG}; it carries a byte-identical copy of the "
                   f"authoritative log exported from the controlled repository ({rule}, P42-3)", LOG, "copy")
    elif own != theirs:
        c.add("E", f"the development package's {LOG} is not a byte-identical copy of the authoritative log in the "
                   f"sealed test package (sha256 {own[:12]}... and {theirs[:12]}...); the repository's log is "
                   f"authoritative ({rule}, P42-3)", LOG, "copy")
    # chronological order of used_at
    prev = None
    for i, r in enumerate(rows, start=2):
        raw = _s(r.get("used_at"))
        t = _time(raw)
        if t is None:
            c.add("E", f"row {i}: used_at {raw!r} is not an RFC 3339 date-time with offset, so the log cannot be "
                       f"shown to be chronological ({rule})", where, "time")
            continue
        if prev is not None and t < prev[1]:
            c.add("E", f"row {i}: used_at {raw} is earlier than row {prev[0]} ({prev[2]}); the usage log is not in "
                       f"chronological order ({rule})", where, "order")
        prev = (i, t, raw)
    # consistent counts: one row per run
    seen = {}
    for i, r in enumerate(rows, start=2):
        run = _s(r.get("run_ref"))
        if not run:
            c.add("E", f"row {i}: run_ref is empty; each use names its run in the controlled repository ({rule})",
                  where, "run")
        elif run in seen:
            c.add("E", f"run_ref {run!r} appears in rows {seen[run]} and {i}; the log has one row per run, so the "
                       f"counts are not consistent ({rule})", where, "run")
        else:
            seen[run] = i
    # user_id is a pseudonymous individual ID (R6-45; owner decision 5, level2.individual_id; P49-B7)
    if "user_id" in header:
        for i, r in enumerate(rows, start=2):
            why = _user_id_problem(dev, _s(r.get("user_id")))
            if why:
                c.add("E", f"row {i}: {why} ({rule}, P49-B7)", where, "user")
    # the models (model_id, model_version) of the predictions and of the test plan appear in the log (R6-45; CC-25)
    logged_pairs = {_pair(r) for r in rows}
    preds, _ph, pprobs = level3c.predictions(sealed)
    if preds is None:
        c.add("E", f"the sealed test package's {PRED} cannot be read ({pprobs[0] if pprobs else 'unreadable'}), "
                   f"so its models cannot be found in the usage log ({rule})", f"sealed:{PRED}", "pred")
    else:
        for pair in sorted({_pair(p) for p in preds if any(_pair(p))} - logged_pairs):
            c.add("E", f"{PRED} has predictions of {_show_pair(pair)}, which the usage log does not record; every "
                       f"test use is logged, and a model is the pair (model_id, model_version) ({rule})", where,
                  "version")
    planned = plan_models(dev)
    if planned is not None:
        for pair in sorted(set(planned) - logged_pairs):
            c.add("E", f"the test plan ({PLAN} models_under_test) names {_show_pair(pair)}, which the usage log does "
                       f"not record ({rule})", where, "version")
    else:  # the plan names no model: the models of the bindings are the models under test (4.7 row P3C-LOG-01)
        binds, _bh, bprobs = level3.model_bindings(dev)
        for b in binds or []:
            pair = _pair(b)
            if pair[1] and pair not in logged_pairs:
                c.add("E", f"{BINDINGS} binds {_show_pair(pair)}, which the usage log does not record; with no "
                           f"models_under_test in {PLAN}, every model in the bindings appears in the log ({rule})",
                      where, "version")
    # loader events (evidence/test_events.csv) reconcile with the log, both ways
    events, eh, eprobs = level3c.test_events(dev)
    if events is not None:
        if eprobs:
            c.add("E", f"{EVENTS}: {eprobs[0]}; the loader's events cannot be reconciled ({rule})", EVENTS, "events")
        else:
            acc = level3.ACCEPTANCE_TEST
            n_log = sum(1 for r in rows if _s(r.get("purpose")) == acc)
            n_ev = sum(1 for r in events if _s(r.get("purpose")) == acc)
            if n_log != n_ev:
                c.add("E", f"the usage log has {n_log} acceptance-test row(s) but the loader's {EVENTS} has {n_ev}; "
                           f"the counts must agree ({rule})", where, "count")
            log_keys = Counter(_event_key(r) for r in rows)
            ev_keys = Counter(_event_key(r) for r in events)
            for k in sorted((ev_keys - log_keys).elements(), key=str):
                c.add("E", f"loader event ({_show_key(k)}) in {EVENTS} has no matching row in the usage log; the "
                           f"repository's log is authoritative and loader events must reconcile with it ({rule})",
                      EVENTS, "reconcile")
            for k in sorted((log_keys - ev_keys).elements(), key=str):
                c.add("E", f"usage log row ({_show_key(k)}) has no matching loader event in {EVENTS} ({rule})",
                      where, "reconcile")
    return c.done()


# ---- P3C-TPL-01 (R6-46, R6-18) --------------------------------------------------------------------------------

def _plan(dev, rule):
    """(test_plan_ref.json dict or None, [Finding]) with schema problems as E. A missing file, a file that is not
    JSON and a JSON value that is not an object (null, a list, ...) are each an E, never a crash (P49-B1, P49-B9)."""
    tp, problems = level3c.test_plan_ref(dev)
    need = f"the development package of a 3+C set holds the approved test-plan reference ({rule})"
    if not dev.exists(PLAN):
        return None, [Finding("E", f"{PLAN} not found: {need}", PLAN)]
    unreadable = [p for p in problems if "is not valid UTF-8 JSON" in p or "not a JSON object" in p]
    if unreadable:  # level2.read_json names a non-object root (P50): "... holds a JSON array, not a JSON object"
        return None, [Finding("E", f"{unreadable[0]}: {need}", PLAN)]
    if not isinstance(tp, dict):
        kind = "JSON null" if tp is None else f"a JSON {_json_type(tp)}"
        return None, [Finding("E", f"{PLAN} holds {kind}, not a JSON object: {need}", PLAN)]
    return tp, level3.findings_from(problems, rule, PLAN)


def _json_type(v):
    if isinstance(v, bool):
        return "boolean"
    if isinstance(v, (int, float)):
        return "number"
    return {list: "array", str: "string"}.get(type(v), type(v).__name__)


@check("P3C-TPL-01", "The test plan's bound hash equals the sealed test package hash; on a mismatch the check fails "
       "with \"dataset changed since approval: change-control reference required\" (R6-46, R6-18)", level=3)
def tpl_01(dev, opts):
    rule = "R6-46"
    sealed = level3c.sealed_package(opts)
    tp, out = _plan(dev, rule)
    if tp is None:
        return out
    ptr = Pointers(dev, opts, rule)
    out += ptr.check(tp.get("test_plan_ref"), "test_plan_ref", PLAN, kind="test_plan")
    got = level3c.sealed_hash(sealed)
    want = _s(tp.get("sealed_test_package_hash")).lower()
    cc = tp.get("change_control_ref")
    cc_given = bool(_s(cc))
    cc_findings = ptr.check(cc, "change_control_ref", PLAN, kind="change_control") if cc_given else []
    if got is None:
        out.append(Finding("E", f"the sealed hash of the sealed test package cannot be computed (its datapackage.json "
                                f"is not hashable), so the test plan's bound hash cannot be compared ({rule})",
                           "sealed:datapackage.json"))
    elif want != got:
        detail = (f"the approved test plan binds the sealed hash {want[:12] or '(none)'}..., but the sealed test "
                  f"package given with --custody-env has the sealed hash {got[:12]}...")
        if not cc_given:
            out.append(Finding("E", DATASET_CHANGED, f"{PLAN}#sealed_test_package_hash"))
            out.append(Finding("E", f"{detail}; the package set is blocked until a change-control pointer is "
                                    f"recorded in change_control_ref (R6-18, {rule})", PLAN))
        elif cc_findings:
            out.append(Finding("E", DATASET_CHANGED, f"{PLAN}#sealed_test_package_hash"))
            out.append(Finding("E", f"{detail}; the recorded change_control_ref does not release the block because "
                                    f"it does not resolve (R6-18, {rule})", PLAN))
        else:
            out.append(Finding("W", f"dataset changed since approval: {detail}; change-control reference "
                                    f"{_s(cc)!r} is recorded, which releases the block (R6-18). Confirm that the "
                                    f"change control covers the test plan for the changed data ({rule})", PLAN))
    out += cc_findings
    return out + ptr.done(PLAN)


# ---- P3C-TPL-02 (R6-46) ---------------------------------------------------------------------------------------

def _first_use(dev, rule):
    """(earliest use of any purpose as aware datetime or None, source file or None when neither file exists,
    [Finding]). Read from the development package's copy of the usage log and the loader's test_events.csv (the
    earlier of the two counts); an unreadable time is E, because it may hide an earlier use."""
    out, found, sources = [], [], []
    for order, (rel, reader) in enumerate(((LOG, level3c.usage_log), (EVENTS, level3c.test_events))):
        rows, header, _ = reader(dev)
        if rows is None:
            continue
        sources.append(rel)
        for i, r in enumerate(rows, start=2):
            raw = _use_time_raw(r)  # CC-36: used_at or first_acceptance_test_at
            t = _time(raw)
            if t is None:
                out.append(Finding("E", f"{rel} row {i}: used_at {raw!r} is not an RFC 3339 date-time with offset, "
                                        f"so the test-plan approval cannot be shown to precede it ({rule})", rel))
            else:
                found.append((t, order, rel))  # on a tie the usage log is named
    if not sources:
        return None, None, out
    if not found:
        return None, sources[0], out
    first = min(found)
    return first[0], first[2], out


@check("P3C-TPL-02", "Every subgroup has an acceptance-criterion pointer; a baseline (or a justified n/a) is present; "
       "the test-plan approval precedes the first usage entry (R6-46)", level=3)
def tpl_02(dev, opts):
    rule = "R6-46"
    tp, out = _plan(dev, rule)
    if tp is None:
        return out
    ptr = Pointers(dev, opts, rule)
    crit = [a for a in level3.as_list(tp.get("acceptance_criteria")) if isinstance(a, dict)]
    by_sub = {}
    for a in crit:
        by_sub.setdefault(_s(a.get("subgroup")), []).append(a)
    sgs = level3.subgroups(dev)
    for sg in sgs:
        if sg["id"] not in by_sub:
            out.append(Finding("E", f"subgroup {sg['id']!r} (intended_use.json) has no acceptance_criteria entry; "
                                    f"the SME sets an acceptance criterion per subgroup before testing ({rule})",
                               PLAN))
    if not sgs and not crit:
        out.append(Finding("E", f"acceptance_criteria is empty: the test plan points to at least one acceptance "
                                f"criterion set by the SME ({rule})", PLAN))
    for a in crit:
        out += ptr.check(a.get("criterion_ref"), f"acceptance criterion of subgroup {_s(a.get('subgroup'))!r}", PLAN)
    base = tp.get("baseline")
    if isinstance(base, dict):
        if base.get("not_applicable") is True:
            out += ptr.check(base.get("justification_ref"), "baseline not_applicable justification_ref", PLAN)
        elif _s(base.get("performance")) and _s(base.get("data_ref")):
            out += ptr.check(base.get("data_ref"), "baseline data_ref", PLAN)
        else:
            out.append(Finding("E", f"baseline gives neither the performance of the process being replaced with its "
                                    f"data_ref nor not_applicable true with a justification_ref ({rule})", PLAN))
    else:
        out.append(Finding("E", f"baseline is missing: the performance of the process being replaced with its data "
                                f"pointer, or n/a with a justification for a new process ({rule})", PLAN))
    raw = _s(tp.get("approved_at"))
    approved = _time(tp.get("approved_at"))
    first, src, fout = _first_use(dev, rule)
    out += fout
    times = []  # (aware datetime, as written, where it is recorded)
    if approved is None:
        out.append(Finding("E", f"approved_at {raw!r} is not an RFC 3339 date-time with offset ({rule})", PLAN))
    else:
        times.append((approved, raw, PLAN))
    # P49-B3: the hand-entered approved_at must equal the approval time of the QMS record of the plan
    for where_from, qraw in _pointer_approvals(dev, opts, tp.get("test_plan_ref")):
        t = _time(qraw)
        if t is None:
            out.append(Finding("E", f"{where_from} gives approved_at {qraw!r}, which is not an RFC 3339 date-time with "
                                    f"offset, so the test-plan approval time cannot be confirmed ({rule}, P49-B3)", PLAN))
            continue
        if approved is not None and t != approved:
            out.append(Finding("E", f"approved_at {raw} in {PLAN} differs from the approval time {qraw} that "
                                    f"{where_from} records; the approval time is the QMS record's, not a value "
                                    f"entered by hand ({rule}, P49-B3)", PLAN))
        times.append((t, qraw, where_from))
    if times and src is None:
        out.append(Finding("E", f"neither {LOG} nor {EVENTS} is in the development package, so the test-plan "
                                f"approval cannot be shown to precede the first use of the test data ({rule})", PLAN))
    elif times and first is not None:
        latest = max(times, key=lambda x: x[0])
        if not latest[0] < first:
            shown = "" if latest[2] == PLAN else f" ({latest[2]})"
            out.append(Finding("E", f"the test plan was approved at {latest[1]}{shown}, which is not earlier than the "
                                    f"first usage entry in {src} ({first.isoformat()}); the plan is approved before "
                                    f"the test data is used ({rule})", PLAN))
    return out + ptr.done(PLAN)


def _pointer_approvals(dev, opts, ref_id):
    """[(where it is recorded, approved_at as written)] for the test-plan pointer named by test_plan_ref: its
    approved_at in evidence/refs.json and the approved_at of its QMS index row (when an index is given). Only a
    pointer of kind test_plan counts; a wrong kind is reported by P3C-TPL-01 (P49-B3)."""
    rid = _s(ref_id)
    p = level2.refs(dev)[0].get(rid)
    if not isinstance(p, dict) or p.get("kind") != "test_plan":
        return []
    out = []
    if _s(p.get("approved_at")):
        out.append((f"the test-plan pointer {rid!r} in {level2.REFS}", _s(p.get("approved_at"))))
    index, _problem, _missing = level2.qms_index(opts)
    row = (index or {}).get(rid)
    if row is not None and _s(row.get("approved_at")):
        out.append((f"the QMS index row of {rid!r}", _s(row.get("approved_at"))))
    return out


# ---- P3C-PRD-01 (R6-47) ---------------------------------------------------------------------------------------

def _split_positions(sealed):
    """{(table, record_id): row number in the sealed test package's splits.csv (header = row 1)}, so findings can
    point at a test record without naming its ID (R6-43, P48-1)."""
    rows, header, _ = level3.splits_rows(sealed)
    names = level3.split_table_names(sealed)
    default = names[0] if len(names) == 1 else ""
    out = {}
    for i, r in enumerate(rows or [], start=2):
        table = _s(r.get("table")) if "table" in header else default
        out.setdefault((table or default, _s(r.get("record_id"))), i)
    return out


def _rows_shown(nums, limit=10):
    nums = sorted(n for n in nums if n)
    shown = ", ".join(str(n) for n in nums[:limit])
    return shown + (f" and {len(nums) - limit} more" if len(nums) > limit else "")


def _tested_pairs(sealed, preds):
    """Models (model_id, model_version) whose coverage of the test records is checked: those of the acceptance-test
    runs in the sealed test package's usage log; when it records none, those of the prediction rows. [None] (any
    model) when neither names one (P49-B12; a model is the pair, CODE01-B CC-25)."""
    log, _h, _p = level3c.usage_log(sealed)
    acc = {_pair(r) for r in log or [] if _s(r.get("purpose")) == level3.ACCEPTANCE_TEST and _pair(r)[1]}
    if not acc:
        acc = {_pair(r) for r in preds if _s(r.get("decision")) != level3c.UNUSED_DECISION and _pair(r)[1]}
    return sorted(acc) or [None]


def _not_text(v):
    """A hint when a record_id is not stored as text (an integer drops leading zeros of an ID such as 0048)."""
    if v is None or isinstance(v, str):
        return ""
    return (f" (record_id is stored as {type(v).__name__}, not text: an ID with leading zeros cannot match the "
            f"splits.csv record_id)")


@check("P3C-PRD-01", "Every test record has a prediction row or a justified \"unused\" entry; confidence, threshold "
       "and decision are present; attribution_ref is present and listed (R6-47)", level=3)
def prd_01(dev, opts):
    rule = "R6-47"
    sealed = level3c.sealed_package(opts)
    rows, header, problems = level3c.predictions(sealed)
    if rows is None:
        return [_sealed_missing(PRED, problems, rule, "the predictions on the test records")]
    where = f"sealed:{PRED}"
    c = Capped()
    for p in problems:
        c.add("E", p, where, "columns")  # the reader's problem names its clause (6.14.5 R6-47)
    if "record_id" not in header:
        return c.done()
    tables = level3.split_table_names(sealed)
    several = len(tables) > 1
    default = tables[0] if len(tables) == 1 else ""
    if several and "table" not in header:
        c.add("E", f"the sealed test package has {len(tables)} split tables, so {PRED} needs a table column to "
                   f"name each record's table ({rule})", where, "columns")
    tests = level3c.test_records(sealed)
    refs = level2.refs(dev)[0]
    # the report belongs to the development package, which holds no test ID (R6-43): rows are named by position
    # covered: model pair -> {key}; an unused row may leave the version, or the whole pair, empty: it then covers
    # every version of its model (model_id, ''), or every model ('', '') (P49-B12)
    covered, seen = {}, {}
    for i, r in enumerate(rows, start=1):
        rid = _s(r.get("record_id"))
        table = _s(r.get("table")) or default
        if not rid:
            c.add("E", f"prediction row {i}: record_id is empty ({rule})", where, "empty")
            continue
        key = (table, rid)
        if key not in tests:
            c.add("E", f"prediction row {i}: its record_id is not a test record of the sealed test package (no "
                       f"test-split row in its splits.csv){_not_text(r.get('record_id'))}; predictions are made on "
                       f"the test records only ({rule})", where, "not-test")
            continue
        pair = _pair(r)
        decision = _s(r.get("decision"))
        if decision == level3c.UNUSED_DECISION and not pair[1]:
            covered.setdefault((pair[0], ""), set()).add(key)
        elif pair[1]:
            covered.setdefault(pair, set()).add(key)
        dup = (table, rid, pair)
        if dup in seen:
            c.add("E", f"prediction rows {seen[dup]} and {i} give the same test record for {_show_pair(pair)} "
                       f"({rule})", where, "duplicate")
        else:
            seen[dup] = i
        if decision == level3c.UNUSED_DECISION:
            if not _s(r.get("justification_ref")):
                c.add("E", f"prediction row {i}: the test record is marked unused but has no justification_ref; test "
                           f"data left unused is justified ({rule}, R6-48)", where, "unused")
            continue
        missing = [col for col in ("model_id", "model_version", "prediction", "confidence", "threshold", "decision")
                   if col in header and not _s(r.get(col))]
        if missing:
            c.add("E", f"prediction row {i}: {', '.join(missing)} empty; every prediction records its confidence, "
                       f"threshold and decision ({rule})", where, "values")
        att = _s(r.get("attribution_ref"))
        if "attribution_ref" in header:
            if not att:
                c.add("E", f"prediction row {i}: attribution_ref is empty; each prediction points to its attribution "
                           f"artefact (SHAP, LIME, heat map or other) ({rule})", where, "attribution")
            elif att not in refs:
                c.add("E", f"prediction row {i}: attribution_ref {att!r} is not listed in {level2.REFS} ({rule}, "
                           f"R5-13)", where, "attribution")
    # coverage per model pair tested in an acceptance run (P49-B12, CC-25); counts and splits.csv rows, never IDs
    pos = None
    every = covered.get(("", ""), set())
    for pair in _tested_pairs(sealed, rows):
        have = every | (set().union(*covered.values()) if pair is None else
                        covered.get(pair, set()) | covered.get((pair[0], ""), set()))
        missing_recs = tests - have
        if not missing_recs:
            continue
        pos = pos if pos is not None else _split_positions(sealed)
        of = "" if pair is None else f" of {_show_pair(pair)} (tested in an acceptance run)"
        c.add("E", f"{len(missing_recs)} of the {len(tests)} test records have no prediction row{of} and no "
                   f"justified unused entry (sealed test package's splits.csv rows "
                   f"{_rows_shown(pos.get(k, 0) for k in missing_recs)}) ({rule})", where, "missing")
    return c.done()


# ---- P3C-DEV-01 (R6-48) ---------------------------------------------------------------------------------------

@check("P3C-DEV-01", "Every failed test run has a resolved deviation pointer and every test record left unused a "
       "resolved justification (R6-48)", level=3)
def dev_01(dev, opts):
    rule = "R6-48"
    sealed = level3c.sealed_package(opts)
    out = []
    ptr = Pointers(dev, opts, rule)
    rows, header, problems = level3c.usage_log(sealed)
    log_where = f"sealed:{LOG}"
    if rows is None:
        out.append(_sealed_missing(LOG, problems, rule, "which test runs failed"))
    elif "outcome" not in header:
        # P49-B5: with no outcome a failure cannot be seen, so the rule cannot be checked: never a silent pass
        out.append(Finding("E", f"the authoritative usage log has no outcome column, so a failed test run cannot be "
                                f"seen and the rule that every failure has a QMS deviation pointer cannot be checked; "
                                f"record outcome (pass or fail) for every run ({rule}, P42-4, P49-B5)", log_where))
    else:
        empty = []
        for i, r in enumerate(rows, start=2):
            outcome = _s(r.get("outcome")).lower()
            run = _s(r.get("run_ref")) or f"row {i}"
            if not outcome:
                empty.append(i)
            elif outcome not in OUTCOMES:
                out.append(Finding("E", f"usage log row {i}: outcome {_s(r.get('outcome'))!r} is not pass or fail, so "
                                        f"a failure may go unrecorded ({rule})", log_where))
            dref = _s(r.get("deviation_ref"))
            if outcome == FAIL and not dref:
                out.append(Finding("E", f"test run {run!r} failed but has no deviation_ref; every failure has a QMS "
                                        f"deviation pointer ({rule})", log_where))
            elif dref:
                out += ptr.check(dref, f"deviation_ref of test run {run!r}", log_where, kind="deviation")
        if empty:
            out.append(Finding("E", f"usage log row(s) {_rows_shown(empty)}: outcome is empty, so whether the run "
                                    f"failed is not recorded and the rule that every failure has a QMS deviation "
                                    f"pointer cannot be checked ({rule}, P42-4, P49-B5)", log_where))
    preds, pheader, pprobs = level3c.predictions(sealed)
    pred_where = f"sealed:{PRED}"
    if preds is None:
        out.append(_sealed_missing(PRED, pprobs, rule, "which test records were left unused"))
    else:
        # rows by position only: this report belongs to the development package (R6-43, P48-1)
        for i, r in enumerate(preds, start=1):
            if _s(r.get("decision")) == level3c.UNUSED_DECISION:
                just = _s(r.get("justification_ref"))
                if not just:
                    out.append(Finding("E", f"prediction row {i}: the test record was left unused without a "
                                            f"justification_ref; test data left unused has a justification ({rule})",
                                       pred_where))
                else:
                    out += ptr.check(just, f"justification_ref of the unused test record in prediction row {i}",
                                     pred_where)
            dref = _s(r.get("deviation_ref"))
            if dref:
                out += ptr.check(dref, f"deviation_ref of prediction row {i}", pred_where, kind="deviation")
    return out + ptr.done(log_where if rows is not None else pred_where)
