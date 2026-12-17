"""Level 3 checks P3-MON-01, P3-BND-01, P3-HIT-01, P3-DEC-01, P3-USE-01 (Stage 3, P36). See build/STAGE3_DESIGN.md.

Spec rows: clause 4.6 table; R6-36 (monitoring baseline), R6-37 (model bindings), R6-38 (human-in-the-loop log),
R6-13 / R4-16 / R9-05a (GMP-decision files bound in both directions), R6-45a (test uses). Decisions where the
spec is silent: build/spec_issues_P36.md.

Inputs are read only through lusmid.level2 / lusmid.level3, which return problems instead of raising. Every `*_ref`
value read here must be listed in evidence/refs.json (R5-13). No network access (R15-03).
"""
import datetime as dt
import re

from .. import level2, level3, level3c, schemas, scoping, versions
from ..registry import Finding, NotRun, check

HEX64 = re.compile(r"^[0-9a-f]{64}$")
MAX = 20


def _cap(findings, rule, where, sev="E"):
    """At most MAX findings of one kind plus a count (like level3.findings_from)."""
    if len(findings) <= MAX:
        return findings
    return findings[:MAX] + [Finding(sev, f"{len(findings) - MAX} more problems of this kind ({rule})", where)]


def _n(v):
    return "" if v is None else str(v).strip()


def _list(v):
    """v when it is a list, else []: a non-list where the schema wants an array is a schema problem, reported as a
    finding, never an internal error (P40-C3)."""
    return v if isinstance(v, list) else []


def _with_schema(pkg, rel, reader, iri):
    """(data, problems) from a level3 JSON reader, with the schema problems recomputed. level2.read_json caches by
    path only, and P1-REF-01 reads every evidence JSON without a schema first, so the cached problems can lack the
    schema errors (spec_issues_P36.md P36-1; shared fix proposed). Duplicates are dropped."""
    data, probs = reader(pkg)
    if data is None:
        return data, probs
    own = [f"{rel}: {p}: {m}" for p, m in level2.schema_errors(iri, data)]
    return data, list(dict.fromkeys(list(probs) + own))


# ---- P3-MON-01 ----------------------------------------------------------------------------------------------

def _data_fields(pkg):
    """{table name: set of column names} for every data table."""
    out = {}
    for r, s in level2.data_tables(pkg):
        fields = s.get("fields") if isinstance(s, dict) else None
        out[str(r.get("name"))] = {str(f.get("name")) for f in _list(fields) if isinstance(f, dict)}
    return out


@check("P3-MON-01", "A monitoring baseline exists for every model input feature listed in the intended use "
       "(R6-36)", level=3)
def mon_01(pkg, opts):
    rel = level3.MONITORING_BASELINE
    mb, probs = _with_schema(pkg, rel, level3.monitoring_baseline, schemas.MONITORING_BASELINE_IRI)
    if mb is None:
        return level3.findings_from(probs, "R6-36", rel)
    out = level3.findings_from(probs, "R6-36", rel)
    wanted = level3.input_features(pkg)
    if not wanted:
        out.append(Finding("E", f"{level3.INTENDED_USE} lists no input_features, so the baseline cannot be matched "
                                f"to the model inputs (R6-36)", level3.INTENDED_USE))
    entries = [e for e in _list(mb.get("features")) if isinstance(e, dict)] if isinstance(mb, dict) else []
    seen = {}
    for e in entries:
        seen.setdefault(_n(e.get("feature")), []).append(e)
    for f in wanted:
        if f not in seen:
            out.append(Finding("E", f"input feature {f!r} of the intended use has no baseline entry (R6-36)", rel))
        elif len(seen[f]) > 1:
            out.append(Finding("E", f"input feature {f!r} has {len(seen[f])} baseline entries; one entry per input "
                                    f"feature (R6-36)", rel))
    for f in seen:
        if f and wanted and f not in wanted:
            out.append(Finding("W", f"baseline entry {f!r} names no input feature of the intended use (R6-36)", rel))
    cols = _data_fields(pkg)
    for i, e in enumerate(entries):
        field = _n(e.get("field"))
        table, _, col = field.partition(".")
        if not field:
            continue  # schema problem, reported above
        if table not in cols:
            out.append(Finding("E", f"features[{i}] field {field!r}: {table!r} is not a data table of the package "
                                    f"(R6-36)", rel))
        elif col not in cols[table]:
            out.append(Finding("E", f"features[{i}] field {field!r}: table {table!r} has no column {col!r} (R6-36)",
                               rel))
    if pkg.exists(level3.SPLITS) and isinstance(mb, dict):
        rows, _, _ = level3.splits_rows(pkg)
        present = {_n(r.get("split")) for r in _list(rows) if isinstance(r, dict)}
        for s in _list(mb.get("computed_from_splits")):
            if isinstance(s, str) and s not in present:
                out.append(Finding("E", f"computed_from_splits names split {s!r}, which has no record in "
                                        f"{level3.SPLITS} (R6-36)", rel))
    return out


# ---- P3-BND-01 ----------------------------------------------------------------------------------------------

def _anchor_resources(pkg):
    a = pkg.lusmid.get("lakehouse_anchors")
    return {str(x.get("resource")) for x in a if isinstance(x, dict) and x.get("resource")} \
        if isinstance(a, list) else set()


def _previous_version(opts):
    """(dataset_version, canonical hash, label) of the folder given with --previous, or None."""
    given = getattr(opts, "previous", None)
    if not given:
        return None
    label = "(folder in options.previous)"  # CC-02 (CODE01-A): no folder name in a message (R15-08a)
    try:
        snap = versions.snapshot(given)
    except (ValueError, OSError) as e:
        raise NotRun(f"--previous {label} is not a readable LUSMID package: {versions.unreadable(given, e)} (R6-37)")
    m = snap["meta"]
    return _n(m.get("dataset_version")), m.get("canonical_hash"), label


@check("P3-BND-01", "Every model_bindings row references an existing dataset version and hash or anchor (R6-37)",
       level=3)
def bnd_01(pkg, opts):
    rel = level3.MODEL_BINDINGS
    rows, _, probs = level3.model_bindings(pkg)
    if rows is None or probs:
        return level3.findings_from(probs, "R6-37", rel)
    if not rows:
        return [Finding("E", f"{rel} has a header but no binding: the training pipeline appends a row after each "
                             f"training run (R6-37)", rel)]
    own = _n(pkg.lusmid.get("dataset_version"))
    anchors = _anchor_resources(pkg)
    prev = _previous_version(opts)
    out = []
    for i, r in enumerate(rows, start=2):
        w = f"{rel} row {i}"
        for col in ("model_id", "model_version", "dataset_version"):
            if not _n(r.get(col)):
                out.append(Finding("E", f"{col} is empty (R6-37)", w))
        dv, ph = _n(r.get("dataset_version")), _n(r.get("package_hash"))
        if dv and versions.parse_version(dv) is None:
            out.append(Finding("E", f"dataset_version {dv!r} is not a semantic version, so it names no dataset "
                                    f"version (R6-37, R14-05)", w))
        if ph == "self":
            if dv and dv != own:
                out.append(Finding("E", f"package_hash 'self' binds this package, but dataset_version {dv!r} is not "
                                        f"the package's lusmid.dataset_version {own!r} (R6-37)", w))
        elif HEX64.fullmatch(ph):
            if dv and dv == own:
                out.append(Finding("E", f"package_hash is a hash but dataset_version {dv!r} is this package's own "
                                        f"version; a package cannot carry its own hash: write 'self' (R6-37, R5-08)",
                                   w))
            elif prev and dv and dv == prev[0] and prev[1] and ph != prev[1]:
                out.append(Finding("E", f"package_hash {ph[:12]}... differs from the canonical hash {prev[1][:12]}... "
                                        f"of the previous version {prev[2]} ({dv}) given with --previous (R6-37)", w))
        elif ph.startswith("anchor:"):
            name = ph[len("anchor:"):].strip()
            if name not in anchors:
                out.append(Finding("E", f"package_hash {ph!r} names no resource of lusmid.lakehouse_anchors (R6-37, "
                                        f"R5-35)", w))
        else:
            out.append(Finding("E", f"package_hash {ph!r} is not 'self', a 64-hex canonical hash or "
                                    f"'anchor:<resource>' (R6-37)", w))
        times = {}
        for col in ("training_started_at", "training_ended_at", "bound_at"):
            t = level2.parse_datetime(_n(r.get(col)))
            if t is None:
                out.append(Finding("E", f"{col} {_n(r.get(col))!r} is not a valid RFC 3339 date-time with offset "
                                        f"(R6-37)", w))
            times[col] = t
        s, e, b = times["training_started_at"], times["training_ended_at"], times["bound_at"]
        if s and e and s > e:
            out.append(Finding("E", "training_started_at is after training_ended_at (R6-37)", w))
        if e and b and e > b:
            out.append(Finding("E", "bound_at is before training_ended_at: a binding is written after the training "
                                    "run (R6-37)", w))
        used = [x.strip() for x in _n(r.get("splits_used")).split(";") if x.strip()]
        if not used:
            out.append(Finding("E", "splits_used is empty (R6-37)", w))
        bad = [x for x in used if x not in level3.SPLIT_NAMES]
        if bad:
            out.append(Finding("E", f"splits_used names {bad}; only {list(level3.SPLIT_NAMES)} (R6-37)", w))
        if "test" in used:
            out.append(Finding("W", f"splits_used includes 'test': test data were used in training model "
                                    f"{_n(r.get('model_id'))} {_n(r.get('model_version'))} (R6-37)", w))
    return _cap(out, "R6-37", rel)


# ---- P3-HIT-01 ----------------------------------------------------------------------------------------------

def _hitl_time_ok(v):
    if isinstance(v, dt.datetime):
        return v.tzinfo is not None and v.tzinfo.utcoffset(v) is not None
    return level2.parse_datetime(_n(v)) is not None


@check("P3-HIT-01", "When human in the loop is declared, every hitl_log row has an AI output, a human decision, a "
       "reviewer and a time (R6-38)", level=3)
def hit_01(pkg, opts):
    rel = level3.HITL_LOG
    rows, _, probs = level3.hitl_log(pkg)
    if rows is None or probs:
        return level3.findings_from(probs, "R6-38", rel)
    out = []
    for i, r in enumerate(rows, start=1):
        eid = _n(r.get("event_id")) or f"row {i}"
        w = f"{rel} {eid}"
        for col, what in (("ai_output", "AI output"), ("human_decision", "human decision")):
            if not _n(r.get(col)):
                out.append(Finding("E", f"{col} is empty: the {what} is not recorded (R6-38)", w))
        rv = _n(r.get("reviewer"))
        kind = level2.individual_id(pkg, rv)
        if kind == "empty":
            out.append(Finding("E", "reviewer is empty: the reviewer is not recorded (R6-38)", w))
        elif kind == "pattern":
            out.append(Finding("E", f"reviewer {rv!r} does not match lusmid.actor_id_pattern: not an individual "
                                    f"pseudonymous ID (R6-38)", w))
        elif kind == "system":
            out.append(Finding("E", f"reviewer {rv!r} is a declared system ID, not an individual (R6-38)", w))
        if not _hitl_time_ok(r.get("decided_at")):
            out.append(Finding("E", f"decided_at {r.get('decided_at')!r} is not a valid RFC 3339 date-time with "
                                    f"offset (R6-38)", w))
    return _cap(out, "R6-38", rel)


# ---- P3-DEC-01 ----------------------------------------------------------------------------------------------

def _in_gmp(pkg):
    return pkg.record_class == "gmp_record" and scoping._scope_decision(pkg) == "in_gmp"


def _decision_files(pkg):
    """[(rel, master dict or None, rule_based, problem)] for intended_use.json, labels.json, exclusions.csv and,
    when present, test_plan_ref.json and custody.json (P53-B3).
    A monitoring package carries baseline data only (R4-18; P3-LAB-01 is out of scope there), so its labels.json is
    bound only when present, like exclusions.csv (P40-C5)."""
    out = []
    monitoring = level3.dataset_role(pkg) == "monitoring"
    for rel, reader in ((level3.INTENDED_USE, level3.intended_use), (level3.LABELS, level3.labels)):
        if rel == level3.LABELS and monitoring and not pkg.exists(rel):
            continue
        data, probs = reader(pkg)
        if data is None:
            out.append((rel, None, False, probs[0] if probs else f"{rel} cannot be read"))
            continue
        m = data.get("master") if isinstance(data, dict) else None
        out.append((rel, m if isinstance(m, dict) else None, False, None))
    # P53-B3: R6-13 also names the custody attestation and the test plan reference as GMP-decision files. They are
    # module C files (development package of a set); bound in both directions when present, so the approved plan
    # cannot be re-pointed and the attestation cannot be edited without the QMS record changing.
    for rel, reader in ((level3c.TEST_PLAN_REF, level3c.test_plan_ref), (level3c.CUSTODY, level3c.custody)):
        if not pkg.exists(rel):
            continue
        data, probs = reader(pkg)
        if data is None or not isinstance(data, dict):
            continue  # unreadable or not an object: P3C-TPL-01 / P3C-CUS-01 report it
        m = data.get("master")
        out.append((rel, m if isinstance(m, dict) else None, False, None))
    if pkg.exists(level2.EXCLUSIONS):
        res = level2.resource_by_path(pkg).get(level2.EXCLUSIONS) or {}
        m = res.get("lusmid:master")
        out.append((level2.EXCLUSIONS, m if isinstance(m, dict) else None,
                    isinstance(m, dict) and m.get("rule_based") is True, None))
    return out


def _published_ok(m):
    missing = [k for k in ("uri", "document_id", "version", "sha256") if not _n(m.get(k))]
    if missing:
        return f"the published master lacks {missing}"
    if not HEX64.fullmatch(_n(m.get("sha256"))):
        return "the published master's sha256 is not 64 lower-case hex characters"
    return None


@check("P3-DEC-01", "Every GMP-decision file is bound in both directions: the file cites its master and the master "
       "cites the file's sha256 (R6-13, R4-16, R9-05a)", level=3)
def dec_01(pkg, opts):
    out, offline = [], []
    refs_map, _ = level2.refs(pkg)
    in_gmp = _in_gmp(pkg)
    for rel, m, rule_based, problem in _decision_files(pkg):
        if problem:
            out.append(Finding("E", f"{problem}: a GMP-decision file required at Level 3 cannot be bound (R6-13)",
                               rel))
            continue
        if m is None:
            where = "the exclusions resource's lusmid:master" if rel == level2.EXCLUSIONS else "`master`"
            out.append(Finding("E", f"{rel} cites no master ({where} is missing): a GMP-decision file cites its QMS "
                                    f"master (R6-13 b)", rel))
            continue
        own = level2.file_sha256(pkg, rel)
        rid = _n(m.get("ref_id"))
        if not rid:  # published, hash-bound decision record (R4-16)
            p = _published_ok(m)
            if p:
                out.append(Finding("E", f"{rel}: {p} (R6-13 b, R4-16)", rel))
            elif in_gmp:
                out.append(Finding("E", f"{rel} cites a published master, but a gmp_record package in GMP scope needs "
                                        f"a QMS master pointer (R4-16, R6-13)", rel))
            else:
                out.append(Finding("W", f"{rel} cites the published master {_n(m.get('document_id'))} version "
                                        f"{_n(m.get('version'))}: format checked only; whether the published record "
                                        f"carries the file's sha256 {own[:12]}... is not verified offline (R4-16, "
                                        f"R15-03)", rel))
            continue
        pointer = refs_map.get(rid)
        if pointer is None:
            out.append(Finding("E", f"{rel} master {rid!r} is not listed in {level2.REFS} (R5-13, R6-13)", rel))
            continue
        if not _n(pointer.get("sha256")):
            out.append(Finding("E", f"{rel} master pointer {rid!r} carries no sha256 of the master, so the master "
                                    f"cannot be matched (R6-13 b)", rel))
            continue
        status, probs = level2.resolve(opts, pointer)
        if status == "no-index":
            offline.append((rel, rid))
            continue
        if status != "resolved":
            out.append(Finding("E", f"{rel} master {rid!r} does not resolve: {'; '.join(probs[:3])} (R6-13)", rel))
            continue
        if rule_based:
            continue  # R9-05a: the approved rule set is the master; the file hash need not be bound
        index, _, _ = level2.qms_index(opts)
        row = (index or {}).get(rid) or {}
        bound = {b.strip().lower() for b in _n(row.get("bound_sha256")).split(";") if b.strip()}
        if own not in bound:
            out.append(Finding("E", f"the QMS record {rid!r} does not cite this {rel} (sha256 {own[:12]}... not in "
                                    f"its bound_sha256): the file changed after binding or was never bound "
                                    f"(R6-13 a)", rel))
    if offline:
        names = ", ".join(f"{rel} ({rid})" for rel, rid in offline)
        if in_gmp:
            if not any(f.severity == "E" for f in out):
                raise NotRun(f"no QMS index given (--qms-index): the masters of {names} cannot be resolved for a "
                             f"gmp_record package in GMP scope (R6-13)")
        elif level3.is_critical(pkg) and not any(f.severity == "E" for f in out):
            # P40-C6 (revises P36-10): for a critical package (unknown criticality counts as critical, P31-3) an
            # unresolvable QMS-pointer master is a missing input, not a proportionate warning (R4-16 keeps the
            # warning for non_critical packages; published masters keep P36-9's warning)
            raise NotRun(f"missing input: the QMS index (--qms-index); the masters of {names} of a critical package "
                         f"cannot be resolved offline (R15-05, R6-13)")
        else:
            out.append(Finding("W", f"no QMS index given (--qms-index): the masters of {names} cannot be verified "
                                    f"offline (R6-13)", offline[0][0]))
    return out


# ---- P3-USE-01 ----------------------------------------------------------------------------------------------

@check("P3-USE-01", "Warns when the test split was used more than once for acceptance tests of versions of the same "
       "model_id (R6-45a)", level=3)
def use_01(pkg, opts):
    sources = [rel for rel in (level3.TEST_USAGE_LOG, level3.TEST_EVENTS) if pkg.exists(rel)]
    if not sources:
        raise NotRun(f"no {level3.TEST_USAGE_LOG} (module C) and no {level3.TEST_EVENTS}: test-split uses are "
                     f"unknown (R6-45a)")
    out = []
    for rel in sources:
        # read without the csv_columns key: R6-45a names the time column first_acceptance_test_at and the reader
        # accepts it in place of used_at (P31-15, P40-C4); the columns are judged below. level2.read_csv caches
        # by (path, columns key) since P53-B9, so the result no longer depends on which check read the file first.
        rows, header, probs = level2.read_csv(pkg, rel)
        if rows is None or probs:
            out += level3.findings_from(probs or [f"{rel} cannot be read"], "R6-45a", rel)
            continue
        # P53-B9: R6-45a (test_events.csv) and R6-45 (test_usage_log.csv) require model_version too
        missing = [c for c in ("model_id", "model_version", "purpose") if c not in header]
        if rel == level3.TEST_EVENTS and not any(c in header for c in ("used_at", "first_acceptance_test_at")):
            missing.append("used_at or first_acceptance_test_at")
        if missing:
            out.append(Finding("E", f"{rel} lacks columns {missing}: acceptance-test uses cannot be counted (R6-45a)",
                               rel))
            continue
        by_model = {}
        for r in rows:
            if _n(r.get("purpose")) == "acceptance_test":
                by_model.setdefault(_n(r.get("model_id")), []).append(_n(r.get("model_version")))
        for model, vers in sorted(by_model.items()):
            if len(vers) > 1:
                vtxt = ", ".join(sorted(set(v or "(no version)" for v in vers)))
                out.append(Finding("W", f"model {model or '(no model_id)'}: {len(vers)} acceptance-test uses of the "
                                        f"test split (versions {vtxt}); a hold-out set is expected to be used once "
                                        f"(EMA reflection paper s.2.5.2, R6-45a)", rel))
    return out
