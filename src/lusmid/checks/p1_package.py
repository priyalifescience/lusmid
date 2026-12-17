"""Level 1 package checks: P1-LAY-01, P1-DP-01, P1-FMT-01, P1-LIC-01, P1-ROLE-01, P1-RPT-01 (spec 4.4)."""
import functools
import json
import os
import re

from .. import rules, schemas, tables
from ..canonical import loads_ijson
from ..level2 import lone_surrogate_path
from ..package import is_validator_output
from ..registry import Finding, check

# ---- P1-LAY-01: names and locations of 5.2 (R5-01, R5-02) --------------------------------

ROOT_NAMES = ["datapackage.json", "README.md", "croissant.json", "provenance.json", "quality.json", "dictionary.csv",
              "exclusions.csv", "dcat.jsonld", "odcs.yaml", "crosswalk.json", "SHA256SUMS",
              "conformance_report.json", "conformance_report.json.sha256", "conformance_report.html",
              "release_ref.json", "badge.svg"]
EVIDENCE_NAMES = ["refs.json", "audit_trail_refs.json", "retention.json", "retention_inputs.csv", "intended_use.json",
                  "split.json", "splits.csv", "labels.json", "preprocessing.json", "monitoring_baseline.json",
                  "model_bindings.csv", "test_events.csv", "hitl_log.parquet", "set.json", "custody.json",
                  "test_usage_log.csv", "test_plan_ref.json", "predictions.parquet", "change_triggers.json",
                  "supplier_evidence.json", "retained_records.csv", "use_gate.json"]  # CC-12: R5-02, R9-05
KNOWN = {n.casefold(): n for n in ROOT_NAMES}
KNOWN.update({n.casefold(): "evidence/" + n for n in EVIDENCE_NAMES})


@check("P1-LAY-01", "Package layout: required root files, exact names and locations", needs_descriptor=False)
def lay_01(pkg, opts):
    out = []
    for req in ("datapackage.json", "README.md"):
        if req not in pkg.files:
            near = [f for f in pkg.files if f.casefold() == req.casefold()]
            msg = f"{req} is missing at the package root" + (f" (found {near[0]}: the name must match exactly)" if near else "")
            out.append(Finding("E", msg, req))
    for f in pkg.files:
        # 5.2 names apply at the package root and under evidence/ only: a table data/labels.json or a
        # codelists/README.md is a different file that happens to share a name (P14 A-11)
        parts = f.split("/")
        if len(parts) > 1 and parts[0].casefold() != "evidence":
            continue
        want = KNOWN.get(parts[-1].casefold())
        if want and f != want:
            out.append(Finding("E", f"must be at {want} (R5-02)", f))
    for r in pkg.resources:
        p, role = str(r.get("path", "")), r.get("lusmid:role")
        if role == "data" and tables.is_table(r) and not p.startswith("data/"):
            out.append(Finding("E", "data tables live under data/ (5.2)", p))
        if role == "codelist" and not p.startswith("codelists/"):
            out.append(Finding("E", "code lists live under codelists/ (5.2, 6.16)", p))
    return out


# ---- P1-DP-01: descriptor validates against the LUSMID profile (R5-04, R7-08) --------------

@check("P1-DP-01", "datapackage.json validates against the LUSMID 0.1 profile")
def dp_01(pkg, opts):
    out = [Finding("E", msg, path) for path, msg in schemas.errors(schemas.PROFILE_IRI, pkg.descriptor)]
    # CC-38 (R4-18, 15.2 --level): the effective claim decides, so a `--level 3` run fails like a declared Level 3
    # claim when lusmid.dataset_role is absent (the profile itself only sees the descriptor's own claim)
    claim = str(getattr(opts, "level_claimed", "") or "")
    if (claim in ("3", "3+C") and "dataset_role" not in pkg.lusmid
            and str(pkg.lusmid.get("level_claimed")) not in ("3", "3+C")):
        out.append(Finding("E", f"the claim used in this run is Level {claim} (from the command line), and a Level 3 "
                                f"or 3+C claim needs lusmid.dataset_role (development, test, monitoring or full) "
                                f"(R4-18)", "lusmid.dataset_role"))
    # Table Schemas given by path are validated too (they are part of the descriptor's meaning)
    for r in pkg.resources:
        sch = r.get("schema")
        if isinstance(sch, str):
            if sch.startswith(("http://", "https://")):
                out.append(Finding("E", "remote Table Schema not dereferenced (R15-03); store it in the package", r.get("path", "")))
                continue
            if not pkg.exists(sch):
                out.append(Finding("E", f"Table Schema file {sch} not found", r.get("path", "")))
                continue
            try:
                with open(pkg.path(sch), encoding="utf-8") as fh:
                    ts, ijson = loads_ijson(fh.read())
            except ValueError as e:
                out.append(Finding("E", f"Table Schema {sch} is not valid JSON: {e}", r.get("path", "")))
                continue
            bad = lone_surrogate_path(ts)
            if bad is not None:
                ijson = ijson + [f"a lone surrogate at {bad or '(root)'}"]
            if ijson:
                out.append(Finding("E", f"Table Schema {sch} is not I-JSON (R5-01a): {'; '.join(ijson)}",
                                   r.get("path", "")))
                continue
            sub = dict(pkg.descriptor)
            sub["resources"] = [dict(r, schema=ts)]
            for path, msg in schemas.errors(schemas.PROFILE_IRI, sub):
                out.append(Finding("E", msg, f"{sch} {path}"))
    return out


# ---- P1-FMT-01: allowed media types; no table only as PDF or image -------------------------

@check("P1-FMT-01", "Only allowed media types; no table present only as PDF or image", needs_descriptor=False)
def fmt_01(pkg, opts):
    out = []
    terms = _terms_paths(pkg)
    for f in pkg.content_files:
        cls, _ = rules.media_class(f)
        if cls is None and f not in terms:  # a LicenseRef terms file may be a bare LICENSE (P14 A-18a)
            out.append(Finding("E", "media type not on the allowed list (data/media_types.json)", f))
        elif cls in ("capture", "document") and f.startswith("data/"):
            out.append(Finding("E", "data/ holds tables; a PDF or image there is a table supplied only as PDF or "
                                    "image (L1-1); captures go in a FileSet folder such as images/", f))
    for r in pkg.resources:
        p = str(r.get("path", ""))
        cls, mt = rules.media_class(p)
        if r.get("lusmid:role") == "data" and cls in ("capture", "document") and not p.startswith("data/"):
            out.append(Finding("E", "a data table must not be supplied only as PDF or image (L1-1)", p))
        if tables.is_table(r) and cls not in ("table", "structured"):
            out.append(Finding("E", f"type 'table' needs CSV, Parquet or JSON data, not {mt or 'this format'}", p))
        if cls and r.get("mediatype") and r["mediatype"] != mt:
            out.append(Finding("W", f"declared mediatype {r['mediatype']} differs from the expected {mt}", p))
    return out


def _terms_paths(pkg):
    out = set()
    try:
        entries = list(_licence_entries(pkg))
    except Exception:  # noqa: BLE001 - a broken descriptor is reported by P1-DP-01
        return out
    for _, lic in entries:
        if isinstance(lic, dict) and str(lic.get("name", "")).startswith("LicenseRef-") and lic.get("path"):
            out.add(str(lic["path"]))
    return out


# ---- P1-LIC-01: licences, access, personal data, residency ---------------------------------

@functools.lru_cache(maxsize=None)
def _spdx():
    d = json.load(open(os.path.join(rules.DATA, "spdx_ids.json"), encoding="utf-8"))
    return set(d["ids"]), set(d["deprecated"])


LICREF = re.compile(r"^LicenseRef-[A-Za-z0-9.]+-[A-Za-z0-9.-]+$")


def _list(v):
    """A list value, or [] when the descriptor has another type there (P1-DP-01 reports it; P50)."""
    return v if isinstance(v, list) else []


def _licence_entries(pkg):
    for i, lic in enumerate(_list(pkg.lusmid.get("licences"))):
        yield f"lusmid.licences[{i}]", lic
    for i, lic in enumerate(_list((pkg.descriptor or {}).get("licenses"))):
        yield f"licenses[{i}]", lic
    for r in pkg.resources:
        for i, lic in enumerate(_list(r.get("licenses"))):
            yield f"{r.get('path')} licenses[{i}]", lic


@check("P1-LIC-01", "Licences are SPDX or LicenseRef with terms; access, personal data and residency declared")
def lic_01(pkg, opts):
    ids, deprecated = _spdx()
    out = []
    L = pkg.lusmid
    if not L.get("licences"):
        out.append(Finding("E", "no licence declared in lusmid.licences", "lusmid.licences"))
    for where, lic in _licence_entries(pkg):
        name = lic.get("name") if isinstance(lic, dict) else None
        if not isinstance(name, str) or not name:
            out.append(Finding("E", "licence entry has no name", where))
            continue
        if name.startswith("LicenseRef-"):
            if not LICREF.match(name):
                out.append(Finding("E", f"{name} must have the form LicenseRef-<publisher>-<slug>", where))
            terms = lic.get("path")
            if not terms:
                out.append(Finding("E", f"{name} needs a terms path", where))
            elif not str(terms).startswith(("http://", "https://")) and not pkg.exists(str(terms)):
                out.append(Finding("E", f"terms file {terms} not found in the package", where))
        elif name not in ids:
            # SPDX identifiers match case-insensitively (SPDX spec, Annex B); the canonical spelling is advised
            hint = [i for i in ids if i.casefold() == name.casefold()]
            if hint:
                out.append(Finding("W", f"{name} matches SPDX {hint[0]} only when case is ignored; write {hint[0]}",
                                   where))
                if hint[0] in deprecated:
                    out.append(Finding("W", f"{hint[0]} is a deprecated SPDX identifier", where))
            else:
                out.append(Finding("E", f"{name} is not an SPDX licence identifier", where))
        elif name in deprecated:
            out.append(Finding("W", f"{name} is a deprecated SPDX identifier", where))
    for key in ("access", "personal_data"):
        if not L.get(key):
            out.append(Finding("E", f"lusmid.{key} is not declared", f"lusmid.{key}"))
    if L.get("access") in ("internal", "restricted"):
        if not L.get("residency"):
            out.append(Finding("E", "internal and restricted packages declare residency", "lusmid.residency"))
        if not isinstance(L.get("external_llm_allowed"), bool):
            out.append(Finding("E", "internal and restricted packages declare external_llm_allowed (true/false)",
                               "lusmid.external_llm_allowed"))
    return out


# ---- P1-ROLE-01: every resource carries a valid lusmid:role (R5-06) --------------------------

ROLES = {"data", "card", "evidence", "view", "payload", "codelist", "fileset-index"}


@check("P1-ROLE-01", "Every resource carries a valid lusmid:role")
def role_01(pkg, opts):
    out = []
    raw = (pkg.descriptor or {}).get("resources")
    if not isinstance(raw, list) or not raw:
        return [Finding("E", "descriptor has no resources", "resources")]
    for i, r in enumerate(raw):
        path = r.get("path") if isinstance(r, dict) else None
        where = path if isinstance(path, str) else f"resources[{i}]"
        role = r.get("lusmid:role") if isinstance(r, dict) else None
        if role is None:
            out.append(Finding("E", "lusmid:role is missing", where))
        elif not isinstance(role, str) or role not in ROLES:  # P50: a list role crashed the set lookup
            out.append(Finding("E", f"lusmid:role '{role}' is not one of {', '.join(sorted(ROLES))}", where))
        elif where == "README.md" and role != "card":
            out.append(Finding("E", "README.md is the dataset card and has lusmid:role 'card'", where))
    return out


# ---- P1-RPT-01: the report records what R15-08 requires ---------------------------------------
# Runs after every other check, on the report itself (see cli.validate). Registered here so it is listed.

@check("P1-RPT-01", "Report records spec, profiles, level, baseline, validator, dependencies, date, disclaimer",
       needs_descriptor=False)
def rpt_01(pkg, opts):
    rep = getattr(opts, "draft_report", None)
    if rep is None:
        return [Finding("E", "report not available to the check")]
    out = [Finding("E", msg, path) for path, msg in schemas.errors(schemas.REPORT_IRI, rep)]
    if pkg.descriptor_error and not rep.get("descriptor_error"):  # CC-04: R15-08, a key the schema cannot require
        out.append(Finding("E", "datapackage.json is missing or cannot be parsed, but the report has no "
                                "descriptor_error (R15-08)", "$"))
    return out
