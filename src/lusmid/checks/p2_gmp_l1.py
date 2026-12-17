"""gmp-record items that apply from Level 1 (spec 4.3 L1-6): P2-REC-01, P2-PII-01, P2-PII-02.

They carry P2 identifiers but run at Level 1 for packages with record_class = gmp_record.
"""
import csv
import re

from .. import schemas, tables
from ..canonical import loads_ijson
from ..registry import Finding, NotRun, check
from .p1_tables import ID_NAME, Capped, _fields, _is_missing, _missing_values

# Only an explicit active status counts (spec issue 29; P14 review C10). Blank or unknown statuses fail.
QMS_ACTIVE = {"effective", "approved", "current", "active"}
QMS_COLUMNS = ("ref_id", "system", "document_id", "version", "status", "effective_from", "effective_to",
               "approved_at", "sha256", "bound_sha256")  # R13-10
GMP_ROLES = ("data", "fileset-index")


def _is_gmp(pkg):
    return (True, "") if pkg.record_class == "gmp_record" else (False, "record_class is not gmp_record")


def _gmp_tables(pkg):
    """Every data or file-set-index resource with a Table Schema, whether or not it says type: table (R6-05
    'each table'; P14 review C2)."""
    out = []
    for r in pkg.resources:
        if not isinstance(r, dict) or r.get("lusmid:role") not in GMP_ROLES:
            continue
        if r.get("type") != "table" and "schema" not in r:
            continue
        s = tables.table_schema(pkg, r)
        if s is not None:
            out.append((r, s))
    return out


def _refs(pkg):
    """({ref_id: pointer}, error) from evidence/refs.json (R5-13)."""
    if not pkg.exists("evidence/refs.json"):
        return {}, "evidence/refs.json not found; the scope-decision pointer is listed there from Level 1 (R5-13)"
    try:
        with open(pkg.path("evidence/refs.json"), encoding="utf-8") as f:
            d, ijson = loads_ijson(f.read())
    except (ValueError, UnicodeDecodeError) as e:
        return {}, f"evidence/refs.json is not valid JSON: {e}"
    if ijson:  # CC-05: the same I-JSON rules as level2.read_json, already at Level 1
        return {}, f"evidence/refs.json is not I-JSON (R5-01a): {'; '.join(ijson)}"
    errs = schemas.errors(schemas.REFS_IRI, d)
    if errs:
        return {}, "evidence/refs.json: " + "; ".join(f"{p}: {m}" for p, m in errs[:5])
    return {p["ref_id"]: p for p in d.get("refs", [])}, ""


def _norm(v):
    return str(v if v is not None else "").strip()


def _qms_index(opts):
    """(index, problem, missing_input). index is None when it cannot be used; missing_input is True when no
    index was given or the file cannot be opened (R15-05 not-run), False when the file is bad (a fail)."""
    path = getattr(opts, "qms_index", None)
    if not path:
        return None, "no QMS index given: run with --qms-index <site export qms_index.csv> (R13-10)", True
    try:
        with open(path, encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            header = [_norm(h) for h in (reader.fieldnames or [])]
            rows = list(reader)
    except OSError as e:
        return None, f"QMS index cannot be read: {e}", True
    except UnicodeDecodeError as e:
        return None, f"QMS index is not UTF-8 text: {e}", False
    except csv.Error as e:
        return None, f"QMS index is not valid CSV: {e}", False
    missing = [c for c in QMS_COLUMNS if c not in header]
    if missing:
        return None, f"QMS index lacks columns {missing} (R13-10)", False
    index, dups = {}, []
    for r in rows:
        r = {_norm(k): _norm(v) for k, v in r.items() if k is not None}
        rid = r.get("ref_id", "")
        if rid in index:
            dups.append(rid)
        index[rid] = r
    if dups:
        return None, f"QMS index lists ref_id {sorted(set(dups))} more than once; resolution would depend on row order", False
    return index, "", False


def _resolved(opts, ref_id, kind, status="resolved"):
    d = getattr(opts, "resolved_pointers", None)
    if d is None:
        d = {}
        try:
            opts.resolved_pointers = d
        except AttributeError:
            return
    if d.get(ref_id) == "mismatch":  # checked and wrong once: a later resolution of another copy does not undo it
        return
    d[ref_id] = status


# ---- P2-REC-01 ----------------------------------------------------------------------------------

@check("P2-REC-01", "gmp_record: record status, original medium and system of record per table; scope decision "
       "approval resolves in the QMS index", level=1, applies=_is_gmp)
def rec_01(pkg, opts):
    out = []
    refs, refs_err = _refs(pkg)
    for r, s in _gmp_tables(pkg):
        where = str(r.get("path"))
        status, medium = s.get("lusmid:recordStatus"), s.get("lusmid:originalMedium")
        if status not in ("original", "true_copy", "derived_extract"):
            out.append(Finding("E", "table declares no lusmid:recordStatus (R6-05)", where))
        if medium not in ("electronic", "paper", "hybrid"):
            out.append(Finding("E", "table declares no lusmid:originalMedium (R6-05b)", where))
        sor = s.get("lusmid:systemOfRecord")
        if not (isinstance(sor, dict) and sor.get("ref_id")):
            out.append(Finding("E", "table has no lusmid:systemOfRecord pointer (R6-05)", where))
        if status == "true_copy":
            tcp = s.get("lusmid:trueCopyProcedure")
            if not (isinstance(tcp, dict) and tcp.get("ref_id")):
                out.append(Finding("E", "true_copy without a lusmid:trueCopyProcedure pointer (R6-05)", where))
            elif not refs_err and tcp["ref_id"] not in refs:
                out.append(Finding("E", f"true-copy procedure pointer {tcp['ref_id']!r} is not listed in "
                                        f"evidence/refs.json (R6-05, R5-13)", where))
            else:
                kind = tcp.get("kind") or refs.get(tcp["ref_id"], {}).get("kind")
                if kind != "true_copy_procedure":
                    out.append(Finding("E", f"true-copy pointer is of kind {kind!r}, not true_copy_procedure (R6-05)",
                                       where))
        if medium in ("paper", "hybrid") and status != "derived_extract":
            out.append(Finding("E", f"original medium {medium} requires record status derived_extract (R6-05b)", where))
    gov = pkg.lusmid.get("governance") if isinstance(pkg.lusmid.get("governance"), dict) else {}
    sd = gov.get("gmp_scope_decision") if isinstance(gov.get("gmp_scope_decision"), dict) else None
    w = "datapackage.json lusmid.governance.gmp_scope_decision"
    if sd is None:
        out.append(Finding("E", "governance.gmp_scope_decision is missing (R6-10, from Level 1)", w))
        return out
    appr = sd.get("approval") if isinstance(sd.get("approval"), dict) else {}
    rid = appr.get("ref_id")
    if not rid:
        out.append(Finding("E", "gmp_scope_decision has no approval pointer (R6-10)", w))
        return out
    if refs_err:
        out.append(Finding("E", refs_err, "evidence/refs.json"))
        return out
    ptr = refs.get(rid)
    if ptr is None:
        out.append(Finding("E", f"approval pointer {rid!r} is not listed in evidence/refs.json (R5-13)", w))
        return out
    sha = _norm(appr.get("sha256") or ptr.get("sha256")).lower()
    if not sha:
        out.append(Finding("E", "approval pointer carries no sha256 of the QA scope decision (R6-10, R6-13 b)", w))
    elif appr.get("sha256") and ptr.get("sha256") and _norm(appr["sha256"]).lower() != _norm(ptr["sha256"]).lower():
        out.append(Finding("E", "sha256 in the descriptor differs from evidence/refs.json", w))
    if ptr.get("kind") != "approval":
        out.append(Finding("E", f"scope-decision pointer is of kind {ptr.get('kind')!r}, not approval", w))
    if not getattr(opts, "qms_index", None):
        # CC-40 (owner decision 11 Dec 2026; 4.4, R15-10a): without a QMS index the scope-decision pointer is
        # format-only and the check warns, so Level 1 stays reachable; --strict makes the warning block it. A Level 2
        # claim is still capped at 1 by R15-10a (P1-REF-01: the pointers are not resolved).
        out.append(Finding("W", f"scope-decision approval not resolved: no QMS index given (--qms-index); the "
                                f"pointer {rid!r} is reported format-only (R6-10, R13-10, R15-10a)", w))
        return out
    index, ierr, missing_input = _qms_index(opts)
    if index is None:
        if missing_input and not any(f.severity == "E" for f in out):
            raise NotRun(f"cannot resolve the scope-decision approval: {ierr}")
        out.append(Finding("E", f"cannot resolve the scope-decision approval: {ierr}", w))
        return out
    row = index.get(_norm(rid))
    if row is None:
        out.append(Finding("E", f"approval {rid!r} is not in the QMS index (R6-10, R13-10)", w))
        return out
    bad = False
    for k in ("system", "document_id", "version"):
        if _norm(row.get(k)) != _norm(ptr.get(k)):
            bad = True
            out.append(Finding("E", f"QMS index {k} {row.get(k)!r} differs from the pointer's {ptr.get(k)!r}", w))
    if sha and _norm(row.get("sha256")).lower() != sha:
        bad = True
        out.append(Finding("E", "QMS index sha256 differs from the pointer's sha256: the approved record is not the "
                                "one cited", w))
    st = _norm(row.get("status"))
    if st.lower() not in QMS_ACTIVE:
        bad = True
        out.append(Finding("E", f"QMS record status is {st!r}; only {sorted(QMS_ACTIVE)} count as in force", w))
    # owner decision 1b: found in the index with different details or hashes is a mismatch (P53-A12)
    _resolved(opts, rid, "approval", "mismatch" if bad else "resolved")
    return out


def pointer_report(pkg, opts):
    """R15-08 / R15-10: each pointer of the package with its status. A pointer is 'resolved' only when a check
    found it in the QMS index with a matching hash; 'mismatch' when it was found there but its details or hashes
    differ (owner decision 1b, 9 Dec 2026); well-formed but unchecked pointers are 'format-only'."""
    if pkg.descriptor is None:
        return []
    resolved = getattr(opts, "resolved_pointers", None) or {}
    found = {}

    def add(p, where):
        if isinstance(p, dict) and isinstance(p.get("ref_id"), str) and p["ref_id"]:
            e = found.setdefault(p["ref_id"], {"ref_id": p["ref_id"], "kind": p.get("kind"), "cited_at": []})
            e["kind"] = e["kind"] or p.get("kind")
            if where not in e["cited_at"]:
                e["cited_at"].append(where)

    refs, _ = _refs(pkg)
    for rid, p in refs.items():
        add(p, "evidence/refs.json")
    # P53-A12: every location that cites the pointer, as P1-REF-01 finds them (descriptor lusmid block, table
    # schemas, evidence JSON files such as provenance.json#transfer.audit_trail_ref)
    from .l2_pointers import pointer_uses
    try:
        uses = pointer_uses(pkg)
    except Exception:  # noqa: BLE001  (an unreadable file must not empty the pointer list; P1-REF-01 reports it)
        uses = []
    for rid, inline, where in uses:
        add(inline if isinstance(inline, dict) else {"ref_id": rid}, where)
    out = []
    for rid in sorted(found):
        e = found[rid]
        if e["kind"] is None:
            e["kind"] = refs.get(rid, {}).get("kind")
        if rid in resolved:
            e["status"] = resolved[rid]
        elif refs.get(rid, {}).get("attested") is True:  # CC-09: boolean `attested` only (no `attestation` alias)
            e["status"] = "attested, not resolvable offline"
        else:
            e["status"] = "format-only"
        out.append(e)
    return out


# ---- P2-PII-01 ----------------------------------------------------------------------------------

ACTOR_ROLES = ("actor", "reviewed_by", "approved_by")
# A column is an actor column when one of its name tokens is an actor word, or it is a "<verb>_by[_...]" name.
ACTOR_WORDS = {"actor", "analyst", "operator", "user", "username", "userid", "reviewer", "approver", "verifier",
               "checker", "signer", "tester", "performer", "recorder", "author", "technician", "inspector",
               "supervisor", "initials", "signatory"}
NOT_ACTOR_SUFFIX = re.compile(r"_(at|on|date|time|ts|timestamp|count|n|role|type|group|level|status)$", re.I)
EMAIL = re.compile(r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PERSON = re.compile(r"^[A-Z][a-z'’-]+(?:[ \t]+[A-Z][a-z'’-]+){1,2}$")
TITLED = re.compile(r"\b(Dr|Mr|Mrs|Ms|Prof)\.?[ \t]+[A-Z][a-z'’-]+")


def is_actor_name(name):
    n = str(name).strip().lower()
    if not n or NOT_ACTOR_SUFFIX.search(n):
        return False
    tokens = [t for t in re.split(r"[_\-\s.]+", n) if t]
    if any(t in ACTOR_WORDS for t in tokens):
        return True
    return "by" in tokens[1:]  # performed_by, verified_by_id, tested_by_user


def actor_fields(schema):
    amap = schema.get("lusmid:alcoaMap") if isinstance(schema.get("lusmid:alcoaMap"), dict) else {}
    names = {v for k, v in amap.items() if k in ACTOR_ROLES and isinstance(v, str)}
    for f in _fields(schema):
        n = str(f.get("name", ""))
        if f.get("type") != "boolean" and is_actor_name(n):  # e.g. reviewed_by_qa: true is a flag, not an actor
            names.add(n)
    return sorted(names)


@check("P2-PII-01", "gmp_record: actor values match actor_id_pattern; e-mail addresses and names are flagged",
       level=1, applies=_is_gmp)
def pii_01(pkg, opts):
    c = Capped()
    pat = pkg.lusmid.get("actor_id_pattern")
    try:
        rx = re.compile(pat) if isinstance(pat, str) and pat else None
    except re.error as e:
        return [Finding("E", f"lusmid.actor_id_pattern is not a valid regular expression: {e}", "datapackage.json")]
    if rx is None:
        return [Finding("E", "lusmid.actor_id_pattern is missing (R6-07)", "datapackage.json")]
    for r, s in _gmp_tables(pkg):
        t = tables.read(pkg, r)
        if t.error:
            continue
        where = str(r.get("path"))
        actors = set(actor_fields(s))
        for f in _fields(s):
            name = str(f.get("name", ""))
            col = t.column(name)
            if col is None:
                continue
            is_actor = name in actors
            if not is_actor and f.get("type") not in ("string", None):
                continue
            fw = f"{where}#{name}"
            mv = _missing_values(s, f)
            free = not is_actor and "lusmid:vocabulary" not in f and not ID_NAME.search(name)
            for i, raw in enumerate(col):
                if _is_missing(raw, mv):
                    continue
                val = raw if isinstance(raw, str) else str(raw)
                row = i + 2 if t.kind == "csv" else i + 1
                if is_actor:
                    if not rx.fullmatch(val):
                        c.add("E", f"row {row}: actor value {val!r} does not match actor_id_pattern (R6-07)", fw, "pat")
                    if EMAIL.search(val):
                        c.add("W", f"row {row}: actor value looks like an e-mail address (R13-07)", fw, "email")
                    elif PERSON.match(val):
                        c.add("W", f"row {row}: actor value looks like a personal name (R13-07)", fw, "name")
                elif free:
                    if EMAIL.search(val):
                        c.add("W", f"row {row}: free text holds an e-mail address (R13-07)", fw, "email")
                    if TITLED.search(val):
                        c.add("W", f"row {row}: free text seems to name a person ({TITLED.search(val).group(0)!r})",
                              fw, "name")
    return c.done()


# ---- P2-PII-02 ----------------------------------------------------------------------------------

PSEUDO = re.compile(r"pseudonym|redact", re.I)
# R13-06 per-record redaction_status values that mean the record was changed
REDACTED_VALUE = re.compile(r"^(redacted|partially[ _-]?redacted|pseudonymi[sz]ed|masked|anonymi[sz]ed)$", re.I)


def _pseudonymised_paths(pkg):
    """Paths generated by a pseudonymisation or redaction activity in provenance.json (spec issue 30)."""
    if not pkg.exists("provenance.json"):
        return set(), ""
    try:
        with open(pkg.path("provenance.json"), encoding="utf-8") as f:
            d, ijson = loads_ijson(f.read())
    except (ValueError, UnicodeDecodeError) as e:
        return set(), f"provenance.json is not valid JSON: {e}"
    if ijson:
        return set(), f"provenance.json is not I-JSON (R5-01a): {'; '.join(ijson)}"
    out = set()
    for a in d.get("activities") or [] if isinstance(d, dict) else []:
        if not isinstance(a, dict):
            continue
        label = " ".join(str(a.get(k, "")) for k in ("kind", "type", "activity_type", "id"))
        if PSEUDO.search(label):
            out.update(str(g.get("entity")) if isinstance(g, dict) else str(g) for g in a.get("generated") or [])
    return out, ""


def _redacted_rows(pkg, r, s):
    """Number of rows whose R13-06 redaction_status column says the record was redacted or pseudonymised."""
    if not any(str(f.get("name")) == "redaction_status" for f in _fields(s)):
        return 0
    t = tables.read(pkg, r)
    if t.error:
        return 0
    col = t.column("redaction_status") or []
    return sum(1 for v in col if isinstance(v, str) and REDACTED_VALUE.match(v.strip()))


@check("P2-PII-02", "gmp_record: pseudonymised or redacted tables are derived extracts (R6-05a)", level=1,
       applies=_is_gmp)
def pii_02(pkg, opts):
    out = []
    paths, err = _pseudonymised_paths(pkg)
    if err:
        out.append(Finding("E", err, "provenance.json"))
    pseudonymised_pkg = pkg.lusmid.get("personal_data") == "pseudonymised"
    for r, s in _gmp_tables(pkg):
        p = str(r.get("path"))
        status = s.get("lusmid:recordStatus")
        if status not in ("original", "true_copy"):
            continue
        n_red = _redacted_rows(pkg, r, s)
        if p in paths:
            out.append(Finding("E", f"provenance records pseudonymisation or redaction of this table, but it is declared "
                                    f"{status}; it must be derived_extract (R6-05a)", p))
        elif n_red:
            out.append(Finding("E", f"{n_red} rows have redaction_status redacted or pseudonymised (R13-06), but the "
                                    f"table is declared {status}; it must be derived_extract (R6-05a)", p))
        elif pseudonymised_pkg and actor_fields(s):
            out.append(Finding("E", f"the package is pseudonymised and this table has actor columns, but it is declared "
                                    f"{status}; it must be derived_extract (R6-05a)", p))
    return out
