"""Level 2 checks P1-REF-01, P1-REF-02, P1-REF-03, P1-SNAP-01, P2-ANC-01 (spec 4.5). Owner: P21.

Pointers (5.7, R5-13), their statuses (15.6, R15-10) and the R15-10a level cap; the QMS index export metadata
(13.4, R13-10a); SOP effective periods against activity start times; lakehouse anchors (5.10, R5-35, R5-36); the
external anchor of the package hash (5.12, R5-38). Decisions where the spec is silent: build/spec_issues_P21.md.

The QMS index is read and pointers are resolved only through lusmid.level2 (qms_index, resolve), which shares
the Stage 1 reader of P2-REC-01. Scoping by record class and access is in lusmid/scoping.py.
"""
import json
import os
import re

from .. import level2, tables
from ..registry import Finding, NotRun, check
from .l2_catalogue import credential_hits
from .p1_tables import Capped

# R15-10a: kinds that must be `resolved` for a gmp_record package at Level 2 and above
CAP_KINDS = ("approval", "validation_report", "audit_trail_export", "true_copy_procedure", "test_plan",
             "change_control")
ATTESTED = "attested, not resolvable offline"
# Keys in evidence JSON files whose string values (or lists of strings) are ref_ids (R5-13). `method_ref` in
# quality.json names a measurement method, not a QMS pointer.
REF_KEY = re.compile(r"^(ref|refs|[a-z0-9_]+_refs?)$")
NOT_POINTER_KEYS = {"method_ref"}
OFFSET = re.compile(r"(Z|[+-]\d{2}:\d{2})$", re.A)  # ASCII digits only (P53-A4)


def _note(opts, text):
    notes = getattr(opts, "level_notes", None)
    if notes is None:
        try:
            opts.level_notes = notes = []
        except AttributeError:
            return
    if text not in notes:
        notes.append(text)


def _cap(opts, level, text):
    """R15-10a: cap the confirmed level (lowest cap wins) and say why."""
    cur = getattr(opts, "level_cap", None)
    opts.level_cap = level if not isinstance(cur, int) else min(cur, level)
    _note(opts, text)


def _is_attested(p):
    return p.get("attested") is True  # CC-09: a boolean (refs.schema.json); the `attestation` alias is gone


def _actor_rx(pkg):
    pat = pkg.lusmid.get("actor_id_pattern")
    try:
        return re.compile(pat) if isinstance(pat, str) and pat else None
    except re.error:
        return None  # P2-PII-01 reports a bad pattern


# ---- where pointers are used (R5-13) -----------------------------------------------------------------------

def _walk_ref_dicts(obj, where, out):
    """Every dict carrying a ref_id (a pointer reference), anywhere inside obj."""
    if isinstance(obj, dict):
        if isinstance(obj.get("ref_id"), str):
            out.append((obj["ref_id"], obj, where))
        for k, v in obj.items():
            _walk_ref_dicts(v, f"{where}.{k}", out)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _walk_ref_dicts(v, f"{where}[{i}]", out)


def _walk_ref_keys(obj, where, out):
    """String values (or lists of strings) under keys named ref, refs, *_ref or *_refs."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            w = f"{where}.{k}" if where else str(k)
            if isinstance(k, str) and REF_KEY.match(k) and k not in NOT_POINTER_KEYS:
                if isinstance(v, str) and v.strip():
                    out.append((v.strip(), None, w))
                    continue
                if isinstance(v, list) and all(isinstance(x, str) for x in v):
                    out.extend((x.strip(), None, f"{w}[{i}]") for i, x in enumerate(v) if x.strip())
                    continue
            _walk_ref_keys(v, w, out)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _walk_ref_keys(v, f"{where}[{i}]", out)


def pointer_uses(pkg):
    """[(ref_id, inline pointer dict or None, where)] for every pointer reference in the descriptor's lusmid block,
    the table schemas and the listed evidence JSON files (refs.json itself and release_ref.json excepted)."""
    out = []
    _walk_ref_dicts(pkg.lusmid, "datapackage.json lusmid", out)
    scanned = {str(r.get("path", "")) for r in pkg.resources if r.get("lusmid:role") == "evidence"
               and str(r.get("path", "")).lower().endswith(".json") and r.get("path") != level2.REFS}
    done = set()
    for r in pkg.resources:
        s = r.get("schema")
        if isinstance(s, dict):
            _walk_ref_dicts(s, f"datapackage.json {r.get('name')}.schema", out)
        elif isinstance(s, str) and s not in scanned and s not in done:
            # CC-13 (5.7, R5-13): a Table Schema given by path is scanned like an inline one (once per file; an
            # evidence JSON file listed as a resource is scanned below)
            done.add(s)
            ts = tables.table_schema(pkg, r)
            if isinstance(ts, dict):
                _walk_ref_dicts(ts, s, out)
    for r in pkg.resources:
        rel = str(r.get("path", ""))
        if not rel.lower().endswith(".json") or rel == level2.REFS or r.get("lusmid:role") not in ("evidence",):
            continue
        data, _ = level2.read_json(pkg, rel)
        if data is None:
            continue
        found = []
        _walk_ref_keys(data, "", found)
        out.extend((rid, None, f"{rel}#{w}") for rid, _, w in found)
        dicts = []
        _walk_ref_dicts(data, rel, dicts)
        out.extend(dicts)
    return out


# ---- P1-REF-01 -----------------------------------------------------------------------------------------------

def pointer_statuses(pkg, opts, refs):
    """{ref_id: (status, problems)} for every pointer in refs.json (R15-10). Resolution through level2.resolve."""
    out = {}
    for rid, p in refs.items():
        st, probs = level2.resolve(opts, p)
        if st in ("resolved", "mismatch"):
            out[rid] = (st, [] if st == "resolved" else probs)
        else:
            out[rid] = (ATTESTED if _is_attested(p) else "format-only", probs)
    return out


@check("P1-REF-01", "Every pointer is listed in evidence/refs.json, well formed and reported as format-only, "
       "resolved, mismatch or attested; unresolved QMS evidence caps a gmp_record package at Level 1 (R15-10a)",
       level=2)
def ref_01(pkg, opts):
    c = Capped()
    gmp = pkg.record_class == "gmp_record"
    data, problems = level2.read_json(pkg, level2.REFS)
    if data is None:
        return [Finding("E", f"{problems[0]}: from Level 2 every pointer is listed there (R5-13)", level2.REFS)]
    for p in problems:
        c.add("E", f"malformed pointer index: {p} (5.7)", level2.REFS, "schema")
    refs, rp = level2.refs(pkg)
    for p in rp[len(problems):]:
        c.add("E", f"{p} (5.7: ref_id is unique within the package)", level2.REFS, "dup")
    rx = _actor_rx(pkg) if gmp else None
    for rid, p in sorted(refs.items()):
        w = f"{level2.REFS} {rid}"
        if gmp and p.get("kind") == "sop" and not p.get("effective_from"):
            c.add("E", f"sop pointer {rid!r} has no effective_from: required for sop pointers in gmp_record "
                       f"packages (5.7, P1-REF-03)", w, "eff")
        # owner decision 2 (9 Dec 2026, K3): an empty or absent effective_to means the SOP is in force at
        # retrieved_at; effective_from stays required and an effective_to before it fails (replaces P28C-10)
        ef, et = str(p.get("effective_from") or ""), str(p.get("effective_to") or "")
        if ef and et and et < ef:
            c.add("E", f"pointer {rid!r}: effective_to {et} is before effective_from {ef} (5.7)", w, "period")
        if isinstance(p.get("uri"), str):  # 5.7: uri never contains credentials; the schema also rejects user:pass@
            for kind in sorted({k for _, k in credential_hits(p["uri"], "uri")}):
                c.add("E", f"pointer {rid!r}: uri contains credentials ({kind}) (5.7)", w, "uri")
        why = level2.individual_id(pkg, p["attested_by"]) if gmp and isinstance(p.get("attested_by"), str) else None
        if why == "pattern" and rx is not None:
            c.add("E", f"pointer {rid!r}: attested_by {p['attested_by']!r} is not a pseudonymous user ID matching "
                       f"lusmid.actor_id_pattern (5.7)", w, "attest")
        elif why == "system":
            c.add("E", f"pointer {rid!r}: attested_by {p['attested_by']!r} is a system account the package declares "
                       f"(a provenance agent of kind system or a system actor), not an individual (5.7, owner "
                       f"decision 5)", w, "attest")
    for rid, inline, where in pointer_uses(pkg):
        p = refs.get(rid)
        if p is None:
            c.add("E", f"pointer {rid!r} is used but not listed in {level2.REFS} (R5-13)", where, "unlisted")
            continue
        if isinstance(inline, dict):
            for k in ("kind", "sha256", "bound_sha256", "system", "document_id", "version"):
                if inline.get(k) is not None and p.get(k) is not None and \
                        str(inline[k]).strip().lower() != str(p[k]).strip().lower():
                    c.add("E", f"pointer {rid!r}: {k} here differs from {level2.REFS} (R5-13)", where, "inline")
    # statuses (R15-10): resolve every listed pointer once; the report's pointer list reads the result
    stats = pointer_statuses(pkg, opts, refs)
    # owner decision 1b (9 Dec 2026): a pointer found in the QMS index whose details or hashes differ is
    # 'mismatch' (checked and wrong), not 'format-only' (could not check)
    for rid, (st, probs) in sorted(stats.items()):
        if st == "mismatch":
            c.add("W", f"pointer {rid!r} was checked against the QMS index and does not match: "
                       f"{'; '.join(probs[:3])} (R15-10, owner decision 1b)", f"{level2.REFS} {rid}", "mismatch")
    out = c.done()
    open_ = [(rid, refs[rid].get("kind"), st) for rid, (st, _) in sorted(stats.items()) if st != "resolved"]
    if open_:
        listed = "; ".join(f"{rid} ({k}, {st})" for rid, k, st in open_[:30])
        more = f"; {len(open_) - 30} more" if len(open_) > 30 else ""
        _note(opts, f"P1-REF-01: {len(open_)} of {len(stats)} pointers are not resolved (R15-10): {listed}{more}")
    if gmp and getattr(opts, "level", 2) >= 2:
        index, ierr, _ = level2.qms_index(opts)
        # with the site's index at hand, an SOP that is not in it is as good as no SOP (independent test, 17 Dec 2026)
        hard = [(rid, k, st) for rid, k, st in open_ if k in CAP_KINDS or k == "sop" and index is not None]
        if hard:
            why = f" ({ierr})" if index is None and ierr else ""
            _cap(opts, 1, f"Level 2 (QMS evidence not resolved): {len(hard)} pointers of kinds "
                          f"{', '.join(sorted({k for _, k, _ in hard}))} are not resolved{why}, so the confirmed "
                          f"level is capped at 1 (R15-10a): {', '.join(rid for rid, _, _ in hard[:30])}")
    return out


# ---- P1-REF-02 -----------------------------------------------------------------------------------------------

def _system_agents(pkg):
    """IDs that the package itself declares as system (not individual) actors (level2.system_ids, decision 5)."""
    return level2.system_ids(pkg)


@check("P1-REF-02", "The QMS index has a companion qms_index.meta.json: source system, exported_at, exported_by "
       "(individual ID) and an export_interface_ref pointer of kind validation_report (R13-10a)", level=2)
def ref_02(pkg, opts):
    index, ierr, missing = level2.qms_index(opts)
    if index is None:
        if missing:
            raise NotRun(f"cannot check the QMS index export: {ierr}")
        return [Finding("E", f"the QMS index cannot be used: {ierr}", "--qms-index")]
    mpath = level2.qms_index_meta_path(opts)
    meta, problems = level2.qms_index_meta(opts)
    where = "qms_index.meta_file" if mpath else "qms_index.meta.json"  # CC-02: no file name (R15-08a)
    if meta is None:
        return [Finding("E", f"{problems[0]}: the index must be an eQMS export with a companion metadata file "
                             f"(R13-10a)", where)]
    out = [Finding("E", f"{p} (R13-10a)", where) for p in problems]
    if not isinstance(meta, dict):
        return out
    by = meta.get("exported_by")
    if isinstance(by, str) and by:
        why = level2.individual_id(pkg, by)
        if why == "pattern":
            out.append(Finding("E", f"exported_by {by!r} does not match lusmid.actor_id_pattern: it must be an "
                                    f"individual's ID (R13-10a)", where))
        elif why == "system":
            out.append(Finding("E", f"exported_by {by!r} is a system account in this package; the export is made by "
                                    f"an individual (R13-10a)", where))
    eif = meta.get("export_interface_ref")
    if isinstance(eif, dict) and eif.get("kind") == "validation_report":
        st, probs = level2.resolve(opts, eif)
        if st != "resolved":
            _cap(opts, 1, f"Level 2 (QMS evidence not resolved): the QMS index export interface pointer "
                          f"{eif.get('ref_id')!r} (validation_report) is not resolved ({'; '.join(probs[:2])}), so "
                          f"the confirmed level is capped at 1 (R15-10a, R13-10a)")
    return out


# ---- P1-REF-03 -----------------------------------------------------------------------------------------------

ENDED = {"superseded", "obsolete"}


def _cited_sops(prov):
    for a in (prov.get("activities") or []) if isinstance(prov, dict) else []:
        if isinstance(a, dict) and isinstance(a.get("sop_refs"), list):
            for rid in a["sop_refs"]:
                if isinstance(rid, str) and rid:
                    yield a, rid


def _cited_docs(prov):
    """(activity, ref_id) for every other document an activity cites (P28): pointer ref_ids anywhere inside the
    activity under keys ref, refs, *_ref, *_refs (code.change_control_ref, used[].validated_state_ref ...) or in
    {ref_id} objects; sop_refs are left to _cited_sops."""
    for a in (prov.get("activities") or []) if isinstance(prov, dict) else []:
        if not isinstance(a, dict):
            continue
        sops = {r for r in a.get("sop_refs") or [] if isinstance(r, str)} if isinstance(a.get("sop_refs"), list) \
            else set()
        found = []
        _walk_ref_keys({k: v for k, v in a.items() if k != "sop_refs"}, "", found)
        _walk_ref_dicts(a, "", found)
        seen = set()
        for rid, _, _ in found:
            if rid and rid not in sops and rid not in seen:
                seen.add(rid)
                yield a, rid


def _has_sop_refs(pkg):
    prov, _ = level2.provenance(pkg)
    if prov is None:
        return True, ""  # the check reports the missing file
    if any(True for _ in _cited_sops(prov)) or any(True for _ in _cited_docs(prov)):
        return True, ""
    return False, "no activity cites an SOP or other document"


def _in_period(day, ef, et):
    return (not ef or day >= ef) and (not et or day <= et)


@check("P1-REF-03", "Each activity started while every SOP it cites was effective, and no document it cites "
       "(SOP, change control, validation report ...) was superseded or obsolete at that time", level=2,
       applies=_has_sop_refs)
def ref_03(pkg, opts):
    prov, problems = level2.provenance(pkg)
    if prov is None:
        return [Finding("E", f"{problems[0]}: activities and the SOPs they cite are recorded there (R9-01)",
                        level2.PROVENANCE)]
    refs, _ = level2.refs(pkg)
    out = []
    checks = []
    for a, rid in _cited_sops(prov):
        aid = a.get("id")
        w = f"{level2.PROVENANCE} {aid}"
        start = str(a.get("started_at") or "")
        if not start:
            out.append(Finding("E", f"activity {aid!r} cites SOP {rid!r} but has no started_at (R9-01)", w))
            continue
        p = refs.get(rid)
        if p is None:
            out.append(Finding("E", f"SOP pointer {rid!r} cited by activity {aid!r} is not listed in "
                                    f"{level2.REFS} (R5-13)", w))
            continue
        if p.get("kind") != "sop":
            out.append(Finding("E", f"activity {aid!r} cites {rid!r} as an SOP, but it is of kind "
                                    f"{p.get('kind')!r} (P1-REF-03)", w))
            continue
        day = start[:10]
        ef, et = str(p.get("effective_from") or "")[:10], str(p.get("effective_to") or "")[:10]
        if not ef:
            out.append(Finding("E", f"SOP pointer {rid!r} has no effective_from, so the start of activity {aid!r} "
                                    f"cannot be placed in its effective period (5.7, P1-REF-03)", w))
        elif not _in_period(day, ef, et):
            out.append(Finding("E", f"activity {aid!r} started {day}, outside the effective period {ef} to "
                                    f"{et or 'open'} of SOP {rid!r} version {p.get('version')!r} (P1-REF-03)", w))
        elif not et and str(p.get("retrieved_at") or "")[:10] and day > str(p.get("retrieved_at"))[:10]:
            # owner decision 2 (K3): an open end means "in force at retrieved_at"; a later start is not covered
            out.append(Finding("E", f"activity {aid!r} started {day}, after the pointer to SOP {rid!r} was retrieved "
                                    f"({str(p.get('retrieved_at'))[:10]}); an SOP with no effective_to is shown to be "
                                    f"in force only up to retrieved_at (5.7, owner decision 2)", w))
        checks.append((aid, rid, p, day, w))
    # other cited documents (P28): no cited document was superseded or obsolete when the activity started
    docs = []
    for a, rid in _cited_docs(prov):
        p = refs.get(rid)
        start = str(a.get("started_at") or "")
        if p is None or not start:  # an unlisted pointer is P1-REF-01's finding (R5-13); no start: reported above
            continue                # or by P1-PRV-01
        aid, day = a.get("id"), start[:10]
        w = f"{level2.PROVENANCE} {aid}"
        et = str(p.get("effective_to") or "")[:10]
        if et and day > et:
            out.append(Finding("E", f"activity {aid!r} started {day}, after effective_to {et} of the cited "
                                    f"{p.get('kind')} {rid!r} version {p.get('version')!r}: the cited version was "
                                    f"superseded or obsolete at that time (P1-REF-03)", w))
        docs.append((aid, rid, p, day, w))
    if not checks and not docs:
        return out
    index, ierr, missing = level2.qms_index(opts)
    if index is None:
        if missing and not out:
            raise NotRun(f"cannot look up the status of the cited documents: {ierr}")
        return out + [Finding("E", f"cannot look up the status of the cited documents: {ierr}", "--qms-index")]
    for aid, rid, p, day, w in docs:
        row = index.get(rid)
        if row is None:  # resolution is P1-REF-01's job (R15-10)
            continue
        st = str(row.get("status") or "").strip().lower()
        et = str(row.get("effective_to") or "")[:10]
        if st not in ENDED:
            continue
        if not et:
            out.append(Finding("E", f"{p.get('kind')} {rid!r} cited by activity {aid!r} is {st} in the QMS index "
                                    f"with no effective_to, so it cannot be shown to have been in force on {day} "
                                    f"(P1-REF-03)", w))
        elif day > et:
            out.append(Finding("E", f"{p.get('kind')} {rid!r} cited by activity {aid!r} was {st} (QMS index "
                                    f"effective_to {et}) when the activity started {day} (P1-REF-03)", w))
    said = set()  # problems of the index row itself are reported once per SOP, not once per citing activity
    for aid, rid, p, day, w in checks:
        row = index.get(rid)
        if row is None:
            if rid not in said:
                out.append(Finding("E", f"SOP {rid!r} cited by activity {aid!r} is not in the QMS index (R13-10, "
                                        f"P1-REF-03)", w))
            said.add(rid)
            continue
        for k in ("system", "document_id", "version"):
            if str(row.get(k, "")).strip() != str(p.get(k, "")).strip() and (rid, k) not in said:
                said.add((rid, k))
                out.append(Finding("E", f"SOP {rid!r}: QMS index {k} {row.get(k)!r} differs from the pointer's "
                                        f"{p.get(k)!r} (R13-10, P1-REF-03)", w))
        ef, et = str(row.get("effective_from") or "")[:10], str(row.get("effective_to") or "")[:10]
        st = str(row.get("status") or "").strip().lower()
        if not _in_period(day, ef, et):
            out.append(Finding("E", f"activity {aid!r} started {day}, outside the effective period {ef or 'open'} to "
                                    f"{et or 'open'} recorded in the QMS index for SOP {rid!r} (P1-REF-03)", w))
        elif st in ENDED and not et:
            out.append(Finding("E", f"SOP {rid!r} is {st} in the QMS index with no effective_to, so it cannot be "
                                    f"shown to have been in force on {day} (P1-REF-03)", w))
        elif st not in ENDED and st not in level2.ACTIVE:
            out.append(Finding("E", f"SOP {rid!r} has QMS status {row.get('status')!r}: it was not in force when "
                                    f"activity {aid!r} started (P1-REF-03)", w))
    return out


# ---- P1-SNAP-01 ----------------------------------------------------------------------------------------------

def _anchors(pkg):
    a = pkg.lusmid.get("lakehouse_anchors")
    return a if isinstance(a, list) else []


def _has_anchors(pkg):
    return (True, "") if _anchors(pkg) else (False, "no lusmid.lakehouse_anchors")


def _iceberg_resolves(pkg, uuid, snap):
    """(found_table, found_snapshot) from Iceberg table metadata files carried in the package."""
    table = False
    for rel in pkg.content_files:
        if not rel.endswith(".metadata.json"):
            continue
        try:
            with open(pkg.path(rel), encoding="utf-8") as f:
                m = json.load(f)
        except (OSError, ValueError, UnicodeDecodeError):
            continue
        if not isinstance(m, dict) or str(m.get("table-uuid", "")).lower() != uuid.lower():
            continue
        table = True
        ids = {str(s.get("snapshot-id")) for s in m.get("snapshots") or [] if isinstance(s, dict)}
        if snap in ids:
            return True, True
    return table, False


DELTA_COMMIT = re.compile(r"(^|/)_delta_log/(\d{20})\.json$")


def _delta_resolves(pkg, uuid, version):
    """(found_table, found_version) from Delta transaction-log commit files carried in the package."""
    logs = {}
    for rel in pkg.content_files:
        m = DELTA_COMMIT.search(rel)
        if m:
            logs.setdefault(rel[:m.start(2)], {})[int(m.group(2))] = rel
    try:
        want = int(version)
    except (TypeError, ValueError):
        return False, False
    for _, commits in logs.items():
        table_id = None
        for v in sorted(commits):
            if v > want:
                break
            try:
                with open(pkg.path(commits[v]), encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if not line:
                            continue
                        obj = json.loads(line)
                        md = obj.get("metaData") if isinstance(obj, dict) else None
                        if isinstance(md, dict) and md.get("id"):
                            table_id = str(md["id"])
            except (OSError, ValueError, UnicodeDecodeError):
                continue
        if table_id and table_id.lower() == uuid.lower():
            return True, want in commits
    return False, False


@check("P1-SNAP-01", "Lakehouse anchors resolve; any pushdown sampling is declared with method and fraction "
       "(R5-35, R5-36)", level=2, applies=_has_anchors)
def snap_01(pkg, opts):
    out = []
    names = level2.resource_by_name(pkg)
    seen = set()
    unresolvable = []
    sampling = []
    for i, a in enumerate(_anchors(pkg)):
        w = f"datapackage.json lusmid.lakehouse_anchors[{i}]"
        if not isinstance(a, dict):
            out.append(Finding("E", "anchor is not an object (R5-35)", w))
            continue
        res = a.get("resource")
        r = names.get(str(res)) if res else None
        if r is None:
            out.append(Finding("E", f"anchor names resource {res!r}, which is not a resource of the package (R5-35)",
                               w))
        elif r.get("lusmid:role") not in ("data", "fileset-index", "codelist"):
            out.append(Finding("E", f"anchor binds resource {res!r}, which is not a table (R5-35)", w))
        if res in seen:
            out.append(Finding("E", f"resource {res!r} has more than one lakehouse anchor (R5-35)", w))
        seen.add(res)
        fmt = a.get("format")
        if fmt not in ("iceberg", "delta"):
            out.append(Finding("E", f"anchor format {fmt!r} is not iceberg or delta (R5-35)", w))
        for k in ("table_uuid", "catalog", "retrieved_at"):
            if not (isinstance(a.get(k), str) and a[k].strip()):
                out.append(Finding("E", f"anchor has no {k} (R5-35)", w))
        if isinstance(a.get("catalog"), str):  # the one credential scanner of P1-ODCS-02 (P28)
            for kind in sorted({k for _, k in credential_hits(a["catalog"], "catalog")}):
                out.append(Finding("E", f"anchor catalog contains credentials ({kind}) (R5-35: no credentials)", w))
        if isinstance(a.get("retrieved_at"), str) and a["retrieved_at"] and not OFFSET.search(a["retrieved_at"]):
            out.append(Finding("E", "anchor retrieved_at has no UTC offset (R5-35: RFC 3339)", w))
        snap = a.get("snapshot_id") if fmt == "iceberg" else a.get("version")
        if fmt == "delta" and a.get("version") is None and a.get("snapshot_id") is not None:
            snap = a.get("snapshot_id")
        if fmt == "iceberg" and a.get("snapshot_id") is None and a.get("version") is not None:
            snap = a.get("version")
        if snap is None or str(snap).strip() == "":
            out.append(Finding("E", "anchor has neither snapshot_id nor version (R5-35)", w))
        smp = a.get("sampling")
        if smp is not None:
            frac = smp.get("fraction") if isinstance(smp, dict) else None
            if not (isinstance(smp, dict) and isinstance(smp.get("method"), str) and smp["method"].strip()):
                out.append(Finding("E", "pushdown sampling is declared without a method (R5-36)", w))
            if not (isinstance(frac, (int, float)) and not isinstance(frac, bool) and 0 < frac <= 1):
                out.append(Finding("E", f"pushdown sampling fraction {frac!r} is not a number in (0, 1] (R5-36)", w))
            if isinstance(smp, dict):
                sampling.append({"resource": res, "method": smp.get("method"), "fraction": frac})
        if any(f.where == w for f in out) or fmt not in ("iceberg", "delta"):
            continue
        uuid, snap = str(a["table_uuid"]), str(snap)
        table, found = (_iceberg_resolves if fmt == "iceberg" else _delta_resolves)(pkg, uuid, snap)
        if found:
            continue
        if table:
            out.append(Finding("E", f"anchor does not resolve: table {uuid} carried in the package has no "
                                    f"{'snapshot' if fmt == 'iceberg' else 'version'} {snap} (R5-35)", w))
        else:
            unresolvable.append(f"{res} ({fmt} {uuid} @ {snap})")
    if sampling:
        opts.sampling = sampling[0] if len(sampling) == 1 else {"per_anchor": sampling}
    elif not out and not unresolvable and getattr(opts, "sampling", None) is None:
        # local mode: every row of the package files is read by the value checks; nothing was sampled
        opts.sampling = {"method": "none", "fraction": 1.0}
    if unresolvable:
        msg = (f"lakehouse anchors cannot be resolved offline: no table metadata for {', '.join(unresolvable)} in "
               f"the package, and pushdown access is not available in this build (R5-36, R15-03)")
        if not out:
            raise NotRun(msg)
        _note(opts, f"P1-SNAP-01: {msg}")
    return out


# ---- P2-ANC-01 -----------------------------------------------------------------------------------------------

def _frozen(pkg):
    return (True, "") if pkg.lusmid.get("frozen") is True else (False, "the package is not frozen (live copy)")


def anchor_status(pkg, opts):
    """(status, detail): status 'anchored (resolved)', 'anchored (format-only)' or 'unanchored' (R5-38)."""
    ph = str(pkg.lusmid.get("package_hash") or "").strip().lower()
    ch = str(getattr(pkg, "canonical_hash", "") or "").strip().lower()
    ext = pkg.lusmid.get("external_anchor") if isinstance(pkg.lusmid.get("external_anchor"), dict) else None
    if pkg.record_class == "gmp_record":
        why = []
        if pkg.exists(level2.RELEASE_REF):
            rel, _ = level2.release_ref(pkg)
            p = rel.get("pointer") if isinstance(rel, dict) else None
            if not isinstance(p, dict):
                why.append("release_ref.json holds no pointer")
            elif p.get("kind") != "package_release":
                why.append(f"release_ref.json pointer is of kind {p.get('kind')!r}, not package_release")
            else:
                bound = str(p.get("bound_sha256") or "").strip().lower()
                if not bound or bound != ph or (ch and bound != ch):
                    why.append("the release pointer's bound_sha256 is not this package's hash")
                else:
                    st, probs = level2.resolve(opts, p, expect_kind="package_release")
                    if st == "resolved":
                        return "anchored (resolved)", f"release pointer {p.get('ref_id')} found in the QMS index"
                    if st == "mismatch":
                        why.append(f"release pointer {p.get('ref_id')} was checked against the QMS index and does "
                                   f"not match: {'; '.join(probs[:2])}")
                        return "unanchored", "; ".join(why)
                    return "anchored (format-only)", (f"release pointer {p.get('ref_id')} not resolved: "
                                                      f"{'; '.join(probs[:2])}")
        else:
            why.append("no release_ref.json")
        if ext and ext.get("kind") == "detached_signature":
            sp = ext.get("signature_path")
            if isinstance(sp, str) and sp and pkg.exists(sp):
                return "anchored (format-only)", f"detached signature {sp} present, not verified (open item E.3)"
            why.append(f"detached signature {sp!r} not found")
        return "unanchored", "; ".join(why)
    if ext:
        if ext.get("kind") == "doi_record" and isinstance(ext.get("doi"), str) and ext["doi"]:
            return "anchored (format-only)", (f"version-DOI record {ext['doi']}; not looked up (no network access, "
                                              f"R15-03)")
        if ext.get("kind") == "detached_signature":
            sp = ext.get("signature_path")
            if isinstance(sp, str) and sp and pkg.exists(sp):
                return "anchored (format-only)", f"detached signature {sp} present, not verified (open item E.3)"
            return "unanchored", f"detached signature {sp!r} not found"
        return "unanchored", "lusmid.external_anchor names no DOI or signature"
    return "unanchored", "no lusmid.external_anchor"


@check("P2-ANC-01", "Reports the external anchor of the package hash: anchored (resolved), anchored (format-only) "
       "or unanchored (R5-38)", level=2, applies=_frozen)
def anc_01(pkg, opts):
    status, detail = anchor_status(pkg, opts)
    try:
        opts.external_anchor = {"status": status, "detail": detail}
    except AttributeError:
        pass
    _note(opts, f"P2-ANC-01: external anchor of the package hash: {status} ({detail}) (R5-38)")
    if status != "unanchored":
        return []
    if pkg.record_class == "gmp_record":
        if getattr(opts, "verify_release", False):
            return [Finding("E", f"unanchored: {detail}; a frozen gmp_record package needs its package_hash cited "
                                 f"by a package_release pointer in release_ref.json (R5-38, R6-14)", level2.RELEASE_REF)]
        return [Finding("A", f"unanchored: {detail}; pre-release run, the release record is expected after QA "
                             f"release (R5-38, R6-14)", level2.RELEASE_REF)]
    if pkg.access == "public":
        how = "a public package is anchored by the file checksums in its version-DOI record"
    else:  # research, unknown or other classes that are not public (P28: no "public package" wording here)
        how = ("the package hash can be anchored by a version-DOI record or a detached signature "
               "(lusmid.external_anchor)")
    return [Finding("A", f"unanchored: {detail}; {how} (R5-38)", "datapackage.json lusmid.external_anchor")]
