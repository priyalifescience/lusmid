"""Level 2 checks P4-QC-01, P4-QC-02, P4-BAT-01 (spec 4.5). Owner: P24.

Use-case profile tables (6.11 qc-results, 6.12 batch-process). A table says which profile table it is with
`lusmid:profileTable` (qc_results, batch, time_series) and maps profile fields onto its columns with
`lusmid:profileMap` (build decision, spec_issues_P16 row 24; canonical names in build/STAGE2_DESIGN.md 5).
"Contain or map": a schema field of the canonical name, or a profileMap entry naming an existing field or a
{constant}. Decisions where the spec is silent: build/spec_issues_P24.md. Scoping (record class, profile) is in
lusmid/scoping.py.
"""
import re

from .. import level2
from ..registry import Finding, check
from .p1_tables import Capped, _fields, _is_missing, _missing_values

QC_FIELDS = ("sample_id", "batch_id", "test_method_id", "test_method_version", "specification_id",
             "specification_version", "limit_low", "limit_high", "result", "unit", "analyst", "instrument_id",
             "processing_method_version", "raw_data_ref", "oos_flag", "oot_flag", "result_status",
             "investigation_ref")  # R6-20
BATCH_FIELDS = ("batch_id", "product_id", "material_id", "site_id", "area_id", "line_or_unit_id", "equipment_id",
                "procedure_id", "procedure_version", "unit_procedure_id", "operation_id", "phase_id", "phase_start",
                "phase_end", "parameter_tag", "setpoint", "actual_value", "unit")  # R6-23
TS_FIELDS = ("tag_id", "timestamp", "value", "unit", "quality_flag")  # R6-24 long form
RESULT_STATUS = ("reportable", "invalidated", "under_investigation")  # R6-20
OFFSET = re.compile(r"(Z|[+-]\d{2}:\d{2})$", re.A)  # ASCII digits only (P53-A4); CC-15: Z, +hh:mm, -hh:mm (R6-23)
RETRIEVAL_MODE = re.compile(r"^(recorded|interpolated|aggregated:[a-z_]+:[A-Za-z0-9.]+)$")
INVALIDATION = re.compile(r"invalid", re.I)


def _profile_tables(pkg, kind):
    return [(r, s) for r, s in level2.data_tables(pkg, roles=("data",)) if s.get("lusmid:profileTable") == kind]


class Mapping:
    """Where each profile field of one table comes from: ('column', name), ('constant', value) or None."""

    def __init__(self, schema, extra=None):
        self.schema = schema
        self.names = {str(f.get("name")): f for f in _fields(schema)}
        pm = schema.get("lusmid:profileMap")
        self.pmap = pm if isinstance(pm, dict) else {}
        self.extra = extra or {}
        # (profile field, target) where the map names no existing column and no {constant}
        self.bad = [(k, v) for k, v in self.pmap.items()
                    if not ((isinstance(v, str) and v in self.names) or (isinstance(v, dict) and "constant" in v))]

    def source(self, fname):
        if fname in self.pmap:
            v = self.pmap[fname]
            if isinstance(v, str) and v in self.names:
                return ("column", v)
            if isinstance(v, dict) and "constant" in v:
                return ("constant", v["constant"])
            return None
        if fname in self.names:
            return ("column", fname)
        alt = self.extra.get(fname)
        if isinstance(alt, str) and alt in self.names:
            return ("column", alt)
        return None

    def field(self, fname):
        s = self.source(fname)
        return self.names.get(s[1]) if s and s[0] == "column" else None


def _missing(m, wanted):
    return [f for f in wanted if m.source(f) is None]


def _values(pkg, r, s, m, fname):
    """[(row number, raw value or None for missing)] of a profile field mapped to a column; constants repeat.
    None when the field is not mapped or the table cannot be read."""
    src = m.source(fname)
    if src is None:
        return None
    t = level2.rows(pkg, r)
    if t.error:
        return None
    if src[0] == "constant":
        v = src[1]
        return [(i + 2 if t.kind == "csv" else i + 1, None if v in (None, "") else str(v)) for i in range(len(t.rows))]
    col = t.column(src[1])
    if col is None:
        return None
    mv = _missing_values(s, m.names[src[1]])
    return [(i + 2 if t.kind == "csv" else i + 1, None if _is_missing(v, mv) else (v if isinstance(v, str) else str(v)))
            for i, v in enumerate(col)]


def _qc_mapping(s):
    amap = s.get("lusmid:alcoaMap") if isinstance(s.get("lusmid:alcoaMap"), dict) else {}
    return Mapping(s, extra={"analyst": amap.get("actor")})  # analyst may come from the ALCOA+ actor role


def _has_qc(pkg):
    return (True, "") if _profile_tables(pkg, "qc_results") else (
        False, "no table declares lusmid:profileTable qc_results (P4-QC-02 reports that)")


# ---- P4-QC-01 ----------------------------------------------------------------------------------------------

ID_PREFIX = re.compile(r"^\D*")


def _record_ids(pkg, r, s):
    """Values of a table's record-ID column (alcoaMap record_id, else a single-column primaryKey), or []."""
    amap = s.get("lusmid:alcoaMap") if isinstance(s.get("lusmid:alcoaMap"), dict) else {}
    col = amap.get("record_id") if isinstance(amap.get("record_id"), str) else None
    pk = s.get("primaryKey")
    if col is None and (isinstance(pk, str) or (isinstance(pk, list) and len(pk) == 1)):
        col = pk if isinstance(pk, str) else pk[0]
    t = level2.rows(pkg, r)
    vals = t.column(col) if col and not t.error else None
    return [str(v).strip() for v in vals or [] if v is not None and str(v).strip()]


def _qc_record_test(pkg):
    """A test exclusion row -> bool: does its record belong to a QC results table (P28)? The `table` column (owner
    decision 4a, 9 Dec 2026, H3; `resource` is also read) decides when filled; else a record ID
    found in a table decides; else the ID's leading non-digit prefix (QCR- in QCR-0007) must be a prefix of the QC
    tables' record IDs and of no other data table's. Undecidable rows are not read (no false alarm)."""
    qc, other = {}, {}
    names = set()
    for r, s in level2.data_tables(pkg, roles=("data",)):
        is_qc = s.get("lusmid:profileTable") == "qc_results"
        if is_qc:
            names |= {str(r.get("name")), str(r.get("path"))}
        bucket = qc if is_qc else other
        for v in _record_ids(pkg, r, s):
            bucket.setdefault("ids", set()).add(v)
            bucket.setdefault("prefixes", set()).add(ID_PREFIX.match(v).group())

    def test(e):
        t = str(e.get("table") or e.get("resource") or "").strip()
        if t:
            return t in names
        rid = str(e.get("record_id") or "").strip()
        if rid in qc.get("ids", ()):
            return True
        if rid in other.get("ids", ()):
            return False
        pre = ID_PREFIX.match(rid).group()
        return bool(pre) and pre in qc.get("prefixes", ()) and pre not in other.get("prefixes", ())
    return test


@check("P4-QC-01", "qc-results: invalidated results are present (not deleted) and carry an investigation pointer "
       "(R6-21)", level=2, applies=_has_qc)
def qc_01(pkg, opts):
    c = Capped()
    refs, _ = level2.refs(pkg)
    for r, s in _profile_tables(pkg, "qc_results"):
        where = str(r.get("path"))
        m = _qc_mapping(s)
        status = _values(pkg, r, s, m, "result_status")
        if status is None:
            t = level2.rows(pkg, r)
            msg = (f"table cannot be read: {t.error}" if t.error else
                   "result_status is not present or mapped, so invalidated results cannot be identified")
            c.add("E", f"{msg} (R6-20, R6-21)", where, "status")
            continue
        inv = _values(pkg, r, s, m, "investigation_ref")
        inv_by_row = dict(inv) if inv is not None else {}
        for row, v in status:
            if (v or "").strip() != "invalidated":
                continue
            if not (inv_by_row.get(row) or "").strip():
                c.add("E", f"row {row}: invalidated result has no investigation pointer (investigation_ref) (R6-21)",
                      where, "noref")
        # R5-13 (P28): an investigation pointer on any row, whatever its result_status, is listed in refs.json
        for row, v in inv or []:
            ref = (v or "").strip()
            if ref and ref not in refs:
                st = (dict(status).get(row) or "").strip()
                c.add("E", f"row {row}: investigation pointer {ref!r} ({st or 'no'} result) is not listed in "
                           f"{level2.REFS} (R5-13, R6-21)", where, "unlisted")
    # "not deleted": a package-scope exclusion removes the record from the package; invalidated results stay (R6-21).
    # Only exclusion rows whose record belongs to a QC results table are read (P28): see _qc_record.
    rows, _ = level2.exclusions(pkg)
    qc_record = _qc_record_test(pkg)
    for i, e in enumerate(rows or []):
        if str(e.get("exclusion_scope", "")).strip() != "package" or not qc_record(e):
            continue
        text = f"{e.get('reason_code', '')} {e.get('justification', '')}"
        if INVALIDATION.search(text):
            c.add("E", f"exclusions.csv row {i + 2}: record {e.get('record_id')!r} was removed from the package as "
                       f"invalidated; invalidated results stay in the dataset with an investigation pointer (R6-21)",
                  level2.EXCLUSIONS, "deleted")
    return c.done()


# ---- P4-QC-02 ----------------------------------------------------------------------------------------------

@check("P4-QC-02", "qc-results: the R6-20 fields are present or mapped, including OOS and OOT flags and "
       "processing_method_version", level=2)
def qc_02(pkg, opts):
    tabs = _profile_tables(pkg, "qc_results")
    if not tabs:
        return [Finding("E", "the package declares the qc-results profile, but no table declares "
                             "lusmid:profileTable qc_results (R6-20)", "datapackage.json")]
    c = Capped()
    for r, s in tabs:
        where = str(r.get("path"))
        m = _qc_mapping(s)
        for f in _missing(m, QC_FIELDS):
            c.add("E", f"QC results table neither contains nor maps {f} (R6-20)", where, f"missing-{f}")
        for f, target in m.bad:
            c.add("E", f"lusmid:profileMap maps {f} to {target!r}, which is not a field of the table (R6-20)",
                  where, f"badmap-{f}")
        status = _values(pkg, r, s, m, "result_status")
        inv = _values(pkg, r, s, m, "investigation_ref")
        inv_by_row = dict(inv) if inv is not None else {}
        for row, v in status or []:
            if v is None or v.strip() not in RESULT_STATUS:
                c.add("E", f"row {row}: result_status {v!r} is not one of {', '.join(RESULT_STATUS)} (R6-20)",
                      where, "status")
            elif v.strip() != "reportable" and inv is not None and not (inv_by_row.get(row) or "").strip():
                c.add("E", f"row {row}: result_status {v.strip()} without investigation_ref (R6-20)", where, "inv")
        pmv = _values(pkg, r, s, m, "processing_method_version")
        for row, v in pmv or []:
            if v is None or not v.strip():
                c.add("W", f"row {row}: no processing_method_version for this result (R6-22)", where, "pmv")
    return c.done()


# ---- P4-BAT-01 ---------------------------------------------------------------------------------------------

def _offset_findings(c, pkg, r, s, m, fname, where, rule):
    for row, v in _values(pkg, r, s, m, fname) or []:
        if v is not None and not OFFSET.search(v.strip()):
            c.add("E", f"row {row}: {fname} {v!r} has no UTC offset ({rule})", where, f"offset-{fname}")


def _activities(pkg):
    prov, _ = level2.provenance(pkg)
    acts = prov.get("activities") if isinstance(prov, dict) else None
    return {a.get("id"): a for a in acts or [] if isinstance(a, dict) and a.get("id")}


def _time_series(c, pkg, r, s, acts):
    where = str(r.get("path"))
    m = Mapping(s)
    for f in _missing(m, TS_FIELDS):
        c.add("E", f"time-series table neither contains nor maps {f}: time series are stored in long form (tag_id, "
                   f"timestamp, value, unit, quality flag) (R6-24)", where, f"missing-{f}")
    for f, target in m.bad:
        c.add("E", f"lusmid:profileMap maps {f} to {target!r}, which is not a field of the table (R6-24)", where,
              f"badmap-{f}")
    _offset_findings(c, pkg, r, s, m, "timestamp", where, "R6-24")
    ts = s.get("lusmid:timeSeries") if isinstance(s.get("lusmid:timeSeries"), dict) else {}

    def given(k):
        v = ts.get(k)
        return isinstance(v, str) and bool(v.strip())
    if not ts:
        c.add("E", "time-series table has no lusmid:timeSeries declaration (sampling interval, compression or "
                   "deadband, interpolation, time zone, historian ID) (R6-24)", where, "ts")
    else:
        for k, label in (("sampling_interval", "sampling interval"), ("interpolation", "interpolation method"),
                         ("time_zone", "time zone"), ("historian_id", "historian ID")):
            if not given(k):
                c.add("E", f"lusmid:timeSeries does not declare the {label} ({k}) (R6-24)", where, f"ts-{k}")
        if not (given("compression") or given("deadband")):
            c.add("E", "lusmid:timeSeries declares neither compression nor deadband settings (R6-24)", where,
                  "ts-compression")
    # retrieval modes (R6-24): table level, per value field, or per row (value_kind)
    table_mode = s.get("lusmid:retrievalMode")
    value_field = m.field("value")
    vk = m.names.get("value_kind")
    field_modes = {str(f.get("name")): f.get("lusmid:retrievalMode") for f in _fields(s)
                   if f.get("lusmid:retrievalMode") is not None}
    for name, mode in [("table", table_mode)] + sorted(field_modes.items()):
        if mode is not None and not (isinstance(mode, str) and RETRIEVAL_MODE.match(mode)):
            c.add("E", f"lusmid:retrievalMode {mode!r} ({name}) is not recorded, interpolated or "
                       f"aggregated:<function>:<interval> (R6-24)", where, "mode")
    vmode = field_modes.get(str(value_field.get("name"))) if value_field else None
    vmode = vmode if vmode is not None else table_mode
    row_modes = []
    if vk is not None:
        for row, v in _values(pkg, r, s, m, "value_kind") or []:
            if v is None or not RETRIEVAL_MODE.match(v.strip()):
                c.add("E", f"row {row}: value_kind {v!r} is not a retrieval mode (R6-24)", where, "vk")
            else:
                row_modes.append(v.strip())
    if table_mode is None and vmode is None and vk is None:
        c.add("E", "time-series table declares no lusmid:retrievalMode (recorded, interpolated or "
                   "aggregated:<function>:<interval>) (R6-24)", where, "nomode")
    declared = {x for x in [table_mode] + list(field_modes.values()) if isinstance(x, str)}
    if len(declared) > 1 and vk is None:
        c.add("E", f"the table mixes retrieval modes ({', '.join(sorted(declared))}) but has no per-row value_kind "
                   f"column (R6-24)", where, "mixed")
    modes = set(row_modes) | ({vmode} if isinstance(vmode, str) else set())
    if value_field is not None and any(md != "recorded" for md in modes):
        vname = str(value_field.get("name"))
        origin = value_field.get("lusmid:origin")
        if origin == "raw":
            c.add("E", f"field {vname} holds values retrieved as {', '.join(sorted(x for x in modes if x != 'recorded'))}"
                       f" but carries lusmid:origin raw; only recorded values may be raw (R6-24)", where, "raw")
        elif origin == "derived":
            aid = value_field.get("lusmid:derivedBy")
            a = acts.get(aid)
            if a is None:
                c.add("E", f"field {vname} is derived by {aid!r}, which is not an activity in provenance.json; the "
                           f"retrieval call is recorded as a provenance activity (R6-24)", where, "act")
            elif not a.get("parameters"):
                c.add("E", f"retrieval activity {aid!r} records no parameters of the retrieval call (R6-24)", where,
                      "params")


@check("P4-BAT-01", "batch-process: required batch fields present; time series declare sampling, compression or "
       "deadband, time zone and lusmid:retrievalMode; only recorded values are raw; mixed modes have value_kind "
       "(R6-23, R6-24)", level=2)
def bat_01(pkg, opts):
    batch = _profile_tables(pkg, "batch")
    if not batch:
        return [Finding("E", "the package declares the batch-process profile, but no table declares "
                             "lusmid:profileTable batch (R6-23)", "datapackage.json")]
    c = Capped()
    for r, s in batch:
        where = str(r.get("path"))
        m = Mapping(s)
        for f in _missing(m, BATCH_FIELDS):
            c.add("E", f"batch table neither contains nor maps {f} (R6-23)", where, f"missing-{f}")
        for f, target in m.bad:
            c.add("E", f"lusmid:profileMap maps {f} to {target!r}, which is not a field of the table (R6-23)",
                  where, f"badmap-{f}")
        for f in ("phase_start", "phase_end"):
            _offset_findings(c, pkg, r, s, m, f, where, "R6-23: phase start and end with offset")
    acts = _activities(pkg)
    for r, s in _profile_tables(pkg, "time_series"):
        _time_series(c, pkg, r, s, acts)
    return c.done()
