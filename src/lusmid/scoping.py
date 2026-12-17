"""Which Level 2+ checks are in scope for a package (spec 4.3 profile table, R4-05, 4.5 "Applies to" column).

One place for every scoping rule, so check modules only declare `level=2`. A check that is out of scope reports
`not-run` with the reason and never blocks a level (CheckResult.out_of_scope). Level 1 checks are not scoped
here: they keep their own `applies` functions (Stage 1 behaviour).

Whether the *subject* of an in-scope check exists (for example no lakehouse anchors, a live copy with nothing to
anchor) is not scoping: the check's own `applies` reports `pass` with "nothing to check".
"""

GMP_PROFILE = "lusmid:gmp-record/0.1"
QC_PROFILE = "lusmid:qc-results/0.1"
BATCH_PROFILE = "lusmid:batch-process/0.1"

# 4.3: a public_reference package at Level 2 runs only these Level 2 checks.
PUBLIC_REFERENCE_L2 = {"P1-PRV-01", "P1-LIN-01", "P1-XFR-01", "P1-EXC-01", "P1-QUA-01", "P1-QUA-02", "P1-DIC-01",
                       "P1-CAT-01", "P1-REF-01", "P1-VER-01", "P2-ANC-01"}

# R4-18 (4.6): Level 3 checks by lusmid.dataset_role. P3-LEAK-01 in a development package reports a not-run that
# does not block: the development package carries no test manifest and the comparison with the test records runs in
# the custody run (P3C-SEP-01; the check decides, CODE01-B CC-21/CC-22). P3-HIT-01 applies when human in the loop
# is declared, whatever the role. A missing or unknown role is read as `full` (spec_issues_P31.md P31-2).
ALL_ROLES = {"development", "test", "monitoring", "full"}
ROLE_SCOPE = {
    **{c: ALL_ROLES for c in ("P3-INT-01", "P3-INT-02", "P3-INT-03", "P3-INT-04", "P3-INT-05", "P3-SUB-01",
                              "P3-SYN-01", "P3-SYN-02", "P3-SYN-03", "P3-BND-01", "P3-DEC-01")},
    **{c: {"development", "test", "full"} for c in ("P3-SPL-01", "P3-SPL-02", "P3-SPL-03", "P3-PRE-01",
                                                    "P3-COV-01", "P3-LEAK-01")},
    **{c: {"test", "full"} for c in ("P3-SPL-04", "P3-SPL-05", "P3-LAB-01", "P3-USE-01")},
    "P3-MON-01": {"monitoring", "full"},
    "P3-HIT-01": ALL_ROLES,
}
# P53-B4: checks that, in the development package of a package set (it carries evidence/set.json), run on the whole
# set in the custody run (the sealed test package is reached with --custody-env).
SET_WHOLE_CHECKS = {"P3-SPL-04"}

# 4.5 "Applies to" column, per check. Each entry: list of conditions, all must hold.
# Conditions: ("record_class", value), ("access", {values}), ("profile", id), ("scope_decision", value).
CHECK_SCOPE = {
    "P1-LIN-02": [("record_class", "gmp_record")],
    "P1-CAT-01": [("access", {"public"})],
    "P1-ODCS-01": [("access", {"internal", "restricted"})],
    "P1-ODCS-02": [("access", {"internal", "restricted"})],
    "P1-REF-02": [("record_class", "gmp_record")],
    "P1-REF-03": [("record_class", "gmp_record")],
    "P2-REL-01": [("record_class", "gmp_record"), ("scope_decision", "in_gmp")],
    # P4 profile checks apply to any record class that declares the profile (4.3 "Checks apply from Level 2";
    # R4-05 excludes only P2 checks for research). public_reference keeps its own list above.
    # spec_issues_P28_frame.md P28F-12 (replaces P16-5 for P4).
    "P4-QC-01": [("profile", QC_PROFILE)],
    "P4-QC-02": [("profile", QC_PROFILE)],
    "P4-BAT-01": [("profile", BATCH_PROFILE)],
}


def _scope_decision(pkg):
    g = pkg.lusmid.get("governance")
    d = g.get("gmp_scope_decision") if isinstance(g, dict) else None
    return d.get("decision") if isinstance(d, dict) else None


def in_scope(check_id: str, level: int, pkg):
    """(True, "") or (False, reason). Only Level 2+ checks are scoped."""
    if level < 2:
        return True, ""
    rc = pkg.record_class
    if check_id.startswith("P3-"):  # R4-05, 4.3 profile table: P3 checks apply to every record class at Level 3
        return _p3_scope(check_id, pkg)
    if check_id.startswith("P3C-"):  # module C (4.7): the development package of a package set (R4-19)
        return _p3c_scope(check_id, pkg)
    if rc == "public_reference":
        if check_id not in PUBLIC_REFERENCE_L2:
            return False, "not in scope for record_class public_reference (spec 4.3)"
    elif rc != "gmp_record":  # research, or an unknown class (P1-DP-01 reports that): no P2 checks (R4-05)
        if not check_id.startswith(("P1-", "P4-")):
            return False, f"not in scope for record_class {rc or 'unset'}: P2 checks apply to gmp_record (R4-05)"
    for kind, want in CHECK_SCOPE.get(check_id, []):
        if kind == "record_class" and rc != want:
            return False, f"not in scope: applies to record_class {want} only (spec 4.5)"
        if kind == "access" and pkg.access not in want:
            return False, f"not in scope: applies when access is {' or '.join(sorted(want))} (spec 4.5)"
        if kind == "profile" and want not in pkg.profiles:
            return False, f"not in scope: needs profile {want} (spec 4.3)"
        if kind == "scope_decision" and _scope_decision(pkg) != want:
            return False, f"not in scope: applies when governance.gmp_scope_decision is {want} (spec 4.5)"
    return True, ""


def _p3_scope(check_id, pkg):
    from . import level3
    role = level3.scope_role(pkg)  # P53-B5: a monitoring package holding split data is checked by what it holds
    if check_id in SET_WHOLE_CHECKS and role == "development" and level3.declared_role(pkg) == "development" \
            and pkg.exists("evidence/set.json"):
        # P53-B4: the sealed test package holds the test records but not the train-only subgroup values, so
        # P3-SPL-04 runs on the whole set in the development package's custody run
        return True, ""
    roles = ROLE_SCOPE.get(check_id)
    if roles is not None and role not in roles:
        return False, f"not in scope for dataset_role {role} (R4-18)"
    if check_id == "P3-HIT-01" and not level3.hitl_declared(pkg):
        return False, "not in scope: human in the loop is not declared in evidence/intended_use.json (R4-18)"
    return True, ""


# Module C (4.7, R4-19; build/spec_issues_P42.md): the P3C checks run on the development package of a package set,
# which reaches the sealed test package in a custody run (--custody-env). A sealed test package (role test) is
# checked as a member of that run, so its P3C checks are out of scope; a full or monitoring package is not a set
# member (the report says a 3+C claim needs a set). R4-07: public_reference never declares module C.
MODULE_C_ROLES = {"development"}


def _p3c_scope(check_id, pkg):
    from . import level3, level3c
    if pkg.record_class == "public_reference":
        return False, "not in scope: a public_reference package does not declare module C (R4-07)"
    role = level3.dataset_role(pkg)
    if role not in MODULE_C_ROLES:
        return False, (f"not in scope for dataset_role {role}: module C checks run on the development package of a "
                       f"package set, which checks the sealed test package with --custody-env (R4-19, R6-43)")
    if check_id == "P3C-SUP-01" and level3c.supplier_is_regulated_user(pkg) is True:
        return False, ("not in scope: evidence/intended_use.json declares that the model was built by the regulated "
                       "user (model_supplier.regulated_user true), so no supplier evidence is needed (R6-50)")
    return True, ""
