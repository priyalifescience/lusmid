"""Module C checks, builder C (P46): change triggers, retention, supplier evidence. See build/STAGE4_DESIGN.md
section 5 ("Builder C").

- P3C-CHG-01  change_triggers is non-empty; every trigger maps to a QMS procedure pointer; the recorded configuration
              hashes match the current artefacts (R6-49, R6-19)
- P3C-RET-01  The retention record for test evidence validates, read_only is true, and the restore-test date is
              within the interval the site declares; physical test-object sets and the custody ACL, access-log and
              change-log pointers carry a retain_until (R6-15)
- P3C-SUP-01  supplier_evidence.json is present and complete whenever the model supplier is not the regulated user
              (R6-50; scoping takes it out of scope when intended_use.json model_supplier.regulated_user is true)

Decisions where the spec is silent (build/spec_issues_P46.md):
- The reference date of RET-01 and SUP-01 is the calendar date of lusmid.created_at as written (its own offset). No
  clock is read, so the same package gives the same report on any day (P46-1).
- The model artefact is never inside the package. Its sha256 in change_triggers.json is matched against a pointer
  in evidence/refs.json that carries the same sha256 (the QMS record of the model artefact), which must resolve in
  the QMS index; with no such pointer the hash is format-only and the check warns (P46-2).
- A category of the R6-49 list with no trigger is a warning, not an error: the package cannot tell an omission from
  a use without that kind of input. equipment and physical_input count as one group (R6-49 names them together)
  (P46-3).
- Every pointer that cannot be resolved because no QMS index was given is reported in one W (format-only), never a
  silent pass; with an index, an unresolved or mismatched pointer is an E.

P49 fixes (build/spec_issues_P49_B.md): only a pointer of kind verification_record or validation_report counts as
the QMS record of the model artefact; a model sha256 carried only by a pointer of another kind is an E (P49-B6). A
trigger category that is not a string (schema E) no longer crashes CHG-01 (P49-B2). In a custody run RET-01 applies
the entry checks (read_only, restore test) to the sealed test package's ai_test_evidence entries, and their
retain_until and that of every physical test-object set may not be earlier than the development package's test
evidence (P49-B4). A restore interval past the last representable date is an E (P49-B8). CODE01-B CC-27 (R6-15, 4.7 row
P3C-RET-01): without --custody-env RET-01 is not-run (missing input) when the development package declares physical
test-object sets or its splits.csv uses physical_object_id, unless it already fails; otherwise the development entry
is checked alone (replaces the warning of P49-B11).

Read inputs through lusmid.level3c (and level2 / level3). Register with @check(..., level=3); the registry runs a
P3C check only for a 3+C claim and scoping only on a development package.
"""
import datetime as dt
import re

from .. import level2, level3, level3c
from ..registry import Finding, NotRun, check

CT = level3c.CHANGE_TRIGGERS
RET = level3c.RETENTION
CUS = level3c.CUSTODY
SUP = level3c.SUPPLIER_EVIDENCE
SHA_HEX = re.compile(r"[0-9a-f]{64}")

# R6-49 list, in its order; equipment and physical inputs are one item of the list (P46-3)
CATEGORY_GROUPS = (("source_system",), ("input_source",), ("equipment", "physical_input"), ("preprocessing_code",),
                   ("labelling_procedure",), ("dataset_version",))
CUSTODY_POINTERS = ("acl", "access_log", "change_log")
# refs.json kinds that can be the QMS record of a model artefact (refs.schema.json has no model kind, P49-B6)
MODEL_ARTEFACT_KINDS = ("verification_record", "validation_report")
SUPPLIER_REFS = ("training_documentation_ref", "tuning_documentation_ref", "test_documentation_ref",
                 "evidence_access_terms_ref", "data_exit_strategy_ref")


# ---- shared helpers (this module only) ------------------------------------------------------------------------

def _s(v):
    return v.strip() if isinstance(v, str) else ""


def reference_date(pkg):
    """The reference date (a date) of the package: the calendar date of lusmid.created_at as written, or None when
    it is missing or not a real RFC 3339 date-time with offset (P46-1)."""
    t = level2.parse_datetime(pkg.lusmid.get("created_at"))
    return t.date() if t is not None else None


def _no_reference_date(pkg, rule, what):
    return Finding("E", f"lusmid.created_at {pkg.lusmid.get('created_at')!r} is missing or not a real RFC 3339 "
                        f"date-time with offset; it is the reference date for {what}, so that cannot be checked "
                        f"({rule})", "datapackage.json#lusmid.created_at")


class _Resolver:
    """Resolves pointers by ref_id and collects the results: E findings for unresolved or mismatched pointers, and
    the ref_ids that could only be checked for format because no QMS index was given (reported in one W)."""

    def __init__(self, pkg, opts, rule):
        self.pkg, self.opts, self.rule = pkg, opts, rule
        self.findings, self.offline, self._seen = [], [], {}

    def resolve(self, label, ref_id, where, expect_kind=None, purpose=""):
        """Resolve one pointer; returns its status. A ref_id already resolved is not reported twice."""
        rid = _s(ref_id)
        if not rid:
            self.findings.append(Finding("E", f"{label}: no pointer given ({self.rule})", where))
            return "unresolved"
        key = (rid, str(expect_kind))
        if key in self._seen:
            return self._seen[key]
        status, probs = level2.resolve_ref_id(self.pkg, self.opts, rid, expect_kind=expect_kind)
        self._seen[key] = status
        if status == "no-index":
            if rid not in self.offline:
                self.offline.append(rid)
        elif status != "resolved":
            what = "does not match its QMS record" if status == "mismatch" else "does not resolve"
            self.findings.append(Finding("E", f"{label} {rid!r}{purpose} {what}: {'; '.join(probs[:2])} "
                                              f"({self.rule})", where))
        return status

    def done(self, where):
        out = list(self.findings)
        if self.offline:
            out.append(Finding("W", f"no QMS index given (--qms-index), or it cannot be opened: the pointers "
                                    f"{', '.join(repr(r) for r in self.offline)} are listed in {level2.REFS} but were "
                                    f"checked for format only, not resolved ({self.rule}, R13-10)", where))
        return out


def _has_error(findings):
    return any(f.severity == "E" for f in findings)


# ---- P3C-CHG-01 -----------------------------------------------------------------------------------------------

def _package_file(pkg, path):
    """'' when `path` names a file of the package (relative, inside the folder), else why not."""
    if not isinstance(path, str) or not path.strip():
        return "no path is given"
    if path.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", path) or ".." in path.replace("\\", "/").split("/"):
        return f"{path!r} is not a path inside the package"
    if path not in pkg.content_files:
        return f"{path!r} is not a file of the package"
    return ""


def _file_hash_findings(pkg, ch, key):
    fh = ch.get(key)
    where = f"{CT}#configuration_hashes.{key}"
    if not isinstance(fh, dict):
        return []  # schema problem, reported
    path, want = fh.get("path"), _s(fh.get("sha256")).lower()
    why = _package_file(pkg, path)
    if why:
        return [Finding("E", f"configuration_hashes.{key}: {why}, so its hash cannot be compared with the current "
                             f"file (R6-49)", where)]
    got = level2.file_sha256(pkg, path)
    if want and got != want:
        return [Finding("E", f"configuration_hashes.{key} records sha256 {want[:12]}... for {path}, but the file in "
                             f"the package has sha256 {str(got)[:12]}...: the {key} changed since the configuration "
                             f"hash was recorded (an unauthorised change, or the record was not updated) (R6-49)",
                        where)]
    return []


def _model_findings(pkg, ch, res):
    m = ch.get("model")
    where = f"{CT}#configuration_hashes.model"
    if not isinstance(m, dict):
        return []  # schema problem, reported
    out = []
    mid, mver = _s(m.get("model_id")), _s(m.get("model_version"))
    rows, header, probs = level3.model_bindings(pkg)
    if rows is None:
        out.append(Finding("E", f"{probs[0] if probs else level3.MODEL_BINDINGS + ' cannot be read'}: the model "
                                f"{mid} {mver} in configuration_hashes cannot be matched to a model the package "
                                f"binds (R6-49, R6-37)", where))
    elif mid and mver:
        bound = [(_s(r.get("model_id")), _s(r.get("model_version"))) for r in rows]
        if (mid, mver) not in bound:
            shown = ", ".join(f"{a} {b}" for a, b in sorted(set(bound))[:5]) or "none"
            out.append(Finding("E", f"configuration_hashes.model names {mid} {mver}, but {level3.MODEL_BINDINGS} "
                                    f"binds no such model (bound: {shown}); the hash set must describe the model the "
                                    f"package was used for (R6-49, R6-37)", where))
    sha = _s(m.get("sha256")).lower()
    if not SHA_HEX.fullmatch(sha):
        return out  # schema problem, reported
    refs_map, _ = level2.refs(pkg)
    all_carriers = sorted(rid for rid, p in refs_map.items() if _s(p.get("sha256")).lower() == sha)
    carriers = [rid for rid in all_carriers if refs_map[rid].get("kind") in MODEL_ARTEFACT_KINDS]
    other = [rid for rid in all_carriers if rid not in carriers]
    if not carriers and other:
        shown = ", ".join(f"{rid!r} (kind {refs_map[rid].get('kind')!r})" for rid in other[:5])
        out.append(Finding("E", f"the sha256 {sha[:12]}... recorded for the model artefact {mid} {mver} is carried "
                                f"only by {shown} in {level2.REFS}, which is not the QMS record of a model artefact "
                                f"(kind {' or '.join(MODEL_ARTEFACT_KINDS)}): the recorded hash is that of another "
                                f"record, so it does not identify the model (R6-49, P49-B6)", where))
        return out
    if not carriers:
        out.append(Finding("W", f"the model artefact {mid} {mver} is not in the package, so its sha256 "
                                f"{sha[:12]}... cannot be compared offline, and no pointer in {level2.REFS} carries "
                                f"that sha256; list the QMS record of the model artefact with its sha256 so the hash "
                                f"can be checked (R6-49)", where))
        return out
    for rid in carriers:  # every pointer that carries the model hash must hold up (P46-2)
        res.resolve("model artefact pointer", rid, where, purpose=" (carries the model sha256)")
    return out


@check("P3C-CHG-01", "change_triggers is non-empty; every trigger maps to a QMS procedure pointer; the recorded "
       "configuration hashes match the current artefacts (R6-49, R6-19)", level=3)
def chg_01(pkg, opts):
    data, problems = level3c.change_triggers(pkg)
    if data is None:
        return [Finding("E", f"{problems[0] if problems else CT + ' cannot be read'}: a 3+C claim needs the change "
                             f"triggers and the configuration hash set (R6-49)", CT)]
    out = level3.findings_from(problems, "R6-49", CT)
    if not isinstance(data, dict):
        return out
    res = _Resolver(pkg, opts, "R6-49, R6-19")
    triggers = [t for t in level3.as_list(data.get("triggers")) if isinstance(t, dict)]
    if not triggers:
        out.append(Finding("E", "change_triggers.json lists no trigger; each source system, input source, piece of "
                                "equipment or physical input, pre-processing code, labelling procedure and dataset "
                                "version is listed with the site's retest-assessment procedure (R6-49)",
                           f"{CT}#triggers"))
    for i, t in enumerate(triggers):
        label = f"trigger {_s(t.get('id')) or i} ({_s(t.get('category')) or 'no category'}): procedure_ref"
        res.resolve(label, t.get("procedure_ref"), f"{CT}#triggers[{i}]", expect_kind="sop",
                    purpose=" (the site's retest-assessment procedure, kind sop)")
    # a category that is not a string is a schema E (reported above), never a crash (P49-B2)
    present = {t.get("category") for t in triggers if isinstance(t.get("category"), str)}
    for group in CATEGORY_GROUPS:
        if triggers and not present & set(group):
            out.append(Finding("W", f"no trigger of category {' or '.join(group)}; R6-49 lists source systems, input "
                                    f"sources, equipment and physical inputs, pre-processing code, labelling procedure "
                                    f"and dataset version. If this use has no such input, this warning can stay "
                                    f"(R6-49)", f"{CT}#triggers"))
    ch = data.get("configuration_hashes")
    if isinstance(ch, dict):
        out += _file_hash_findings(pkg, ch, "preprocessing")
        out += _file_hash_findings(pkg, ch, "dataset")
        out += _model_findings(pkg, ch, res)
    return out + res.done(CT)


# ---- P3C-RET-01 -----------------------------------------------------------------------------------------------

def _ai_entries(pkg):
    """[(index in entries, entry)] of class ai_test_evidence in evidence/retention.json, and the read problems."""
    data, problems = level2.retention(pkg)
    entries = data.get("entries") if isinstance(data, dict) else None
    return [(i, e) for i, e in enumerate(level3.as_list(entries)) if isinstance(e, dict)
            and e.get("retention_class") == level3c.AI_TEST_EVIDENCE], problems


def _date_field(value, label, where, rule="R6-15"):
    """(date or None, [finding]): a missing or unreal date is an E."""
    d = level2.parse_date(value)
    if d is None:
        shown = "missing" if value is None else f"{value!r}, not a real date (YYYY-MM-DD)"
        return None, [Finding("E", f"{label} is {shown} ({rule})", where)]
    return d, []


def _entry_findings(e, i, ref, member=""):
    """Findings for one ai_test_evidence entry: read_only, the restore test within the declared interval. `member`
    ("sealed test package: " or "") prefixes the place and the message."""
    out = []
    where = f"{member}{RET}#entries[{i}]"
    label = f"{member}ai_test_evidence entry {i}"
    if e.get("read_only") is not True:
        out.append(Finding("E", f"{label}: read_only is {e.get('read_only')!r}; test evidence is kept read-only "
                                f"(read_only true) (R6-15)", where))
    _, f = _date_field(e.get("retain_until"), f"{label}: retain_until", where)
    out += f
    last, f = _date_field(e.get("last_restore_test"), f"{label}: last_restore_test", where)
    out += f
    days = e.get("restore_test_interval_days")
    if not isinstance(days, int) or isinstance(days, bool) or days < 1:
        out.append(Finding("E", f"{label}: restore_test_interval_days is "
                                f"{'missing' if days is None else repr(days)}; the site declares the interval "
                                f"(whole days, at least 1) within which the archive is restore-tested, and without it "
                                f"the restore-test date cannot be checked (R6-15)", where))
        return out
    if last is None or ref is None:
        return out
    try:
        due = last + dt.timedelta(days=days)
    except OverflowError:  # P49-B8: never a crash
        out.append(Finding("E", f"{label}: restore_test_interval_days {days} puts the next restore test after "
                                f"{dt.date.max}, so no restore test is ever due; the site declares a real interval "
                                f"within which the archive is restore-tested (R6-15, P49-B8)", where))
        return out
    if due < ref:
        out.append(Finding("E", f"{label}: the last restore test was on {last} and the declared "
                                f"interval is {days} days, so the next one was due by {due}; the package was created "
                                f"on {ref} (lusmid.created_at): the restore test is overdue (R6-15)", where))
    elif last > ref:
        out.append(Finding("W", f"{label}: last_restore_test {last} is later than the package's "
                                f"creation date {ref} (lusmid.created_at); a restore test is recorded after it took "
                                f"place: check the date (R6-15)", where))
    return out


def _physical_set_findings(pkg, e, i, res, member, floor=None):
    """Findings for the physical_test_object_sets of one entry: IDs listed, location pointer, retain_until present
    and not earlier than the entry's, nor than `floor` (the development package's test evidence retain_until, given
    in a custody run, P49-B4)."""
    out = []
    until = level2.parse_date(e.get("retain_until"))
    for j, s in enumerate(level3.as_list(e.get("physical_test_object_sets"))):
        if not isinstance(s, dict):
            continue  # schema problem, reported
        where = f"{member}{RET}#entries[{i}].physical_test_object_sets[{j}]"
        label = f"physical test-object set {j} of ai_test_evidence entry {i}"
        d, f = _date_field(s.get("retain_until"), f"{label}: retain_until", where)
        out += f
        if d is not None and until is not None and d < until:
            out.append(Finding("E", f"{label}: retain_until {d} is earlier than the entry's retain_until {until}; the "
                                    f"physical test objects are kept as long as the test evidence (R6-15)", where))
        if d is not None and floor is not None and d < floor:
            out.append(Finding("E", f"{label}: retain_until {d} is earlier than the development package's test "
                                    f"evidence retain_until {floor}; the physical test objects are kept as long as "
                                    f"the test evidence (R6-15, P49-B4)", where))
        if not [x for x in level3.as_list(s.get("ids")) if _s(x)]:
            out.append(Finding("E", f"{label} lists no IDs (R6-15)", where))
        res.resolve(f"{label}: location_ref", s.get("location_ref"), where)
    return out


def _physical_ids(pkg, split=None):
    """Non-empty physical_object_id values of splits.csv rows (of one split when given)."""
    rows, header, _ = level3.splits_rows(pkg)
    if not rows or "physical_object_id" not in header:
        return set()
    return {_s(r.get("physical_object_id")) for r in rows
            if _s(r.get("physical_object_id")) and (split is None or _s(r.get("split")) == split)} - {""}


def _custody_findings(pkg, evidence_until):
    cus, _ = level3c.custody(pkg)
    if not isinstance(cus, dict):
        return [Finding("E", f"{CUS} not found or not readable: the custody ACL, access-log and change-log pointers "
                             f"must carry a retain_until (R6-15, R6-44)", CUS)]
    out = []
    for key in CUSTODY_POINTERS:
        p = cus.get(key)
        where = f"{CUS}#{key}"
        if not isinstance(p, dict):
            out.append(Finding("E", f"custody.json has no {key} pointer, so its retain_until cannot be shown (R6-15, "
                                    f"R6-44)", where))
            continue
        label = f"custody {key} pointer {_s(p.get('ref_id')) or '(no ref_id)'}: retain_until"
        if p.get("retain_until") is None:
            out.append(Finding("E", f"{label} is missing; the ACL, access-log and change-log records are kept as long "
                                    f"as the test evidence (R6-15)", where))
            continue
        d, f = _date_field(p.get("retain_until"), label, where)
        out += f
        if d is not None and evidence_until is not None and d < evidence_until:
            out.append(Finding("E", f"{label} {d} is earlier than the test evidence's retain_until {evidence_until}; "
                                    f"the custody records would be discarded before the evidence they support "
                                    f"(R6-15 asks for the same date)", where))
    return out


@check("P3C-RET-01", "The retention record for test evidence validates, read_only is true, and the restore-test date "
       "is within the interval the site declares; physical test-object sets and the custody ACL, access-log and "
       "change-log pointers carry a retain_until (R6-15)", level=3)
def ret_01(pkg, opts):
    out = []
    ref = reference_date(pkg)
    if ref is None:
        out.append(_no_reference_date(pkg, "R6-15", "the restore-test interval"))
    entries, problems = _ai_entries(pkg)
    if not pkg.exists(RET):
        out.append(Finding("E", f"{RET} not found: a 3+C claim needs a retention entry of class ai_test_evidence "
                                f"(R6-15)", RET))
    else:
        out += level3.findings_from(problems, "R6-15", RET)
        if not entries:
            out.append(Finding("E", f"{RET} has no entry of retention_class ai_test_evidence; the test evidence of a "
                                    f"3+C package set has its own retention entry (R6-15)", RET))
    res = _Resolver(pkg, opts, "R6-15")
    for i, e in entries:
        out += _entry_findings(e, i, ref)
        out += _physical_set_findings(pkg, e, i, res, "")
    untils = [d for d in (level2.parse_date(e.get("retain_until")) for _, e in entries) if d is not None]
    evidence_until = max(untils) if untils else None
    out += _custody_findings(pkg, evidence_until)
    declared = any(level3.as_list(e.get("physical_test_object_sets")) for _, e in entries)
    sealed_out, deferred = _sealed_findings(pkg, opts, ref, evidence_until, declared)
    out += sealed_out + res.done(RET)
    if deferred and not _has_error(out):
        raise NotRun(deferred)
    return out


def _sealed_findings(pkg, opts, ref, evidence_until, declared):
    """(findings, not-run reason or ''): the sealed test package's ai_test_evidence entries and the physical
    test-object sets kept there (their IDs are test IDs, P42-1). Without a custody run: not-run when the development
    package uses physical_object_id or declares physical test-object sets (CC-27), else nothing. In a custody
    run each sealed entry gets the entry checks (read_only, restore test) and its retain_until, and that of each of its
    sets, may not be earlier than `evidence_until`, the development package's test evidence (P49-B4)."""
    if not level3c.custody_env_given(opts):
        if _physical_ids(pkg):
            return [], ("the development package's splits.csv uses physical_object_id, so physical test-object sets "
                        "are expected in the sealed test package's retention.json, which is checked only in a custody "
                        "run (--custody-env) (R6-15, R4-19, R15-05)")
        if declared:  # CC-27: the text makes this a missing input (not-run), not a warning
            return [], ("the development package's retention.json declares physical test-object sets; the sealed test "
                        "package's retention.json, which keeps them with the test IDs (P42-1), is checked only in a "
                        "custody run (--custody-env) (R6-15, R4-19, R15-05)")
        return [], ""
    sealed = level3c.sealed_package(opts)
    member = "sealed test package: "
    in_use = _physical_ids(sealed, "test")
    entries, problems = _ai_entries(sealed)
    out = []
    if in_use or entries:
        out += [Finding("E", f"{member}{p} (R6-15)", f"{member}{RET}") for p in problems[:20]]
    if in_use and not entries:
        out.append(Finding("E", f"{member}its test records use physical_object_id ({len(in_use)} physical test "
                                f"objects), but its {RET} has no ai_test_evidence entry with physical_test_object_sets "
                                f"(R6-15)", f"{member}{RET}"))
        return out, ""
    res = _Resolver(sealed, opts, "R6-15")
    covered = set()
    for i, e in entries:
        out += _entry_findings(e, i, ref, member)
        eu = level2.parse_date(e.get("retain_until"))
        if eu is not None and evidence_until is not None and eu < evidence_until:
            out.append(Finding("E", f"{member}ai_test_evidence entry {i}: retain_until {eu} is earlier than the "
                                    f"development package's test evidence retain_until {evidence_until}; the sealed "
                                    f"test evidence is kept as long as the rest of the test evidence (R6-15, P49-B4)",
                               f"{member}{RET}#entries[{i}]"))
        out += _physical_set_findings(sealed, e, i, res, member, floor=evidence_until)
        for s in level3.as_list(e.get("physical_test_object_sets")):
            if isinstance(s, dict):
                covered |= {_s(x) for x in level3.as_list(s.get("ids"))}
    missing = in_use - covered
    if missing:
        # the IDs are test IDs: give the count only, so the development package's report names no test ID (R6-43)
        out.append(Finding("E", f"{member}{len(missing)} of the {len(in_use)} physical test objects used by test "
                                f"records (physical_object_id in its splits.csv) are in no physical_test_object_sets "
                                f"entry of its {RET} (R6-15)", f"{member}{RET}"))
    return out + res.done(f"{member}{RET}"), ""


# ---- P3C-SUP-01 -----------------------------------------------------------------------------------------------

@check("P3C-SUP-01", "supplier_evidence.json is present and complete whenever the model supplier is not the "
       "regulated user (R6-50)", level=3)
def sup_01(pkg, opts):
    who = level3c.supplier_is_regulated_user(pkg)
    why = ("intended_use.json declares model_supplier.regulated_user false (an outside supplier)" if who is False
           else "intended_use.json does not declare model_supplier.regulated_user, so the model is read as built by "
                "an outside supplier")
    data, problems = level3c.supplier_evidence(pkg)
    if data is None:
        return [Finding("E", f"{problems[0] if problems else SUP + ' cannot be read'}: {why}, so the supplier's "
                             f"evidence is required (R6-50)", SUP)]
    out = level3.findings_from(problems, "R6-50", SUP)
    if not isinstance(data, dict):
        return out
    res = _Resolver(pkg, opts, "R6-50")
    for field in SUPPLIER_REFS:
        v = data.get(field)
        if isinstance(v, str) and v.strip():
            res.resolve(field, v, f"{SUP}#{field}")
    rd = data.get("review_date")
    if isinstance(rd, str):
        d, f = _date_field(rd, "review_date", f"{SUP}#review_date", "R6-50")
        out += f
        ref = reference_date(pkg)
        if ref is None:
            out.append(_no_reference_date(pkg, "R6-50", "the supplier review date"))
        elif d is not None and d > ref:
            out.append(Finding("E", f"review_date {d} is after the package's creation date {ref} (lusmid.created_at); "
                                    f"the regulated user's review of the supplier's documentation is recorded once it "
                                    f"has taken place (R6-50)", f"{SUP}#review_date"))
    iu, _ = level3.intended_use(pkg)
    ms = iu.get("model_supplier") if isinstance(iu, dict) else None
    named = _s(ms.get("supplier")) if isinstance(ms, dict) else ""
    if named and _s(data.get("supplier")) and named != _s(data.get("supplier")):
        out.append(Finding("W", f"supplier_evidence.json names the supplier {_s(data.get('supplier'))!r}, but "
                                f"intended_use.json model_supplier names {named!r}; check that both name the same "
                                f"supplier (R6-50)", f"{SUP}#supplier"))
    return out + res.done(SUP)
