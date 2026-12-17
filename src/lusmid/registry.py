"""Check registry and result types (spec 15.4).

Statuses (R15-05): pass, warn, advisory, fail, n/a-justified, not-run.
A check function receives the Package and the run options and returns a list of Finding objects
(empty list = pass). The runner turns findings into one CheckResult per check.
"""
from dataclasses import dataclass, field

STATUSES = ("pass", "warn", "advisory", "fail", "n/a-justified", "not-run")


@dataclass
class Finding:
    severity: str  # "E" (error -> fail) or "W" (warning -> warn)
    message: str
    where: str = ""  # file, resource or field the finding is about

    def as_dict(self):
        d = {"severity": self.severity, "message": self.message}
        if self.where:
            d["where"] = self.where
        return d


@dataclass
class CheckResult:
    check_id: str
    status: str
    title: str
    level: int
    findings: list = field(default_factory=list)
    reason: str = ""  # for not-run / n/a-justified / pass with nothing to check
    internal_error: bool = False  # a crash inside the check (exit code 3, R15-06); not written to the report
    out_of_scope: bool = False  # not-run because the check is outside the package's profiles (4.3); never blocks
    non_blocking: bool = False  # CODE01-B CC-22: a not-run the spec says does not block (R4-18, P3-LEAK-01)

    def as_dict(self):
        d = {"id": self.check_id, "status": self.status, "title": self.title, "level": self.level}
        if self.reason:
            d["reason"] = self.reason
        if self.findings:
            d["findings"] = [f.as_dict() for f in self.findings]
        return d


@dataclass
class Check:
    check_id: str
    title: str
    level: int
    func: object
    applies: object = None  # callable(pkg) -> (bool, reason); None = applies to all packages
    needs_descriptor: bool = True


REGISTRY: dict = {}


class NotRun(Exception):
    """Raised by a check that lacks an input it needs (R15-05 not-run, with the reason)."""


class NotRunNonBlocking(NotRun):
    """CODE01-B CC-22: a not-run that does not block a level (R4-18: P3-LEAK-01 in a development package, whose
    comparison with the test records runs in the custody run). The reason is reported."""


class NotApplicable(Exception):
    """Raised by a check whose spec row itself says when it is reported n/a-justified (for example P3-SYN-02 for a
    declared fictional example, lusmid.synthetic_example = true). The reason is reported. Never use it for a
    subject that is merely absent (that is `applies`, reported as pass with nothing to check)."""

# R4-11: checks that may never be marked not applicable (Level 1 part; P2-REC-01 for gmp_record packages)
NEVER_NA = {"P1-DP-01", "P1-DP-02", "P1-DP-03", "P1-HASH-01", "P1-LIC-01", "P1-CARD-01", "P1-LNT-01", "P1-RPT-01",
            "P1-SEC-01", "P1-SEC-02", "P1-SEC-03"}
NEVER_NA_GMP = {"P2-ALC-01", "P2-ALC-02", "P2-REC-01"}
# R4-11 last part: when criticality is critical (or not declared, spec_issues_P31.md P31-3)
NEVER_NA_CRITICAL = {"P3-INT-01", "P3-SPL-01", "P3-SPL-02"}
# CODE01-B CC-17 (R4-11, R4-16; P56b AB11): P3-INT-01 checks the file that declares the criticality, so it is never
# marked not applicable, whatever the criticality (a non_critical use too)
NEVER_NA_P3 = {"P3-INT-01"}
# R4-09 with P31-4 ("for critical packages R4-09 applies as at Level 2"): once a Level 3 check is in scope for the
# package's dataset role (R4-18 scoping runs first, which also drops P3-HIT-01 when human in the loop is not
# declared) its subject always exists, so a critical package cannot mark it n/a (spec_issues_P40_A.md P40-A3).
# Exception: checks whose own `applies` decides whether the subject exists (P3-SYN-02 covers gmp_record only).
P3_OWN_APPLIES = {"P3-SYN-02"}

# R4-09: a check may be marked not applicable only when its subject does not exist. For these checks the subject
# always exists once the check is in scope (spec 4.3 scoping is applied first): the artefact is required (Level 1:
# 4.4 L1-1 to L1-5; Level 2: 4.5 L2-1 to L2-11b), the table schema always exists, or the profile that the check
# covers is declared. A not_applicable entry for one of them fails (spec_issues_P28_frame.md P28F-1; the Level 1 part
# is build/spec_issues_P53_A.md P53-A2). Every other Level 1 check is in NEVER_NA or has an `applies` function that
# decides whether its subject exists.
MANDATORY_SUBJECT = {
    "P1-LAY-01": "datapackage.json and README.md are required in every package, so there is always a layout to check "
                 "(L1-2, L1-4, 5.2)",
    "P1-FMT-01": "every package has data files in allowed formats to check (L1-1)",
    "P1-ROLE-01": "every package lists its files as resources, each with a lusmid:role (L1-2, R5-05)",
    "P1-CRS-01": "croissant.json is a required Level 1 artefact (L1-5)",
    "P1-CRS-02": "croissant.json is a required Level 1 artefact (L1-5)",
    "P1-PRV-01": "provenance.json is required at Level 2 (L2-1)",
    "P1-LIN-01": "every field declares its origin and provenance.json is required at Level 2 (L2-1, R9-02)",
    "P1-LIN-02": "every activity in the required provenance.json has a code reference (L2-1, R9-01)",
    "P1-XFR-01": "the transfer verification is required at Level 2 (L2-2)",
    "P1-QUA-01": "quality.json is required at Level 2 (L2-4)",
    "P1-QUA-02": "quality.json is required at Level 2 and the package has fields to recompute (L2-4, R10-02)",
    "P1-VER-01": "every frozen version has a schema to compare (R14-05)",
    "P1-DIC-01": "dictionary.csv is required at Level 2 (L2-5)",
    "P1-CAT-01": "dcat.jsonld is required at Level 2 when access is public (L2-6)",
    "P1-ODCS-01": "odcs.yaml is required at Level 2 when access is internal or restricted (L2-6)",
    "P1-ODCS-02": "odcs.yaml is required at Level 2 when access is internal or restricted (L2-6)",
    "P1-REF-01": "evidence/refs.json is required at Level 2 (L2-7)",
    "P1-REF-02": "a gmp_record package at Level 2 resolves its pointers in a QMS index (R13-10, R13-10a)",
    "P2-ALC-03": "every gmp_record table maps the ALCOA+ timestamp roles (L2-8)",
    "P2-GOV-01": "the governance block is required for gmp_record (L2-9)",
    "P2-AUD-01": "evidence/audit_trail_refs.json is required for gmp_record (L2-10)",
    "P2-RET-01": "evidence/retention.json and retention_inputs.csv are required for gmp_record (L2-11)",
    "P2-SDV-01": "the source-verification record is required for gmp_record (L2-11a)",
    "P2-REL-01": "release_ref.json is required before GMP use (L2-11b)",
    "P4-QC-02": "the package declares the qc-results profile",
    "P4-BAT-01": "the package declares the batch-process profile",
}


def check(check_id, title, level=1, applies=None, needs_descriptor=True):
    def deco(func):
        if check_id in REGISTRY:
            raise ValueError(f"duplicate check id {check_id}")
        REGISTRY[check_id] = Check(check_id, title, level, func, applies, needs_descriptor)
        return func
    return deco


def _not_applicable(pkg, check_id):
    """R4-10: the lusmid.not_applicable entry for this check, if any."""
    for item in pkg.lusmid.get("not_applicable") or []:
        if isinstance(item, dict) and item.get("item") == check_id:
            return item
    return None


def _has_pointer(item):
    p = item.get("pointer")
    return isinstance(p, dict) and bool(p.get("ref_id"))


def is_module_c(check_id):
    """P3C checks (module C, 4.7): registered at level 3, run only for a 3+C claim."""
    return str(check_id).startswith("P3C-")


def run_check(chk: Check, pkg, opts) -> CheckResult:
    if chk.level > opts.level:
        return CheckResult(chk.check_id, "not-run", chk.title, chk.level, reason=f"outside claimed level {opts.level}")
    claim = str(getattr(opts, "level_claimed", None) or opts.level)
    if is_module_c(chk.check_id) and claim != "3+C":
        return CheckResult(chk.check_id, "not-run", chk.title, chk.level,
                           reason=f"outside claimed level {claim}: module C checks run for a 3+C claim (4.7)")
    if pkg.descriptor is not None:
        from .scoping import in_scope  # profile and record-class scoping of Level 2+ checks (spec 4.3, R4-05)
        ok, why = in_scope(chk.check_id, chk.level, pkg)
        if not ok:
            return CheckResult(chk.check_id, "not-run", chk.title, chk.level, reason=why, out_of_scope=True)
    na = _not_applicable(pkg, chk.check_id)
    if na is not None:
        never = chk.check_id in NEVER_NA or (pkg.record_class == "gmp_record" and chk.check_id in NEVER_NA_GMP)
        never = never or chk.check_id in NEVER_NA_P3  # CC-17
        p3_light = False  # R4-16: non_critical, any P3 item MAY be marked not applicable with a justification
        p3_critical = False
        if chk.check_id.startswith("P3-") and pkg.descriptor is not None:
            from . import level3
            if level3.is_critical(pkg):
                never = never or chk.check_id in NEVER_NA_CRITICAL
                p3_critical = chk.check_id not in P3_OWN_APPLIES
            else:
                p3_light = True
        if never:
            return CheckResult(chk.check_id, "fail", chk.title, chk.level,
                               [Finding("E", "this check may never be marked not applicable (R4-11)", "lusmid.not_applicable")])
        if chk.check_id in MANDATORY_SUBJECT:
            return CheckResult(chk.check_id, "fail", chk.title, chk.level,
                               [Finding("E", f"marked not applicable, but its subject always exists in a Level "
                                             f"{chk.level} package: {MANDATORY_SUBJECT[chk.check_id]} (R4-09)",
                                        "lusmid.not_applicable")])
        if p3_critical:
            return CheckResult(chk.check_id, "fail", chk.title, chk.level,
                               [Finding("E", "marked not applicable, but the subject exists: the check is in scope "
                                             "for the package's dataset role, and a critical use (criticality "
                                             "critical or not declared) cannot mark it n/a; only a non_critical "
                                             "use may (R4-09, R4-16)", "lusmid.not_applicable")])
        if is_module_c(chk.check_id) and pkg.descriptor is not None:
            # spec_issues_P42.md: a P3C check reaches this point only when it is in scope (3+C claim, development
            # package, and for P3C-SUP-01 an outside supplier), so its subject exists (R4-09); R4-16's "any P3 item"
            # is not read as covering module C
            return CheckResult(chk.check_id, "fail", chk.title, chk.level,
                               [Finding("E", "marked not applicable, but the subject exists: module C is claimed "
                                             "(3+C) and the check is in scope for this development package (R4-09, "
                                             "R4-19)", "lusmid.not_applicable")])
        if pkg.record_class == "gmp_record" and not _has_pointer(na):
            return CheckResult(chk.check_id, "fail", chk.title, chk.level,
                               [Finding("E", "a gmp_record package must give a QMS pointer for each not-applicable "
                                             "entry (R4-10)", "lusmid.not_applicable")])
        if chk.applies is not None and pkg.descriptor is not None and not p3_light:
            try:
                exists, _ = chk.applies(pkg)
            except Exception:  # noqa: BLE001
                exists = False
            if exists:
                return CheckResult(chk.check_id, "fail", chk.title, chk.level,
                                   [Finding("E", "marked not applicable, but its subject exists in the package (R4-09)",
                                            "lusmid.not_applicable")])
        return CheckResult(chk.check_id, "n/a-justified", chk.title, chk.level,
                           reason=f"marked not applicable by {na.get('decided_by')} on {na.get('decided_at')}: {na.get('justification')}")
    if chk.needs_descriptor and pkg.descriptor is None:
        return CheckResult(chk.check_id, "not-run", chk.title, chk.level, reason="datapackage.json missing or not parseable")
    try:
        if chk.applies is not None:
            ok, why = chk.applies(pkg)
            if not ok:
                # R4-10 keeps n/a-justified for recorded entries; an absent subject is a pass with nothing to check
                return CheckResult(chk.check_id, "pass", chk.title, chk.level, reason=f"nothing to check: {why}")
        findings = chk.func(pkg, opts) or []
    except NotRunNonBlocking as e:  # CC-22
        return CheckResult(chk.check_id, "not-run", chk.title, chk.level, reason=str(e), non_blocking=True)
    except NotRun as e:
        return CheckResult(chk.check_id, "not-run", chk.title, chk.level, reason=str(e))
    except NotApplicable as e:
        return CheckResult(chk.check_id, "n/a-justified", chk.title, chk.level, reason=str(e))
    except Exception as e:  # a crash in one check must not hide the others; exit code 3 (R15-06)
        return CheckResult(chk.check_id, "not-run", chk.title, chk.level,
                           reason=f"internal error in check: {type(e).__name__}: {e}", internal_error=True)
    if any(f.severity == "E" for f in findings):
        status = "fail"
    elif any(f.severity == "W" for f in findings):
        status = "warn"
    elif any(f.severity == "A" for f in findings):
        status = "advisory"
    else:
        status = "pass"
    return CheckResult(chk.check_id, status, chk.title, chk.level, findings)
