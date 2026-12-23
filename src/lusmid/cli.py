"""Command line: `lusmid validate <PACKAGE_DIR>` (spec 15.2) and `lusmid version`.

Offline only: no network access, no telemetry, nothing uploaded (R15-03, R15-04).
"""
import argparse
import json
import os
import sys

from . import SPEC_VERSION, __version__, use_gate
from .package import load
from .registry import REGISTRY, CheckResult, run_check
from . import qms_import
from .report import EXIT_ERROR, LEVELS, build_report, exit_code, level_number, qms_index_info, write_report


def _print(*args, file=None, **kw):
    """print() that never fails on the console's encoding (P50): a finding message can quote package text (emoji,
    combining marks, lone surrogates from a JSON \\uD800 escape) that a cp1252 console or a redirected stream cannot
    encode. Such characters are written as backslash escapes instead of ending the run with a traceback."""
    stream = file if file is not None else sys.stdout
    enc = getattr(stream, "encoding", None) or "utf-8"
    text = (kw.get("sep") or " ").join(str(a) for a in args)
    print(text.encode(enc, "backslashreplace").decode(enc, "replace"), file=stream, end=kw.get("end", "\n"))


def clean_hash(text):
    """64 lower-case hex digits, or ValueError. Accepts the sha256: prefix."""
    h = str(text).strip().lower().removeprefix("sha256:")
    if len(h) != 64 or any(x not in "0123456789abcdef" for x in h):
        raise ValueError("--expect-hash: give the 64 characters that `lusmid fingerprint` prints")
    return h


def _load_checks():
    from . import checks  # noqa: F401  (registers every check)


def _resolve_level(pkg, level):
    """R4-01: the claim comes from lusmid.level_claimed; a --level given on the command line wins and is noted."""
    pkg_claim = pkg.lusmid.get("level_claimed") if pkg.descriptor is not None else None
    pkg_claim = str(pkg_claim) if pkg_claim is not None else None
    notes = []
    if level is None:
        if pkg_claim in LEVELS:
            return pkg_claim, "package", notes
        if pkg_claim is not None:
            notes.append(f"lusmid.level_claimed {pkg_claim!r} is not 1, 2, 3 or 3+C; Level 1 assumed")
        return "1", "default", notes
    claim = str(level)
    if pkg_claim is not None and pkg_claim != claim:
        notes.append(f"command line level {claim} used instead of the package's lusmid.level_claimed {pkg_claim}")
    return claim, "command line", notes


def _sealed_member_level(path):
    """The level the sealed test package is checked at in a custody run: its own claim when it is 3 or 3+C, else 3
    (its P3C content is checked from the development package; build/spec_issues_P42.md)."""
    m = load(path)
    c = m.lusmid.get("level_claimed") if m.descriptor is not None else None
    return str(c) if str(c) in ("3", "3+C") else "3"


RELEASE_OUT_REFUSED = ("--verify-release: the report would be written inside the package folder, where it replaces "
                       "the pre-release conformance_report.json that release_ref.json cites (R6-14 b, c: the frozen "
                       "package and its pre-release report are archived read-only). Give --out with a folder outside "
                       "the package, or --no-report; nothing was checked or written")


def _inside(child, parent):
    """True when folder `child` is `parent` or lies inside it (paths compared after realpath / normcase)."""
    c, p = (os.path.normcase(os.path.realpath(x)) for x in (child, parent))
    try:
        return os.path.commonpath([c, p]) == p
    except ValueError:  # different drives
        return False


def release_out_problem(path, out, verify_release):
    """P53-A1: a release-verification run never writes its report into the package folder (it would overwrite the
    pre-release report that P2-REL-01 verifies, and a second identical run would then fail). The message, or None."""
    if verify_release and out and _inside(out, path):
        return RELEASE_OUT_REFUSED
    return None


def validate(path, level=None, strict=False, out=None, quiet=False, qms_index=None, report_hook=None,
             verify_release=False, previous=None, custody_env=None, expect_hash=None, gate_run=False):
    """Run the checks on one package folder. Returns (report dict, exit code).
    level: None = use lusmid.level_claimed (R4-01); '1', '2', '3', '3+C' (or 1-3) overrides it.
    verify_release: release-verification run (P2-REL-01, P2-ANC-01; R6-14).
    previous: folder of the previous frozen version, for P1-VER-01 (R14-05).
    custody_env: folder of the sealed test package (R4-19). The run then happens inside the custody environment:
      the sealed test package is checked first (same QMS index, its own claim or Level 3) and the development
      package's P3C checks reach it (level3c.sealed_package); the report's `set` block names both members.
    report_hook: test-only callable that alters the draft report before P1-RPT-01 checks it (conformance fixture).
    Raises ValueError when verify_release is set and `out` lies inside the package folder (P53-A1)."""
    refused = release_out_problem(path, out, verify_release)
    if refused:
        raise ValueError(refused)
    _load_checks()

    class Opts:
        pass

    sealed_rep = None
    if custody_env:  # both members are checked in one run (R4-19): the sealed test package first
        sealed_rep, _ = validate(custody_env, level=_sealed_member_level(custody_env), strict=strict, quiet=True,
                                 qms_index=qms_index)

    from .tables import clear_cache
    clear_cache()
    pkg = load(path)
    opts = Opts()
    claim, source, notes = _resolve_level(pkg, level)
    opts.level_claimed, opts.level_source, opts.level_notes = claim, source, notes
    opts.level, opts.strict = level_number(claim), strict
    opts.qms_index = os.path.abspath(qms_index) if qms_index else None
    opts.verify_release = bool(verify_release)
    opts.gate_run = gate_run  # `lusmid gate`: the fingerprint is then a must for a GMP use (R6-62)
    opts.expect_hash = clean_hash(expect_hash) if expect_hash else None
    opts.previous = os.path.abspath(previous) if previous else None
    opts.previous_name = os.path.basename(opts.previous) if opts.previous else None
    opts.level_cap = None  # a check may lower it (R15-10a) and add a line to opts.level_notes
    opts.sampling = None  # P1-SNAP-01 records pushdown sampling here (R5-36)
    opts.custody_env = os.path.abspath(custody_env) if custody_env else None  # R4-19 custody run
    opts.sealed_report = sealed_rep
    opts.set_block = None
    if pkg.descriptor is not None:
        from .hashing import canonical_hash
        try:
            pkg.canonical_hash = canonical_hash(pkg.descriptor)
        except ValueError:
            pkg.canonical_hash = None
    results = [run_check(c, pkg, opts) for cid, c in REGISTRY.items() if cid != "P1-RPT-01"]
    from .checks.p2_gmp_l1 import pointer_report
    try:
        opts.pointers = pointer_report(pkg, opts)
    except Exception:  # noqa: BLE001  (the pointer list must not stop the report)
        opts.pointers = []
    opts.qms_index_info = qms_index_info(opts.qms_index)
    if pkg.descriptor is not None and (claim == "3+C" or opts.custody_env):
        from . import level3c
        try:
            opts.set_block = level3c.set_block(pkg, opts)
        except Exception as e:  # noqa: BLE001  (the set block must not stop the report; exit code 3, R15-06)
            opts.set_internal_error = True
            opts.set_block = {"custody_env": bool(opts.custody_env), "development": {"root_name": os.path.basename(
                pkg.root), "name": None, "canonical_hash": None}, "set_json": None, "sealed_test": None,
                "binding_problems": [f"internal error while reading the package set: {type(e).__name__}: {e}"],
                "members_pass": False}
    # P1-RPT-01 checks the finished report: build it once with a provisional entry, check it, rebuild.
    rpt = REGISTRY["P1-RPT-01"]
    provisional = CheckResult(rpt.check_id, "pass", rpt.title, rpt.level)
    opts.draft_report = build_report(pkg, results + [provisional], opts, canonical_hash=getattr(pkg, "canonical_hash", None))
    if report_hook is not None:
        report_hook(opts.draft_report)
    results.append(run_check(rpt, pkg, opts))
    rep = build_report(pkg, results, opts, canonical_hash=getattr(pkg, "canonical_hash", None))
    code = exit_code(opts.level, rep["level_confirmed"], rep.get("level3"))
    if pkg.descriptor_error and rep["level_confirmed"] == 0:
        code = EXIT_ERROR  # R15-06: descriptor-parse error
    if any(r.internal_error for r in results) or getattr(opts, "set_internal_error", False):
        code = EXIT_ERROR  # R15-06: internal error
    if sealed_rep is not None and any(str(c.get("reason", "")).startswith("internal error")
                                      for c in sealed_rep.get("checks", [])):
        code = EXIT_ERROR  # R15-06: internal error while checking the sealed test package of the set
    if code == 0 and rep["use_gate"]["status"] == use_gate.DO_NOT_USE:
        code = use_gate.EXIT_USE_GATE  # R6-52: a closed gate never exits 0
    if out:
        write_report(rep, out)
    if not quiet:
        print_summary(rep)
    return rep, code


def _above_claim(c):
    return c["status"] == "not-run" and str(c.get("reason", "")).startswith("outside claimed level")


def _module_c_skipped(c):
    """A module C check not run because the claim is not 3+C (registered at level 3, not above the claim; P53-A14)."""
    return _above_claim(c) and str(c.get("id", "")).startswith("P3C-") and "module C" in str(c.get("reason", ""))


def _out_of_scope(c):
    return c["status"] == "not-run" and str(c.get("reason", "")).startswith("not in scope")


def print_summary(rep, brief=False):
    """Console summary. Checks above the claimed level are counted, not listed (they are in the report). brief
    (`--quiet`): only the checks that did not pass, the level notes and the result lines."""
    _print(f"LUSMID self-check (spec {rep['specification']['version']}, validator {rep['validator']['version']})")
    if rep.get("descriptor_error"):
        _print(f"  descriptor: {rep['descriptor_error']}")
    above = module_c = scope = 0
    for c in rep["checks"]:
        if _module_c_skipped(c):
            module_c += 1
            continue
        if _above_claim(c):
            above += 1
            continue
        if brief and _out_of_scope(c):  # P53-A14: --quiet counts the out-of-scope checks (they never block)
            scope += 1
            continue
        if brief and c["status"] == "pass":
            continue
        mark = {"pass": "ok  ", "fail": "FAIL", "warn": "warn", "advisory": "adv ",
                "n/a-justified": "n/a ", "not-run": "--  "}[c["status"]]
        _print(f"  {mark} {c['id']:<12} {c['title']}" + (f"  ({c['reason']})" if c.get("reason") else ""))
        for f in c.get("findings", [])[:10]:
            _print(f"         {f['severity']} {f.get('where', '')}: {f['message']}")
        if len(c.get("findings", [])) > 10:
            _print(f"         ... {len(c['findings']) - 10} more in the report")
    if above:
        _print(f"  --   {above} checks above the claimed level {rep['level_claimed']} were not run (listed in the report)")
    if module_c:
        _print(f"  --   {module_c} module C checks were not run: claim {rep['level_claimed']}, not 3+C (listed in the "
               f"report)")
    if scope:
        _print(f"  --   {scope} {'check is' if scope == 1 else 'checks are'} out of scope for this package (record "
               f"class, profile, access or dataset role; never blocking; listed in the report)")
    s = rep["summary"]
    for n in rep.get("level_notes", []):
        _print(f"  note: {n}")
    l3 = rep.get("level3")
    if isinstance(l3, dict):
        lvl = "3+C" if rep.get("level_claimed") == "3+C" else "3"
        why = str(l3.get("reason"))
        why = why.split(" is not confirmed: ", 1)[1] if " is not confirmed: " in why else why
        _print(f"  Level {lvl} (provisional, advisory): {'would confirm' if l3.get('would_confirm') else 'not confirmed'}"
              f" - {why}")
    st = rep.get("set")
    if isinstance(st, dict):
        dev, sealed = st.get("development") or {}, st.get("sealed_test")
        _print(f"  package set (R4-19): development {dev.get('name')} {str(dev.get('canonical_hash'))[:12]}...; sealed "
              f"test " + (f"{sealed.get('name')} {str(sealed.get('sealed_hash'))[:12]}..., Level 3 checks "
                          f"{'pass' if sealed.get('checks_pass') else 'do not pass'}" if isinstance(sealed, dict)
                          else "not checked (no --custody-env)"))
        for p in st.get("binding_problems") or []:
            _print(f"         E set: {p}")
    _print(f"Level claimed {rep['level_claimed']}, confirmed {rep['level_confirmed']} | "
          f"pass {s['pass']}, warn {s['warn']}, advice {s.get('advisory', 0)}, fail {s['fail']}, n/a {s['n/a-justified']}, not run {s['not-run']}")
    failed = [c["id"] for c in rep["checks"] if c["status"] == "fail"]
    blocked = [c["id"] for c in rep["checks"] if c["status"] == "not-run" and not _above_claim(c)
               and not str(c.get("reason", "")).startswith(("not in scope", "pre-release"))
               and "does not block the level" not in str(c.get("reason", ""))]  # R4-18: P3-LEAK-01, development
    if failed:
        _print(f"Failed: {', '.join(failed)}. Fix the E findings above; after any edit run `lusmid build` "
               f"again (it refreshes sizes, hashes and views), then validate again.")
    if blocked and rep["level_confirmed"] < level_number(rep["level_claimed"]):
        _print(f"Not run: {', '.join(blocked)}. Each gives its reason above; a missing input blocks the level.")
    _print_gate(rep.get("use_gate"), brief=True)
    _print("This is a self-check, not a certification.")


def _print_gate(g, brief=False):
    """6.17: the use gate, in capitals, so that nobody misses a closed gate."""
    if not isinstance(g, dict):
        return
    _print(f"USE GATE: {g['text']}")
    shown = g["reasons"][:5] if brief else g["reasons"]
    for r in shown:
        _print(f"  [{r['gate']} {'RULE BROKEN' if r['kind'] == 'violation' else 'NOT SHOWN'}] {r['message']}")
    if len(g["reasons"]) > len(shown):
        _print(f"  ... {len(g['reasons']) - len(shown)} more reasons: see use_gate in the report, or run `lusmid gate`")
    for w in g["warnings"]:
        _print(f"  {w}")


class _Parser(argparse.ArgumentParser):
    """CC-35 (R15-06, 15.2): a usage error (unknown option, missing PACKAGE_DIR) prints the usage and ends the run
    with exit code 3 (EXIT_ERROR), not argparse's 2, which R15-06 reserves for "no level reached"."""

    def error(self, message):
        self.print_usage(sys.stderr)
        _print(f"{self.prog}: error: {message}", file=sys.stderr)
        sys.exit(EXIT_ERROR)


def _parser():
    p = _Parser(prog="lusmid", description="LUSMID self-check tool (draft; nothing is "
                                "published). Start with `lusmid init`, then `lusmid build` and `lusmid validate`.")
    sub = p.add_subparsers(dest="cmd", parser_class=_Parser)
    v = sub.add_parser("validate", help="self-check a package folder")
    _add_validate_args(v)
    i = sub.add_parser("init", help="draft a package from CSV or Parquet files (a person fills in the rest)")
    i.add_argument("source", help=".csv or .parquet file, or a folder of them")
    i.add_argument("--out", help="new package folder (default: <name>-lusmid next to the source)")
    i.add_argument("--name", help="package name (default: from the source file name)")
    b = sub.add_parser("build", help="generate croissant.json and other views, fill in sizes and hashes")
    b.add_argument("package", help="package folder")
    s = sub.add_parser("seal", help="split a full Level 3 package into a development package and a sealed test "
                                    "package bound to the same split.json hash (module C, R6-43)")
    s.add_argument("package", help="folder of the full Level 3 package (dataset_role full)")
    s.add_argument("--dev-out", required=True, help="new folder for the development package (train and tune)")
    s.add_argument("--test-out", required=True, help="new folder for the sealed test package (test split)")
    s.add_argument("--code-ref", default=None, help="ref_id of a change_control or validation_report pointer in "
                   "evidence/refs.json for this lusmid version, written into the seal activity (R9-01)")
    g = sub.add_parser("gate", help="fail-safe use gate (6.17): may this AI use the data? Exit 0 only when no block is "
                                    "found; run it before anything connects to the package")
    g.add_argument("package", help="package folder")
    g.add_argument("--qms-index", help="site export qms_index.csv for resolving QMS pointers (R13-10)")
    g.add_argument("--custody-env", metavar="SEALED_DIR", help="folder of the sealed test package (3+C claim)")
    g.add_argument("--expect-hash", metavar="SHA256", help="the package fingerprint kept in your quality system; the check "
                   "fails when the package is a different one (R5-39)")
    g.add_argument("--write-form", action="store_true", help="write a blank evidence/use_gate.json to fill in (never "
                   "over an existing file); the gate stays closed until it is answered and listed in datapackage.json")
    g.add_argument("--family", help="model_family of the AI about to be connected, for example generative_llm")
    g.add_argument("--hosting", choices=[use_gate.INSIDE, use_gate.EXTERNAL], help="where that AI runs")
    d = sub.add_parser("diff", help="compare two versions of a package (schemas, hashes, pointers; R6-17)")
    d.add_argument("old", help="folder of the older version")
    d.add_argument("new", help="folder of the newer version")
    fp = sub.add_parser("fingerprint", help="print the package fingerprint; keep it outside the package, for example in your "
                                            "quality system, and compare it later with --expect-hash")
    fp.add_argument("package", help="package folder")
    q = sub.add_parser("qms-import", help="turn a document-list export from your eQMS (CSV or Excel report) into "
                                          "qms_index.csv and qms_index.meta.json for --qms-index (R13-10)")
    q.add_argument("export", help="the eQMS export: .csv, .xlsx or .xlsm")
    q.add_argument("--show", action="store_true", help="only show the columns found and the suggested mapping")
    q.add_argument("--mapping", metavar="FILE", help="a mapping file saved earlier with --save-mapping (same result every month)")
    q.add_argument("--save-mapping", metavar="FILE", help="write the mapping used to this file, for the next export")
    q.add_argument("--system", help="ID of your eQMS in the index, scheme:id, for example eqms:QMS-01")
    q.add_argument("--set", action="append", default=[], metavar="FIELD=COLUMN", help="choose the export column for a field "
                   "(fields: " + ", ".join(qms_import.FIELDS) + "); repeat as needed")
    q.add_argument("--status", action="append", default=[], metavar="WORD=STATUS", help="what a status word of your eQMS "
                   "means (" + ", ".join(qms_import.INDEX_STATUSES) + ")")
    q.add_argument("--skip-status", action="append", default=[], metavar="WORD", help="leave out rows with this status, "
                   "for example Draft")
    q.add_argument("--sheet", help="Excel sheet to read (default: the first sheet with data)")
    q.add_argument("--header-row", type=int, help="row number of the column names (default: found automatically)")
    q.add_argument("--date-order", choices=["dmy", "mdy", "ymd"], help="for dates such as 03/04/2026: day-month-year "
                   "(dmy) or month-day-year (mdy)")
    q.add_argument("--utc-offset", help="time zone of times written without one, for example +00:00 or -05:00")
    q.add_argument("--ref-id-template", help="how pointer IDs are made (default {document_id}@{version})")
    q.add_argument("--pattern", action="append", default=[], metavar="FIELD=REGEX", help="take the document_id or "
                   "version out of a combined value with a regular expression that has one group, for example "
                   "document_id=^(\\S+) for 'QP-001 Quality manual', or version=-(\\d+)$ for 'PE 009-18'")
    q.add_argument("--out", default="qms_index.csv", help="index file to write (default qms_index.csv)")
    q.add_argument("--force", action="store_true", help="replace existing output files")
    q.add_argument("--exported-at", help="date and time the eQMS report was run, with UTC offset (for the meta file)")
    q.add_argument("--exported-by", help="individual ID of the person who ran the export (for the meta file)")
    q.add_argument("--interface-doc", help="document number of the validation report covering this export interface")
    q.add_argument("--interface-version", help="version of that validation report")
    from .tools import available as _tools
    from .tools.base import add_parser as _tool_parser
    for _m in _tools():  # review tools (reconcile, audit-review, testdata, exchange, qualify): lusmid/tools/
        _tool_parser(sub, _m)
    sub.add_parser("version", help="print the tool version and the versions of its dependencies")
    return p


def _add_validate_args(v):
    v.add_argument("package", help="package folder")
    v.add_argument("--level", default=None, help="claimed level 1, 2, 3 or 3+C (default: lusmid.level_claimed). "
                   "Level 3 and 3+C are provisional: the report confirms at most Level 2 and gives Level 3 as advice "
                   "(R4-17)")
    v.add_argument("--strict", action="store_true", help="count warnings as failures")
    v.add_argument("--out", help="folder for conformance_report.json (default: the package root, spec 5.2; with "
                   "--verify-release a folder outside the package is required)")
    v.add_argument("--no-report", action="store_true", help="print only, write no report file")
    v.add_argument("--qms-index", help="site export qms_index.csv for resolving QMS pointers (R13-10)")
    v.add_argument("--verify-release", action="store_true",
                   help="release-verification run: P2-REL-01 checks release_ref.json (R6-14). Needs --out DIR outside "
                        "the package (or --no-report): the pre-release report in the package is never overwritten")
    v.add_argument("--expect-hash", metavar="SHA256", help="the package fingerprint kept in your quality system; the check "
                   "fails when the package is a different one (R5-39)")
    v.add_argument("--previous", help="folder of the previous frozen version, for P1-VER-01 (R14-05)")
    v.add_argument("--custody-env", metavar="SEALED_DIR",
                   help="folder of the sealed test package: the run happens inside the custody environment and checks "
                        "the package set (development package + sealed test package) for a 3+C claim (R4-19)")
    v.add_argument("--quiet", action="store_true",
                   help="print only the checks that did not pass, the notes and the result lines")


def _run_validate(a):
    if a.level is not None and a.level not in LEVELS:
        _print("--level must be 1, 2, 3 or 3+C", file=sys.stderr)
        return EXIT_ERROR
    if not os.path.isdir(a.package):
        _print(f"not a folder: {a.package}", file=sys.stderr)
        return EXIT_ERROR
    if a.qms_index and not os.path.isfile(a.qms_index):
        _print(f"--qms-index: file not found: {a.qms_index}", file=sys.stderr)
        return EXIT_ERROR
    if a.previous and not os.path.isdir(a.previous):
        _print(f"--previous: not a folder: {a.previous}", file=sys.stderr)
        return EXIT_ERROR
    if a.custody_env and not os.path.isdir(a.custody_env):
        _print(f"--custody-env: not a folder: {a.custody_env}", file=sys.stderr)
        return EXIT_ERROR
    if a.expect_hash:
        try:
            clean_hash(a.expect_hash)
        except ValueError as e:
            _print(str(e), file=sys.stderr)
            return EXIT_ERROR
    out = None if a.no_report else (a.out or a.package)
    refused = release_out_problem(a.package, out, a.verify_release)
    if refused:
        _print(refused, file=sys.stderr)
        return EXIT_ERROR
    rep, code = validate(a.package, level=a.level, strict=a.strict, out=out, quiet=True,
                         qms_index=a.qms_index, verify_release=a.verify_release, previous=a.previous,
                         custody_env=a.custody_env, expect_hash=a.expect_hash)
    print_summary(rep, brief=a.quiet)
    return code


def _run_gate(a):
    """`lusmid gate`: exit 0 = no blocking rule found, 5 = do not use, 3 = the tool could not run."""
    if not os.path.isdir(a.package) or (a.qms_index and not os.path.isfile(a.qms_index)) \
            or (a.custody_env and not os.path.isdir(a.custody_env)):
        _print("DO NOT USE: the package folder, the QMS index or the custody folder was not found", file=sys.stderr)
        return EXIT_ERROR
    if a.expect_hash:
        try:
            clean_hash(a.expect_hash)
        except ValueError as e:
            _print(f"DO NOT USE: {e}", file=sys.stderr)
            return EXIT_ERROR
    if a.write_form:
        import json
        target = os.path.join(a.package, *use_gate.USE_GATE.split("/"))
        if os.path.exists(target):
            _print(f"{use_gate.USE_GATE} already exists; nothing was written", file=sys.stderr)
            return EXIT_ERROR
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(use_gate.blank_form(load(a.package)), indent=2) + "\n")
        _print(f"blank form written to {target}")
    if bool(a.family) != bool(a.hosting):
        _print("DO NOT USE: give --family and --hosting together", file=sys.stderr)
        return EXIT_ERROR
    rep, code = validate(a.package, quiet=True, qms_index=a.qms_index, custody_env=a.custody_env,
                         expect_hash=a.expect_hash, gate_run=True)
    g = rep["use_gate"]
    if a.family:
        problem = use_gate.connection_problem(a.package, a.family, a.hosting)
        if problem:
            g = {"status": use_gate.DO_NOT_USE, "text": use_gate.TEXT[use_gate.DO_NOT_USE], "warnings": g["warnings"],
                 "reasons": [{"gate": "UG-2", "kind": "violation", "message": problem}] + g["reasons"]}
    _print_gate(g)
    if code == EXIT_ERROR:
        return EXIT_ERROR
    return 0 if g["status"] == use_gate.OPEN else use_gate.EXIT_USE_GATE


def _run_fingerprint(a):
    """The canonical package hash, only when every file still matches the descriptor (exit 0); 2 when it does not."""
    from .hashing import canonical_hash
    if not os.path.isdir(a.package):
        _print(f"not a folder: {a.package}", file=sys.stderr)
        return EXIT_ERROR
    _load_checks()
    pkg = load(a.package)
    if pkg.descriptor is None:
        _print("datapackage.json is missing or cannot be read", file=sys.stderr)
        return EXIT_ERROR

    class Opts:
        expect_hash = None

    bad = [f.message for f in REGISTRY["P1-HASH-01"].func(pkg, Opts()) if f.severity == "E"]
    if bad:
        _print(f"no fingerprint: the files do not match datapackage.json ({bad[0]})", file=sys.stderr)
        return 2
    _print(canonical_hash(pkg.descriptor))
    return 0


def _run_qms_import(a):
    """lusmid qms-import: eQMS document-list export -> qms_index.csv (+ .meta.json). Exit 0 written, 1 problems
    in the export (nothing written), 3 usage error."""
    try:
        with open(a.export, "rb") as f:
            data = f.read()
    except OSError as e:
        _print(f"cannot read the export: {e}", file=sys.stderr)
        return EXIT_ERROR
    try:
        found = qms_import.detect(data, a.export, a.sheet, (a.header_row - 1) if a.header_row else None)
    except qms_import.ImportProblem as e:
        _print(str(e), file=sys.stderr)
        return 1
    if a.mapping:
        try:
            with open(a.mapping, encoding="utf-8") as f:
                prof = json.load(f)
        except (OSError, ValueError) as e:
            _print(f"cannot read the mapping file: {e}", file=sys.stderr)
            return EXIT_ERROR
    else:
        prof = qms_import.default_profile(columns=found["suggested"])
        prof["date_order"] = found["date_order_hint"]
    for k, v in (("system", a.system), ("sheet", a.sheet), ("date_order", a.date_order), ("utc_offset", a.utc_offset),
                 ("ref_id_template", a.ref_id_template)):
        if v:
            prof[k] = v
    if a.header_row:
        prof["header_row"] = a.header_row - 1
    for item in a.set:
        f, _, col = item.partition("=")
        if f not in qms_import.FIELDS:
            _print(f"--set: unknown field {f!r}; fields: {', '.join(qms_import.FIELDS)}", file=sys.stderr)
            return EXIT_ERROR
        if col:
            prof["columns"][f] = col
        else:
            prof["columns"].pop(f, None)
    for item in a.status:
        w, _, st = item.partition("=")
        prof.setdefault("status_words", {})[w] = st
    prof["skip_statuses"] = list(prof.get("skip_statuses") or []) + a.skip_status
    for item in a.pattern:
        f, _, rx = item.partition("=")
        prof.setdefault("patterns", {})[f] = rx
    if a.show or not prof.get("system"):
        _print(f"Header row {found['header_row']}" + (f", sheet {found['sheet']!r}" if found["sheet"] else "") +
               f"; columns: {', '.join(found['columns'])}")
        _print("Mapping (field -> export column):")
        for fld in qms_import.FIELDS:
            _print(f"  {fld:15} -> {prof['columns'].get(fld) or '(none)'}")
        if found["status_words"]:
            _print("Status words found: " + "; ".join(f"{w['word']} ({w['count']}) -> {w['maps_to']}" +
                                                   ("" if w["known"] else " UNKNOWN") for w in found["status_words"]))
        if found["needs_date_order"] and not prof.get("date_order"):
            _print("Dates such as 03/04/2026 appear: give --date-order dmy or mdy.")
        if not prof.get("system"):
            _print("Give --system (the ID of your eQMS, for example eqms:QMS-01) to write the index.",
                   file=None if a.show else sys.stderr)
            return 0 if a.show else EXIT_ERROR
        return 0
    res = qms_import.run(data, a.export, prof, a.exported_at or "", a.exported_by or "", a.interface_doc or "",
                         a.interface_version or "")
    for n in res["notes"]:
        _print(f"note: {n}")
    for w in res["warnings"]:
        _print(f"warning: {w}", file=sys.stderr)
    if not res["ok"]:
        _print(f"The export could not be converted ({len(res['errors'])} problem(s)); nothing was written:", file=sys.stderr)
        for e in res["errors"][:50]:
            _print(f"  - {e}", file=sys.stderr)
        if len(res["errors"]) > 50:
            _print(f"  ... and {len(res['errors']) - 50} more", file=sys.stderr)
        return 1
    meta_path = os.path.splitext(a.out)[0] + ".meta.json"
    outs = [a.out] + ([meta_path] if not res["meta_problems"] else []) + ([a.save_mapping] if a.save_mapping else [])
    clash = [p for p in outs if os.path.exists(p) and not a.force]
    if clash:
        _print(f"not replacing existing file(s) {', '.join(clash)}; use --force", file=sys.stderr)
        return EXIT_ERROR
    with open(a.out, "w", encoding="utf-8", newline="") as f:
        f.write(res["csv"])
    st = res["stats"]
    _print(f"wrote {a.out}: {st['rows_written']} documents ({', '.join(f'{k} {v}' for k, v in st['by_status'].items())})"
           + (f"; {st['rows_skipped_by_status']} left out by status" if st["rows_skipped_by_status"] else ""))
    if res["meta_problems"]:
        _print(f"{meta_path} was not written; for Level 2 and above it needs:", file=sys.stderr)
        for m in res["meta_problems"]:
            _print(f"  - {m}", file=sys.stderr)
    else:
        with open(meta_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(res["meta_json"])
        _print(f"wrote {meta_path}")
    if a.save_mapping:
        with open(a.save_mapping, "w", encoding="utf-8", newline="\n") as f:
            json.dump(prof, f, indent=2, ensure_ascii=False)
            f.write("\n")
        _print(f"wrote {a.save_mapping} (mapping sha256 {st['profile_sha256'][:16]}...)")
    _print(f"use it: lusmid validate <package> --qms-index {a.out}")
    return 0


def _run_diff(a):
    import json
    from . import versions
    for p in (a.old, a.new):
        if not os.path.isdir(p):
            _print(f"not a folder: {p}", file=sys.stderr)
            return EXIT_ERROR
    try:
        result = versions.diff(a.old, a.new)
    except NotImplementedError as e:
        _print(f"lusmid diff is not built yet: {e}", file=sys.stderr)
        return EXIT_ERROR
    except ValueError as e:
        _print(str(e), file=sys.stderr)
        return EXIT_ERROR
    _print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def main(argv=None):
    a = _parser().parse_args(argv)
    if getattr(a, "_tool", None) is not None:
        from .tools.base import run_cli
        return run_cli(a)
    if a.cmd == "validate":
        return _run_validate(a)
    if a.cmd == "fingerprint":
        return _run_fingerprint(a)
    if a.cmd == "init":
        from .init import init
        try:
            out, notes = init(a.source, a.out, a.name)
        except (ValueError, OSError) as e:  # P53-A11: a missing or unreadable source is a usage error (exit 3)
            _print(str(e), file=sys.stderr)
            return EXIT_ERROR
        _print(f"Draft package written to {out}")
        _print("Data files were copied unchanged. Notes from reading them:")
        for n in notes:
            _print(f"  - {n}")
        _print("A person now fills in datapackage.json (title, description, homepage, contributors, record_class,")
        _print("access, personal_data, licences, field descriptions, units) and every README.md section.")
        _print(f"See the full list:  lusmid validate {out} --no-report")
        _print(f"Then generate views: lusmid build {out}")
        return 0
    if a.cmd == "build":
        from .build import build
        from .croissant import BuildError
        try:
            h = build(a.package)
        except (BuildError, ValueError) as e:
            _print(str(e), file=sys.stderr)
            return EXIT_ERROR
        _print(f"built views; canonical hash {h}")
        _print("Every other file you add (provenance.json, quality.json, evidence/...) must be listed in "
               "datapackage.json resources with its lusmid:role; build then fills in its bytes and hash.")
        return 0
    if a.cmd == "gate":
        return _run_gate(a)
    if a.cmd == "diff":
        return _run_diff(a)
    if a.cmd == "seal":
        from .seal import SealError, seal_set
        try:
            res = seal_set(a.package, a.dev_out, a.test_out, code_ref=a.code_ref)
        except SealError as e:
            _print(str(e), file=sys.stderr)
            return EXIT_ERROR
        _print(f"development package {res['development']} (canonical hash {res['development_canonical_hash']})")
        _print(f"sealed test package {res['test']} (sealed hash {res['sealed_hash']}, {res['test_records']} test "
              f"records)")
        _print(f"both bound to split.json sha256 {res['split_json_sha256']}")
        for k, n in (res.get("withheld_from_development") or {}).items():
            _print(f"withheld from the development package: {k} ({n})")
        for w in res.get("warnings") or []:
            _print(f"warning: {w}", file=sys.stderr)
        _print("Keep the sealed test package in the controlled repository only (R6-43).")
        return 0
    if a.cmd == "qms-import":
        return _run_qms_import(a)
    if a.cmd == "version":
        from .report import dependency_versions
        _print(f"lusmid {__version__} (specification {SPEC_VERSION}, draft)")
        for name, ver in dependency_versions().items():
            _print(f"  {name} {ver}")
        return 0
    _parser().print_help()
    return EXIT_ERROR


def validate_main(argv=None):
    v = _Parser(prog="lusmid-validate")
    _add_validate_args(v)
    return _run_validate(v.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
