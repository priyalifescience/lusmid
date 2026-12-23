"""Qualification kit: evidence that supports a site's own qualification of the LUSMID tools for GMP use.

It records what is installed (version, Python, dependencies, a SHA-256 of every LUSMID source and data file and one
installation fingerprint), runs the Level 1 conformance cases (a good package, one broken copy per Level 1 check and
two runs without a QMS index; each has a known expected result) and compares the outcome, lists the known limits,
and compares the installation with an earlier manifest so a change can be seen before re-use.

Background (drafts, not final law): the July 2025 draft revision of EU GMP Annex 11 asks firms to qualify tools
they use, including tools for audit-trail review (chapter 7, 12.5); GAMP 5 (2nd ed.) and FDA's computer software
assurance thinking favour risk-based use of supplier evidence. This kit supports the site's own qualification; it
is not a validation and does not replace the site's procedure.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import shutil
import sys
import tempfile

from .. import SPEC_TEXT_VERSION, __version__
from .base import Report, ToolProblem

COMMAND = "qualify"
TITLE = "Qualification kit"
SUMMARY = ("record what is installed, run the Level 1 conformance cases with known expected results and list the "
           "known limits: evidence for your own qualification of the LUSMID tools")
HELP = ("Run it when you install LUSMID, after every update and before a periodic review. Keep the report with your "
        "qualification records and the installation manifest it makes; next time, give that manifest as the earlier "
        "manifest to see exactly what changed.")
INPUTS = [
    {"id": "expected", "label": "Earlier installation manifest (optional)", "accept": ".json,application/json",
     "help": "lusmid_installation_manifest.json from an earlier run, to see what changed"},
    {"id": "conformance", "label": "Conformance cases folder (command line only, optional)", "multiple": True,
     "help": "the conformance folder from the LUSMID release; found by itself in a source checkout and in the browser"},
]
OPTIONS = [
    {"id": "site", "label": "Site or company", "type": "text"},
    {"id": "intended_use", "label": "Intended use at your site", "type": "text",
     "help": "for example: self-check of data packages before QA review; not used for batch release decisions"},
    {"id": "risk", "label": "Your risk class for this use", "type": "select", "default": "",
     "choices": [["", "Not stated"], ["low", "Low"], ["medium", "Medium"], ["high", "High"]]},
    {"id": "skip_cases", "label": "Skip the conformance cases (identity only)", "type": "bool"},
]

KNOWN_LIMITS = [
    "LUSMID gives a self-check result. It is not a certification, and passing its checks is not evidence of compliance.",
    "EU GMP Annex 22 and the revised Annex 11 and Chapter 4 are drafts (July 2025). Checks that follow them may change "
    "when the final texts appear.",
    "Level 3 and 3+C checks are provisional in specification 0.1.",
    "QMS pointers are resolved only against the QMS index export given; LUSMID does not connect to an eQMS.",
    "The free-text protection of the AI use gate caught 7 of 15 new, unseen instructions to an AI in the publisher's "
    "own test (17 Dec 2026). Do not rely on it as the only protection.",
    "Known gaps stated in the LUSMID guides: a site that is only in the United States cannot open the AI use gate; "
    "the gate asks whether package data is sent outside but does not yet use the answer; invented 'lusmid:' marks are "
    "accepted without a warning; a fixed, non-critical model may act without a person's approval.",
    "The review tools (QMS import, data move check, audit trail review aid, AI test data check, partner exchange "
    "package) work on the exported files given. They are keyword- and rule-based review aids and can miss problems.",
    "Column names and status words for eQMS exports come from public documentation; check the suggested mapping for "
    "every new report.",
    "The browser checker and the command-line tool run the same Python code; compare their installation fingerprints "
    "to confirm.",
]


def _package_dir():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def installation_manifest() -> dict:
    """SHA-256 of every LUSMID source and data file (no caches) and one fingerprint over the sorted list."""
    root = _package_dir()
    files = {}
    for d, dirs, fs in os.walk(root):
        dirs[:] = sorted(x for x in dirs if x != "__pycache__")
        for f in sorted(fs):
            if f.endswith((".pyc", ".pyo")):
                continue
            p = os.path.join(d, f)
            with open(p, "rb") as fh:
                files[os.path.relpath(p, root).replace(os.sep, "/")] = hashlib.sha256(fh.read()).hexdigest()
    lines = "".join(f"{k}\t{v}\n" for k, v in sorted(files.items()))
    try:
        from ..report import dependency_versions
        deps = dependency_versions()
    except Exception:  # pragma: no cover - metadata missing in some runtimes
        deps = {}
    return {"format": "lusmid-installation/0.1", "lusmid": __version__, "specification": SPEC_TEXT_VERSION,
            "python": platform.python_version(), "platform": sys.platform, "dependencies": deps,
            "files": files, "installation_sha256": hashlib.sha256(lines.encode("utf-8")).hexdigest()}


def _find_conformance(inputs) -> tuple[str | None, str | None]:
    """(folder with expected.json, temp folder to remove). From the input files, a source checkout, or the copy
    the browser checker unpacks."""
    items = inputs.get("conformance") or []
    if items:
        tmp = tempfile.mkdtemp(prefix="lusmid-qual-in-")
        for name, data in items:
            norm = os.path.normpath(name)
            if norm.startswith("..") or os.path.isabs(norm):
                shutil.rmtree(tmp, ignore_errors=True)
                raise ToolProblem(f"unsafe path in the conformance files: {name}")
            p = os.path.join(tmp, norm)
            os.makedirs(os.path.dirname(p) or tmp, exist_ok=True)
            with open(p, "wb") as fh:
                fh.write(data)
        for d, _, fs in os.walk(tmp):
            if "expected.json" in fs and os.path.isdir(os.path.join(d, "fixtures")):
                return d, tmp
        shutil.rmtree(tmp, ignore_errors=True)
        raise ToolProblem("the conformance files hold no expected.json with a fixtures folder beside it")
    for cand in (os.path.join(os.path.dirname(os.path.dirname(_package_dir())), "conformance"),
                 "/lib/lusmid_conformance/conformance", "/lib/lusmid_conformance"):
        if os.path.isfile(os.path.join(cand, "expected.json")) and os.path.isdir(os.path.join(cand, "fixtures")):
            return cand, None
    return None, None


def run_cases(folder: str) -> list:
    """Run every Level 1 conformance case on a copy (the originals are never touched). One row per case:
    [case, check or run, expected fail, got fail, expected warn, got warn, level expected/got, exit expected/got, ok]."""
    from ..cli import validate
    with open(os.path.join(folder, "expected.json"), encoding="utf-8") as f:
        exp = json.load(f)
    work = tempfile.mkdtemp(prefix="lusmid-qual-")
    try:
        shutil.copytree(folder, os.path.join(work, "c"), ignore=shutil.ignore_patterns("level2", "level3", "level3c",
                                                                                         "use_gate"))
        base = os.path.join(work, "c")
        qms = os.path.join(base, exp["qms_index"])
        rows = []
        for e in exp["fixtures"]:
            hook = (lambda r: r.pop("disclaimer", None)) if e.get("report_mutation") == "drop_disclaimer" else None
            o = e.get("options") or {}
            rep, code = validate(os.path.join(base, "fixtures", e["fixture"]), quiet=True,
                                 qms_index=qms if o.get("qms_index", "default") == "default" else o["qms_index"],
                                 strict=bool(o.get("strict")), report_hook=hook)
            fails = sorted(c["id"] for c in rep["checks"] if c["status"] == "fail")
            warns = sorted(c["id"] for c in rep["checks"] if c["status"] == "warn")
            ok = fails == sorted(e["expect_fail"])
            if "expect_warn" in e:
                ok = ok and warns == sorted(e["expect_warn"])
            if "level_confirmed" in e:
                ok = ok and rep["level_confirmed"] == e["level_confirmed"]
            if "exit_code" in e:
                ok = ok and code == e["exit_code"]
            what = e.get("check") or e.get("run") or ("report without disclaimer" if hook else "all checks pass")
            rows.append([e["fixture"], what, ", ".join(sorted(e["expect_fail"])) or "none", ", ".join(fails) or "none",
                         ", ".join(sorted(e.get("expect_warn", []))) if "expect_warn" in e else "-",
                         ", ".join(warns) if "expect_warn" in e else "-",
                         f"{e['level_confirmed']} / {rep['level_confirmed']}" if "level_confirmed" in e else "-",
                         f"{e['exit_code']} / {code}" if "exit_code" in e else "-", "as expected" if ok else "DIFFERENT"])
        return rows
    finally:
        shutil.rmtree(work, ignore_errors=True)


def run(inputs, options):
    rep = Report(COMMAND, TITLE)
    rep.options(options)
    man = installation_manifest()
    # 1. intended use
    use = [["Site or company", options.get("site") or "(fill in)"],
           ["System", "LUSMID tools " + __version__ + " (command line and browser checker)"],
           ["Intended use", options.get("intended_use") or "(fill in: what LUSMID is used for, and what it is not used for)"],
           ["Risk class", options.get("risk") or "(fill in)"],
           ["GMP decision made by", "A person under the site's procedure; LUSMID results are input to that review"]]
    rep.section("Intended use statement", "Complete and approve this statement under your procedure.",
                columns=["Item", "Entry"], rows=use, key="intended_use")
    # 2. identity
    deps = man["dependencies"]
    ident = [["LUSMID version", man["lusmid"]], ["Specification", man["specification"]], ["Python", man["python"]],
             ["Platform", man["platform"]], ["Files recorded", str(len(man["files"]))],
             ["Installation fingerprint (SHA-256)", man["installation_sha256"]]] + \
            [[f"Dependency {k}", v] for k, v in sorted(deps.items())]
    rep.section("What is installed", "The installation fingerprint is a SHA-256 over the SHA-256 of every LUSMID "
                "source and data file. The same fingerprint means the same LUSMID code.", columns=["Item", "Value"],
                rows=ident, key="identity")
    rep.tile("LUSMID version", man["lusmid"])
    rep.tile("Installation fingerprint", man["installation_sha256"][:16] + "...")
    status = "pass"
    # 3. comparison with an earlier manifest
    earlier = (inputs.get("expected") or [None])[0]
    if earlier:
        name, data = earlier
        rep.input("earlier manifest", name, data)
        try:
            old = json.loads(data.decode("utf-8-sig"))
            assert isinstance(old, dict) and old.get("format") == "lusmid-installation/0.1"
        except (ValueError, AssertionError, UnicodeDecodeError):
            raise ToolProblem(f"{name} is not a LUSMID installation manifest") from None
        of, nf = old.get("files") or {}, man["files"]
        diff = [[p, "changed"] for p in sorted(set(of) & set(nf)) if of[p] != nf[p]] + \
               [[p, "new"] for p in sorted(set(nf) - set(of))] + [[p, "removed"] for p in sorted(set(of) - set(nf))]
        changes = [[k, str(old.get(k)), str(man.get(k))] for k in ("lusmid", "specification", "python", "platform")
                   if old.get(k) != man.get(k)]
        changes += [[f"dependency {k}", str((old.get("dependencies") or {}).get(k)), str(v)]
                    for k, v in sorted(deps.items()) if (old.get("dependencies") or {}).get(k) != v]
        same = old.get("installation_sha256") == man["installation_sha256"] and not changes
        rep.section("Compared with the earlier manifest",
                    "Same installation: no file, version or dependency differs." if same else
                    "Something differs. Assess the change under your change control before using the tools again.",
                    columns=["File", "Change"], rows=diff, status="pass" if same else "warn", key="compare_files")
        if changes:
            rep.section("Version and dependency changes", columns=["Item", "Earlier", "Now"], rows=changes,
                        status="warn", key="compare_versions")
        rep.tile("Changed since the earlier manifest", "none" if same else str(len(diff) + len(changes)),
                 "pass" if same else "warn")
        if not same:
            status = "warn"
    # 4. conformance cases
    tmp = None
    if options.get("skip_cases"):
        rep.section("Conformance cases", "Skipped on request: this report records the installation only.",
                    status="info", key="cases")
        status = "warn" if status == "pass" else status
        rep.tile("Conformance cases", "skipped", "warn")
    else:
        folder, tmp = _find_conformance(inputs)
        try:
            if not folder:
                rep.section("Conformance cases", "No conformance cases were found. Give the conformance folder from "
                            "the LUSMID release (--conformance DIR).", status="warn", key="cases")
                rep.tile("Conformance cases", "not found", "warn")
                status = "warn" if status == "pass" else status
            else:
                with open(os.path.join(folder, "expected.json"), "rb") as fh:
                    rep.input("conformance cases (expected results)", "expected.json", fh.read())
                rows = run_cases(folder)
                bad = [r for r in rows if r[-1] != "as expected"]
                rep.section("Conformance cases (Level 1)",
                            f"{len(rows) - len(bad)} of {len(rows)} cases gave the expected result. Each broken copy "
                            "must fail exactly its own check; the good package must pass every check.",
                            columns=["Case", "Tests", "Expected to fail", "Failed", "Expected warnings", "Warnings",
                                     "Level expected / got", "Exit code expected / got", "Result"],
                            rows=rows, status="fail" if bad else "pass", key="cases")
                rep.tile("Conformance cases", f"{len(rows) - len(bad)} of {len(rows)}", "fail" if bad else "pass")
                if bad:
                    status = "fail"
        finally:
            if tmp:
                shutil.rmtree(tmp, ignore_errors=True)
    # 5. limits, triggers
    rep.section("Known limits", items=KNOWN_LIMITS, key="limits")
    rep.section("Run this kit again when", items=[
        "a new LUSMID version is installed, or any LUSMID file changes (the fingerprint shows it);",
        "Python or a dependency is updated;",
        "the intended use or the risk class changes;",
        "your periodic review of the tool is due."], key="triggers")
    rep.attach("lusmid_installation_manifest.json", json.dumps(man, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
               label="Installation manifest")
    text = {"pass": "The installation is recorded and every conformance case gave its expected result.",
            "warn": "The installation is recorded; see the warnings before relying on the tools.",
            "fail": "At least one conformance case gave a different result. Do not use this installation for GMP work "
                    "until the difference is explained."}[status]
    rep.verdict(status, text)
    return rep
