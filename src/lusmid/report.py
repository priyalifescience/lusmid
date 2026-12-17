"""conformance_report.json (spec 15.5, R15-08) and the confirmed level / exit code (R15-05, R15-06)."""
import datetime as dt
import glob
import html
import importlib.metadata as md
import json
import math
import os
import re

from . import SPEC_TEXT_VERSION, SPEC_VERSION, __version__, use_gate
from .canonical import _NONCHAR, canonical_bytes, sha256_bytes

DISCLAIMER = (
    "This report is a self-check produced by software. It is not a certification, an audit, a validation or a "
    "regulatory assessment. It confirms only the items marked 'pass', by the methods stated. Items marked "
    "'format-only' or 'attested' were not verified against their source. The regulated user remains fully "
    "responsible for the data and for every decision based on them."
)

# R4-06: statements added to reports of public_reference packages (Level 2; Level 3 adds the second)
PUBLIC_REFERENCE_L2 = "The data in this package are not GMP records."
PUBLIC_REFERENCE_L3 = ("The test set of this package is public and has no independence controls of the kind "
                       "described in Annex 22 draft s.6.2.")
# R4-06a: Level 3 without module C
LEVEL3_NO_C = ("The test split was distributed with the development data; no evidence of access independence "
               "is provided.")
# R4-06a (CODE01-B CC-28): a 3+C report on a member of a package set says this instead of LEVEL3_NO_C
LEVEL3_SET_MEMBER = ("This package is one member of a package set; module C evidence is in the development "
                     "package's custody run.")

# R4-17: Level 3 is provisional in LUSMID 0.1. Its result is advisory; no Level 3 claim or badge is issued.
LEVEL3_PROVISIONAL = "Level 3 is provisional in LUSMID 0.1"
# R4-03: critical without module C
LEVEL3_CAP_CRITICAL = ("Level 3 (R4-03): intended_use.criticality is critical and module C is absent, so the "
                       "confirmed level is capped at 2")

LEVELS = {"1": 1, "2": 2, "3": 3, "3+C": 3}
IMPLEMENTED_LEVEL = 3  # Stage 4: Levels 1, 2, 3 and module C (3+C); Level 3 and 3+C provisional (R4-17)
REPORTED_MAX = 2  # R4-17: level_confirmed never exceeds 2 while Level 3 is provisional; see the level3 block
# The checks a level needs before it can be confirmed (spec 4.5 table). While Stage 2 is being built, a level
# with any of these missing is never confirmed, so a half-built Level 2 cannot confirm a package.
LEVEL_CHECKS = {
    # CC-39 (R4-01a): the 28 Level 1 checks of 4.4, so a build that lacks one never confirms Level 1
    1: frozenset({
        "P1-LAY-01", "P1-DP-01", "P1-DP-02", "P1-DP-03", "P1-FMT-01", "P1-LIC-01", "P1-ROLE-01", "P1-UNIT-01",
        "P1-CODE-01", "P1-HASH-01", "P1-TIME-01", "P1-CRS-01", "P1-CRS-02", "P1-CRS-03", "P1-VAL-01", "P1-VAL-02",
        "P1-VAL-03", "P1-VAL-04", "P1-VIEW-01", "P1-CARD-01", "P1-LNT-01", "P1-RPT-01", "P1-SEC-01", "P1-SEC-02",
        "P1-SEC-03", "P2-REC-01", "P2-PII-01", "P2-PII-02"}),
    2: frozenset({
        "P1-PRV-01", "P1-LIN-01", "P1-LIN-02", "P1-XFR-01", "P1-EXC-01", "P1-QUA-01", "P1-QUA-02", "P1-VER-01",
        "P1-DIC-01", "P1-CAT-01", "P1-ODCS-01", "P1-ODCS-02", "P1-REF-01", "P1-REF-02", "P1-REF-03", "P1-SNAP-01",
        "P2-MAN-01", "P2-ALC-01", "P2-ALC-02", "P2-ALC-03", "P2-ALC-04", "P2-ALC-05", "P2-GOV-01", "P2-GOV-02",
        "P2-AUD-01", "P2-RET-01", "P2-HYB-01", "P2-SDV-01", "P2-TXT-01", "P2-REL-01", "P2-ANC-01",
        "P4-QC-01", "P4-QC-02", "P4-BAT-01"}),
    3: frozenset({
        "P3-INT-01", "P3-INT-02", "P3-INT-03", "P3-INT-04", "P3-INT-05",
        "P3-SUB-01", "P3-SPL-01", "P3-SPL-02", "P3-SPL-03", "P3-SPL-04",
        "P3-SPL-05", "P3-LEAK-01", "P3-LAB-01", "P3-SYN-01", "P3-SYN-02", "P3-SYN-03", "P3-PRE-01", "P3-COV-01",
        "P3-MON-01", "P3-BND-01", "P3-HIT-01", "P3-DEC-01", "P3-USE-01"}),
}
# Module C (4.7): the 11 P3C checks. They are registered at level 3 and run only for a 3+C claim (registry), on the
# development package of a package set (scoping, R4-19). A 3+C claim needs the Level 3 checks and these.
MODULE_C_CHECKS = ("P3C-SEP-01", "P3C-CUS-01", "P3C-IND-01", "P3C-LOG-01", "P3C-TPL-01", "P3C-TPL-02", "P3C-PRD-01",
                   "P3C-DEV-01", "P3C-CHG-01", "P3C-RET-01", "P3C-SUP-01")
LEVEL_CHECKS["3+C"] = LEVEL_CHECKS[3] | frozenset(MODULE_C_CHECKS)
CLAIM_3C = "3+C"
# R4-19: a 3+C claim is confirmed (as advice, R4-17) for a package set, from its development package, in a custody
# run (--custody-env SEALED_DIR) in which both members pass.
SET_NEEDS_CUSTODY = ("Level 3+C (R4-19): the claim is made for a package set and is checked only in a custody run "
                     "(--custody-env with the sealed test package), so it cannot be confirmed in this run")
SET_FROM_DEVELOPMENT = ("Level 3+C (R4-19): the claim is made for a package set and is checked from its "
                        "development package (lusmid.dataset_role development with evidence/set.json; "
                        "`lusmid seal` makes one)")
PUBLIC_REFERENCE_NO_C = ("Level 3+C (R4-07): a public_reference package does not declare module C, so a 3+C claim "
                         "cannot be confirmed")


# P2-REL-01 in a pre-release run reports not-run with this reason (R6-14). It does not block the level: the
# pre-release report is what QA releases on. The report then states that the package is not released.
PRE_RELEASE = "pre-release"
NOT_RELEASED = ("Pre-release run: the package is not released for GMP use. P2-REL-01 runs only with "
                "--verify-release after QA release (R6-14).")


def is_pre_release(r):
    return r.check_id == "P2-REL-01" and r.status == "not-run" and str(r.reason).startswith(PRE_RELEASE)


# R4-04 (P53-A9): a live copy carries no claim of its own. The level is still reported (owner decision pending,
# build/spec_issues_P53_A.md P53-A9); this note says what it refers to.
LIVE_COPY = ("Live copy (lusmid.frozen is false): conformance claims attach only to frozen versions; the claim of "
             "a live copy refers to the latest frozen version, so this result is no claim for this copy (R4-04)")

# R15-08 (P53-A8): the Annex D inspector questions whose evidence rests on a pointer that is attested (QMS
# attestation, not resolved). A question is listed when an attested pointer is cited from the artefact the question
# names (location) or is of the kind the question asks for. Annex D is informative; this table is our reading of it.
ANNEX_D_BY_LOCATION = (  # (substring of a cited_at location, questions); P1-REF-01 writes "<file>#<key path>" for
    # *_ref keys and "<file>.<key path>" for pointer objects
    ("provenance.json#transfer", ("Q10",)),
    ("provenance.json.transfer", ("Q10",)),
    ("provenance.json#activities", ("Q08",)),
    ("provenance.json.activities", ("Q08",)),
    ("evidence/audit_trail_refs.json", ("Q11",)),
    ("lusmid.governance", ("Q04", "Q05")),
    ("lusmid:systemOfRecord", ("Q09",)),
    ("lusmid:trueCopyProcedure", ("Q09",)),
    ("exclusions.csv", ("Q13",)),
    ("evidence/intended_use.json", ("Q02",)),
    ("evidence/preprocessing.json", ("Q12",)),
    ("evidence/labels.json", ("Q14",)),
    ("evidence/split.json", ("Q16",)),
    ("evidence/custody.json", ("Q17", "Q19")),
    ("evidence/test_plan_ref.json", ("Q20", "Q21")),
    ("evidence/monitoring_baseline.json", ("Q23",)),
    ("evidence/change_triggers.json", ("Q24",)),
    ("evidence/retention.json", ("Q26",)),
    ("evidence/supplier_evidence.json", ("Q27",)),
)
ANNEX_D_BY_KIND = {"audit_trail_export": ("Q11",), "validation_report": ("Q06",), "true_copy_procedure": ("Q09",),
                   "verification_record": ("Q10",), "test_plan": ("Q20",)}
ATTESTED = "attested, not resolvable offline"


def attested_inspector_questions(pointers):
    """[{question, ref_ids}] sorted by question: the Annex D questions whose evidence rests on an attested pointer."""
    by_q = {}
    for p in pointers or []:
        if not isinstance(p, dict) or p.get("status") != ATTESTED:
            continue
        qs = set(ANNEX_D_BY_KIND.get(p.get("kind"), ()))
        for where in p.get("cited_at") or []:
            for key, qq in ANNEX_D_BY_LOCATION:
                if key in str(where):
                    qs.update(qq)
        for q in qs:
            by_q.setdefault(q, set()).add(str(p.get("ref_id")))
    return [{"question": q, "ref_ids": sorted(r)} for q, r in sorted(by_q.items())]


def missing_checks(results, lvl):
    """Check IDs that level `lvl` needs but that did not run in this build (not registered)."""
    have = {r.check_id for r in results}
    return sorted(LEVEL_CHECKS.get(lvl, frozenset()) - have)

DEPENDENCIES = ("jsonschema", "pandas", "pyarrow", "PyYAML", "pyshacl", "rdflib")

EXIT_CONFIRMED, EXIT_DOWNGRADED, EXIT_NONE, EXIT_ERROR, EXIT_ENV = 0, 1, 2, 3, 4


def validator_hash() -> str:
    """sha256 over the validator's own source and data files (sorted relative paths + bytes)."""
    here = os.path.dirname(os.path.abspath(__file__))
    parts = []
    for p in sorted(glob.glob(os.path.join(here, "**", "*"), recursive=True)):
        if os.path.isfile(p) and not p.endswith(".pyc") and "__pycache__" not in p:
            rel = os.path.relpath(p, here).replace(os.sep, "/")
            with open(p, "rb") as f:
                parts.append(rel.encode() + b"\0" + sha256_bytes(f.read()).encode())
    return sha256_bytes(b"\n".join(parts))


def dependency_versions() -> dict:
    out = {}
    for name in DEPENDENCIES:
        try:
            out[name] = md.version(name)
        except md.PackageNotFoundError:
            out[name] = "not installed"
    return out


def level_number(claim) -> int:
    """'1', '2', '3' or '3+C' (5.4) -> 1..3."""
    return LEVELS[str(claim)]


def confirmed_level(results, claimed: int, strict: bool) -> int:
    """Highest level <= claimed at which every in-scope check passed (R15-05): no fail (no warn under --strict)
    and no not-run for a missing input or an internal error. Out-of-scope checks (profile scoping, 4.3) never
    block. Levels above IMPLEMENTED_LEVEL are never confirmed."""
    best = 0
    for lvl in range(1, claimed + 1):
        bad = [r for r in results if r.level <= lvl and (r.status == "fail" or (strict and r.status == "warn"))]
        missing = [r for r in results if r.level <= lvl and r.status == "not-run"
                   and "outside claimed level" not in r.reason and not getattr(r, "out_of_scope", False)
                   and not getattr(r, "non_blocking", False)  # CODE01-B CC-22 (R4-18)
                   and not is_pre_release(r)]
        implemented = (lvl <= IMPLEMENTED_LEVEL and any(r.level == lvl for r in results)
                       and not missing_checks(results, lvl))
        if bad or missing or not implemented:
            break
        best = lvl
    return best


REF_01_OK = ("pass", "warn", "advisory")

# Owner decision 3 (9 Dec 2026, correction M3): the QA release binds a canonical content hash of the pre-release
# report that leaves out the run time and the validator build fields, so the same data and the same check give
# the same hash. The report keeps its own report_sha256 (over everything) as well.
VOLATILE_TOP = ("run_at_utc", "report_sha256", "report_content_sha256")
VOLATILE_VALIDATOR = ("sha256", "dependencies")
# CC-02 (R15-08a, owner decision P56b AC8): every folder or file name the run was given or found is left out too, so
# the same package bytes checked with the same options give the same content hash whatever the folder names.
# Level notes and check reasons never carry these names (they point to the report keys instead).
VOLATILE_PACKAGE = ("root_name",)
VOLATILE_OPTIONS = ("previous", "previous_found", "custody_env")
VOLATILE_QMS_INDEX = ("file", "meta_file")
VOLATILE_SET_MEMBERS = ("development", "sealed_test")  # each member's root_name


def _without(d, keys):
    return {k: v for k, v in d.items() if k not in keys} if isinstance(d, dict) else d


def content_sha256(rep) -> str:
    """Canonical content hash of a report dict: sha256 of its canonical JSON without run_at_utc, validator.sha256,
    validator.dependencies, report_sha256 and report_content_sha256 (owner decision 3, M3), and without the folder
    and file names of the run (R15-08a): package.root_name, options.previous, options.previous_found,
    options.custody_env, qms_index.file, qms_index.meta_file and the root_name of each member in the set block."""
    body = {k: v for k, v in rep.items() if k not in VOLATILE_TOP}
    body["validator"] = _without(body.get("validator"), VOLATILE_VALIDATOR)
    for key, drop in (("package", VOLATILE_PACKAGE), ("options", VOLATILE_OPTIONS),
                      ("qms_index", VOLATILE_QMS_INDEX)):
        if key in body:
            body[key] = _without(body[key], drop)
    if isinstance(body.get("set"), dict):
        st = dict(body["set"])
        for m in VOLATILE_SET_MEMBERS:
            if m in st:
                st[m] = _without(st[m], ("root_name",))
        body["set"] = st
    for k in ("validator", "package", "options", "qms_index"):  # keep the original shape when a key was absent
        if k not in rep:
            body.pop(k, None)
    return sha256_bytes(canonical_bytes(body))


def qms_evidence_cap(record_class, results, claimed):
    """R15-10a backstop: (cap or None, note). For a gmp_record package claimed at Level 2+, the level may rise
    above 1 only when P1-REF-01 ran and judged the pointers. If P1-REF-01 is absent, not-run or n/a-justified,
    nothing showed that the QMS evidence resolves, so the level is capped at 1 whatever P1-REF-01 set itself
    (spec_issues_P28_frame.md P28F-2). A P1-REF-01 fail already blocks Level 2."""
    if record_class != "gmp_record" or claimed < 2:
        return None, ""
    ref = next((r for r in results if r.check_id == "P1-REF-01"), None)
    if ref is not None and ref.status in REF_01_OK + ("fail",):
        return None, ""
    st = "absent" if ref is None else ref.status
    return 1, (f"Level 2 (QMS evidence not resolved): P1-REF-01 is {st}, so no check showed that the QMS evidence "
               f"of this gmp_record package resolves; the confirmed level is capped at 1 (R15-10a)")


def exit_code(claimed: int, confirmed: int, level3=None) -> int:
    """R15-06. While Level 3 is provisional (R4-17) a Level 3 claim exits 0 when the level3 block would confirm
    it (the advisory passed), although level_confirmed stays at most 2."""
    if claimed >= 3 and isinstance(level3, dict) and level3.get("would_confirm"):
        return EXIT_CONFIRMED
    if confirmed >= claimed:
        return EXIT_CONFIRMED
    if confirmed > 0:
        return EXIT_DOWNGRADED
    return EXIT_NONE


def _str_or_none(v):
    return v if isinstance(v, str) and v else None


def _claim(opts):
    return str(getattr(opts, "level_claimed", None) or opts.level)


def _criticality(pkg):
    if pkg.descriptor is None:
        return None
    from . import level3
    return level3.criticality(pkg)


def _module_c_present(pkg, claim):
    if pkg.descriptor is None:
        return False
    from . import level3c
    return level3c.module_c_present(pkg, claim)


def level3_block(pkg, claim, confirmed, results=None, opts=None):
    """(level3 block, notes, reported level) for a claim of 3 or 3+C (R4-17, R4-03, R4-19). `confirmed` is the
    level computed over all checks. The reported level_confirmed is at most 2; the block says whether the Level 3
    (and, for 3+C, module C) checks passed (`checks_pass`) and whether the claim would be confirmed once Level 3 is
    no longer provisional. For a 3+C claim the block adds `module_c` {present, custody_env, members_pass}.
    R4-03: a critical use is capped at 2 unless module C is present (only a 3+C claim checks module C)."""
    notes = []
    checks_pass = confirmed >= 3
    crit = _criticality(pkg)
    c3 = claim == CLAIM_3C
    present = c3 and _module_c_present(pkg, claim)
    capped = crit == "critical" and not present
    gone = []
    role = pkg.lusmid.get("dataset_role") if pkg.descriptor else None
    if c3 and results is not None and role == "development":  # P3C checks are in scope only there (scoping)
        have = {r.check_id for r in results}
        gone = sorted(frozenset(MODULE_C_CHECKS) - have)
        if gone:
            checks_pass = False
            notes.append(f"{len(gone)} Level 3+C checks are not implemented yet in this build ({', '.join(gone)}), "
                         f"so Level 3+C cannot be confirmed")
    if capped:
        notes.append(LEVEL3_CAP_CRITICAL)
    custody = bool(getattr(opts, "custody_env", None)) if opts is not None else False
    set_block = getattr(opts, "set_block", None) if opts is not None else None
    members = set_block.get("members_pass") if isinstance(set_block, dict) else None
    blockers = []
    if c3:
        if pkg.descriptor is not None and pkg.record_class == "public_reference":
            notes.append(PUBLIC_REFERENCE_NO_C)
            blockers.append("a public_reference package does not declare module C (R4-07)")
        if role != "development" or not present:
            notes.append(SET_FROM_DEVELOPMENT)
            blockers.append("a 3+C claim is checked from the development package of a package set (R4-19)")
        elif not custody:
            notes.append(SET_NEEDS_CUSTODY)
            blockers.append("no custody run (--custody-env) checked the sealed test package (R4-19)")
        elif members is not True:
            blockers.append("the sealed test package or the set binding did not pass (R4-19; see the set block)")
    if capped:
        blockers.insert(0, "criticality is critical and module C is absent (R4-03)")
    would = checks_pass and not blockers
    label = "3+C" if c3 and role == "development" else "3"  # P3C checks run only on a development package
    if would:
        reason = (f"every Level {label} check passed"
                  + (" in a custody run of the package set (R4-19)" if c3 else "")
                  + "; the result is advisory while Level 3 is provisional (R4-17)")
    elif checks_pass:
        reason = f"every Level {label} check passed, but " + "; ".join(blockers)
    elif gone and confirmed >= 3:
        reason = "every Level 3 check passed, but module C checks are not implemented in this build"
    else:
        reason = (f"Level {'3+C' if c3 else '3'} is not confirmed: see the failed or not-run checks and the level "
                  f"notes")
    block = {"provisional": True, "status": "advisory", "statement": LEVEL3_PROVISIONAL,
             "checks_pass": checks_pass, "would_confirm": would, "criticality": crit,
             "dataset_role": role, "reason": reason}
    if c3:
        block["module_c"] = {"present": present, "custody_env": custody, "members_pass": members}
    return block, notes, min(confirmed, REPORTED_MAX)


def build_report(pkg, results, opts, canonical_hash=None) -> dict:
    claim = _claim(opts)
    confirmed = confirmed_level(results, opts.level, opts.strict)
    cap = getattr(opts, "level_cap", None)  # set by a check, e.g. R15-10a (unresolved QMS evidence caps at 1)
    if isinstance(cap, int) and confirmed > cap:
        confirmed = cap
    notes = list(getattr(opts, "level_notes", []) or [])
    cap2, note2 = qms_evidence_cap(pkg.record_class if pkg.descriptor else None, results, opts.level)
    if cap2 is not None and confirmed > cap2:  # noted only when it lowers the level (else another check blocked it)
        notes.append(note2)
        confirmed = min(confirmed, cap2)
    for lvl in range(1, min(IMPLEMENTED_LEVEL, opts.level) + 1):
        gone = missing_checks(results, lvl)
        if not any(r.level == lvl for r in results):
            notes.append(f"Level {lvl} checks are not implemented yet in this build, so Level {lvl} cannot be "
                         f"confirmed")
        elif gone:
            notes.append(f"{len(gone)} Level {lvl} checks are not implemented yet in this build ({', '.join(gone)}), "
                         f"so Level {lvl} cannot be confirmed")
    if any(is_pre_release(r) for r in results):
        notes.append(NOT_RELEASED)
    if isinstance(pkg.descriptor, dict) and pkg.lusmid.get("frozen") is False:
        notes.append(LIVE_COPY)  # R4-04 (P53-A9): note only; whether the level is withheld is an owner decision
    for lvl in range(IMPLEMENTED_LEVEL + 1, opts.level + 1):
        notes.append(f"Level {lvl} checks are not implemented in this build, so Level {lvl} cannot be confirmed")
    level3 = None
    if opts.level >= 3:
        level3, n3, confirmed = level3_block(pkg, claim, confirmed, results, opts)
        notes.extend(n3)
    rep = {
        "report_type": "lusmid self-check report",
        "specification": {"name": "LUSMID", "version": SPEC_VERSION, "text_version": SPEC_TEXT_VERSION},
        "validator": {"name": "lusmid-validate", "version": __version__, "sha256": validator_hash(),
                      "dependencies": dependency_versions(),
                      "implementation_note": "Stage 4 draft build: the 28 Level 1 checks (25 reviewed, P14), the 34 "
                                             "Level 2 checks (reviewed, P28), the 23 Level 3 checks (21 reviewed, P40) "
                                             "and the 11 module C (3+C) checks (provisional, R4-17). "
                                             "Table values are read with "
                                             "this tool's own CSV/Parquet readers, not frictionless; mlcroissant is a "
                                             "test cross-check only. Dependency pins of R15-02 are not yet applied."},
        "package": {"root_name": os.path.basename(pkg.root),
                    # descriptor name and dataset_version: P2-REL-01 compares them with the bound pre-release report
                    "name": (_str_or_none(pkg.descriptor.get("name")) if isinstance(pkg.descriptor, dict) else None),
                    "dataset_version": (_str_or_none(pkg.lusmid.get("dataset_version")) if pkg.descriptor
                                        else None),
                    "record_class": pkg.record_class or None,
                    "access": pkg.access or None, "profiles": pkg.profiles,
                    "canonical_hash": canonical_hash},
        "regulatory_baseline": (pkg.lusmid.get("regulatory_baseline") if pkg.descriptor else None),
        "options": {"level_claimed": claim, "level_source": getattr(opts, "level_source", "package"),
                    "strict": bool(opts.strict), "sampling": getattr(opts, "sampling", None),
                    "allow_network": False, "verify_release": bool(getattr(opts, "verify_release", False)),
                    "previous": getattr(opts, "previous_name", None),
                    # P53-A5: without --previous, P1-VER-01 searches next to the package; the folder used and any
                    # skipped (not matching their own hashes) are recorded, by folder name only
                    "previous_found": getattr(opts, "previous_found", None)},
        "run_at_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "level_claimed": claim,
        "level_confirmed": confirmed,
        "level_notes": notes,
        "level3": level3,
        # 6.17 (R6-52): the fail-safe use gate; closed unless nothing blocks the declared AI use
        "use_gate": use_gate.evaluate(pkg, results, opts, claim, level3),
        "external_anchor": getattr(opts, "external_anchor", None),
        "summary": {s: sum(1 for r in results if r.status == s)
                    for s in ("pass", "warn", "advisory", "fail", "n/a-justified", "not-run")},
        "checks": [r.as_dict() for r in sorted(results, key=lambda r: r.check_id)],
        "pointers": list(getattr(opts, "pointers", []) or []),
        "attested_inspector_questions": attested_inspector_questions(getattr(opts, "pointers", None)),
        "qms_index": getattr(opts, "qms_index_info", None),
        "statements": [],
        "disclaimer": DISCLAIMER,
    }
    if pkg.descriptor_error:
        rep["descriptor_error"] = pkg.descriptor_error
    if pkg.record_class == "public_reference" and opts.level >= 2:
        rep["statements"].append(PUBLIC_REFERENCE_L2)
        if opts.level >= 3:
            rep["statements"].append(PUBLIC_REFERENCE_L3)
    if opts.level >= 3:
        rep["statements"].append(LEVEL3_PROVISIONAL)
    # R4-06a: any Level 3 package without module C (a plain Level 3 claim never checks module C)
    if claim in ("3", "3+C") and not (claim == CLAIM_3C and _module_c_present(pkg, claim)):
        rep["statements"].append(LEVEL3_NO_C)
    elif claim == CLAIM_3C:  # R4-06a (CODE01-B CC-28): a member of a package set
        rep["statements"].append(LEVEL3_SET_MEMBER)
    # R4-19: the package set (only for a 3+C claim or a custody run, so other reports keep their shape)
    custody = getattr(opts, "custody_env", None)
    if claim == CLAIM_3C or custody:
        rep["set"] = getattr(opts, "set_block", None)
    if custody:
        rep["options"]["custody_env"] = os.path.basename(str(custody).rstrip("\\/"))
    if rep["options"]["level_source"] == "command line":  # CC-04: the package's own claim, which --level overrode
        own = pkg.lusmid.get("level_claimed") if isinstance(pkg.descriptor, dict) else None
        rep["options"]["package_level_claimed"] = None if own is None else str(own)
    rep = report_safe(rep)
    rep["report_content_sha256"] = content_sha256(rep)
    rep["report_sha256"] = sha256_bytes(canonical_bytes(rep))
    return rep


_LONE_SURROGATE = re.compile("[\ud800-\udfff]")


def report_safe(v):
    """The report is UTF-8 JSON hashed in RFC 8785 form (R15-08), but it echoes text and values from the package
    (names, versions, finding messages quoting cells). P50 input sweep: a lone surrogate from a JSON `\\udc00` escape
    cannot be written as UTF-8, and NaN, Infinity or an integer beyond the IEEE double range cannot be written in RFC
    8785 form, so either one ended the run with a traceback. Such a value is written as text instead: a lone
    surrogate as its `\\uXXXX` escape, a number by its Python spelling (NaN, inf, the digits). Everything else is
    returned unchanged (same object types, same order)."""
    if isinstance(v, str):
        # CC-05: a noncharacter is not I-JSON either (R5-01a, R15-08), so it is written as its escape too
        v = _LONE_SURROGATE.sub(lambda m: "\\u%04x" % ord(m.group()), v) if _LONE_SURROGATE.search(v) else v
        return _NONCHAR.sub(lambda m: json.dumps(m.group())[1:-1], v) if _NONCHAR.search(v) else v
    if isinstance(v, bool) or v is None:
        return v
    if isinstance(v, float):
        return v if math.isfinite(v) else str(v)
    if isinstance(v, int):
        if abs(v) < 2 ** 53:
            return v
        try:
            float(v)
            return v
        except OverflowError:
            return str(v)
    if isinstance(v, dict):
        return {report_safe(k) if isinstance(k, str) else k: report_safe(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [report_safe(x) for x in v]
    return v


def qms_index_info(path):
    """R15-08 / R13-10a: the index's own sha256 and its export metadata (qms_index.meta.json next to it)."""
    if not path or not os.path.isfile(path):
        return None
    with open(path, "rb") as f:
        info = {"file": os.path.basename(path), "sha256": sha256_bytes(f.read()), "meta": None}
    meta = os.path.join(os.path.dirname(path), "qms_index.meta.json")
    stem = os.path.splitext(path)[0] + ".meta.json"
    for m in (stem, meta):
        if os.path.isfile(m):
            try:
                with open(m, encoding="utf-8") as f:
                    d = json.load(f)
                info["meta"] = {k: d.get(k) for k in ("source_system", "exported_at", "exported_by",
                                                       "export_interface_ref") if isinstance(d, dict)}
                info["meta_file"] = os.path.basename(m)
            except (OSError, ValueError, UnicodeDecodeError) as e:
                info["meta_file"] = os.path.basename(m)  # CC-02: the name only here (left out of the content hash)
                info["meta_error"] = ("the companion file (meta_file) cannot be read: "
                                      + (type(e).__name__ if isinstance(e, OSError) else str(e)))
            break
    if info["meta"] is None and "meta_error" not in info:
        info["meta_note"] = "no qms_index.meta.json beside the index (required from Level 2, R13-10a)"
    return info


def render_html(rep: dict) -> str:
    """Static HTML rendering of the report (R15-08). No scripts, no external resources."""
    e = html.escape
    rows = []
    for c in rep["checks"]:
        det = "; ".join(f"{f['severity']} {f.get('where', '')}: {f['message']}" for f in c.get("findings", [])[:50])
        rows.append(f"<tr><td>{e(c['id'])}</td><td>{e(c['status'])}</td><td>{e(c['title'])}</td>"
                    f"<td>{e(c.get('reason', ''))}</td><td>{e(det)}</td></tr>")
    ptrs = "".join(f"<li>{e(str(p.get('ref_id')))} ({e(str(p.get('kind')))}): {e(str(p.get('status')))}; cited at "
                   f"{e(', '.join(str(w) for w in p.get('cited_at') or []))}</li>"
                   for p in rep["pointers"]) or "<li>none</li>"
    notes = "".join(f"<li>{e(n)}</li>" for n in rep.get("level_notes", []) + rep["statements"])

    def js(v):  # a JSON value, shown as compact JSON text
        return e(json.dumps(v, ensure_ascii=False, sort_keys=True))

    # P53-A13: the R15-08 items of the JSON report, in the HTML rendering too
    pk, val = rep.get("package") or {}, rep.get("validator") or {}
    items = [("Specification", f"{rep['specification'].get('name')} {rep['specification'].get('version')} (text "
                               f"{rep['specification'].get('text_version')})"),
             ("Package name, dataset_version", f"{pk.get('name')}, {pk.get('dataset_version')}"),
             ("Record class, access", f"{pk.get('record_class')}, {pk.get('access')}"),
             ("Profiles", ", ".join(str(p) for p in pk.get("profiles") or []) or "none"),
             ("Regulatory baseline", str(rep.get("regulatory_baseline"))),
             ("Canonical hash", str(pk.get("canonical_hash"))),
             ("Validator", f"{val.get('name')} {val.get('version')}, sha256 {val.get('sha256')}"),
             ("Dependencies", ", ".join(f"{k} {v}" for k, v in sorted((val.get("dependencies") or {}).items()))
              or "none"),
             ("Options", None), ("QMS index", None), ("Attested inspector questions (Annex D)", None),
             ("External anchor", None)]
    raw = {"Options": rep.get("options"), "QMS index": rep.get("qms_index"),
           "Attested inspector questions (Annex D)": rep.get("attested_inspector_questions"),
           "External anchor": rep.get("external_anchor")}
    dl = "".join(f"<dt>{e(k)}</dt><dd>{js(raw[k]) if v is None else e(v)}</dd>" for k, v in items)
    return ("<!DOCTYPE html>\n<html lang=\"en\"><head><meta charset=\"utf-8\"><title>LUSMID self-check report</title>"
            "</head><body>\n<h1>LUSMID self-check report</h1>\n"
            f"<p>Package {e(str(rep['package'].get('root_name')))}; canonical hash "
            f"{e(str(rep['package'].get('canonical_hash')))}</p>\n"
            f"<p>Level claimed {e(rep['level_claimed'])}, confirmed {rep['level_confirmed']}"
            + (f" (Level 3 advisory: {'would confirm' if rep['level3'].get('would_confirm') else 'not confirmed'})"
               if isinstance(rep.get("level3"), dict) else "") + ". "
            f"Specification {e(rep['specification']['version'])}, validator {e(rep['validator']['version'])}, "
            f"run {e(rep['run_at_utc'])}.</p>\n"
            f"<dl>{dl}</dl>\n"
            f"<ul>{notes}</ul>\n"
            "<table border=\"1\"><tr><th>Check</th><th>Status</th><th>Title</th><th>Reason</th><th>Details</th></tr>\n"
            + "\n".join(rows) + "\n</table>\n"
            f"<h2>Pointers</h2><ul>{ptrs}</ul>\n"
            f"<p>{e(rep['disclaimer'])}</p>\n"
            f"<p>report_sha256 {e(rep['report_sha256'])}<br>report_content_sha256 {e(rep.get('report_content_sha256', ''))}</p>\n</body></html>\n")


def write_report(rep: dict, out_dir: str) -> str:
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "conformance_report.json")
    data = json.dumps(rep, indent=2, ensure_ascii=False).encode("utf-8") + b"\n"
    with open(path, "wb") as f:
        f.write(data)
    with open(path + ".sha256", "w", encoding="ascii", newline="\n") as f:
        f.write(f"{sha256_bytes(data)}  conformance_report.json\n")
    with open(os.path.join(out_dir, "conformance_report.html"), "w", encoding="utf-8", newline="\n") as f:
        f.write(render_html(rep))
    return path
