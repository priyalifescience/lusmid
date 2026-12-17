"""Level 3 checks P3-SYN-01, P3-SYN-02, P3-SYN-03, P3-PRE-01, P3-COV-01 (Stage 3, P35). See build/STAGE3_DESIGN.md.

Spec: clause 4.6 rows, R6-34 and R6-34a (6.13.7), R6-35 (6.13.8), R6-30 (6.13.4), R6-40 (6.13.12), R5-13.
Decisions where the spec is silent: build/spec_issues_P35.md. In short:
- A record is synthetic when its `is_synthetic` cell is true; a label is synthetic when the labels.json entry's
  `synthetic_field` cell is true. The provenance activities "that generated the record's table" are the activities
  on the table's lineage (l2_provenance._lineage), so a simulator activity followed by a derivation counts (P35-1).
- P3-SYN-01 also fails synthetic content whose lineage records no generator at all (R6-34, P35-2).
- P3-PRE-01 also requires the R6-35 rationale (the shared schema leaves it optional for R13-06, P35-5).
- P3-COV-01 recounts from splits.csv and the split tables; the splits that must be reported depend on the dataset
  role (P35-7).
P40 fixes (build/spec_issues_P40_A.md): P3-PRE-01 requires each step's activity on the lineage of its tables and
fails unreadable acceptance-test times; P3-COV-01 fails empty subgroup cells; P3-SYN-01 places splits.csv rows that
name no table by record id; wrong JSON types never crash a check.
"""
from .. import level2, level3
from ..registry import Finding, NotApplicable, NotRun, check
from .l2_provenance import _activities, _code_versions, _lineage, _outputs, _same_version
from .l3_use import acceptance_time_findings, listed, split_tables, unlisted_finding

FLAG = "is_synthetic"
TRUE_VALUES = ("true", "True", "TRUE", "1")
FALSE_VALUES = ("false", "False", "FALSE", "0")
SYN_SUFFIX = "_synthetic"
LIMIT = 5


# ---- shared helpers ---------------------------------------------------------------------------------------

def _field(schema, name):
    for f in level3.as_list(schema.get("fields")):
        if isinstance(f, dict) and f.get("name") == name:
            return f
    return None


def _bool(v, field=None):
    """True / False for a boolean cell (Table Schema trueValues / falseValues honoured), None when empty or not
    a boolean."""
    if isinstance(v, bool):
        return v
    if v is None:
        return None
    s = str(v).strip()
    tv = (field or {}).get("trueValues") if isinstance((field or {}).get("trueValues"), list) else TRUE_VALUES
    fv = (field or {}).get("falseValues") if isinstance((field or {}).get("falseValues"), list) else FALSE_VALUES
    if s in tv:
        return True
    if s in fv:
        return False
    return None


def _cell(v):
    """A cell as text for counting (booleans as true/false, None as '')."""
    if isinstance(v, bool):
        return "true" if v else "false"
    return "" if v is None else str(v).strip()


def _records(pkg, resource, schema):
    """(list of (record_id, {column: value}) in file order, error text)."""
    t = level2.rows(pkg, resource)
    if t.error:
        return [], t.error
    key = level3.record_key_field(schema)
    if key not in t.header:
        return [], f"has no record-ID column {key!r} (R6-27)"
    ki = t.header.index(key)
    out = []
    for row in t.rows:
        d = {h: (row[i] if i < len(row) else None) for i, h in enumerate(t.header)}
        out.append((_cell(row[ki] if ki < len(row) else None), d))
    return out, ""


def _where(r):
    return str(r.get("path") or r.get("name"))


def _sample(ids):
    ids = list(ids)
    more = f" and {len(ids) - LIMIT} more" if len(ids) > LIMIT else ""
    return ", ".join(ids[:LIMIT]) + more


def _label_synthetic_fields(pkg):
    """{table: [column]} of labels.json `synthetic_field` entries (P31-10)."""
    lab, _ = level3.labels(pkg)
    out = {}
    for e in level3.as_list(lab.get("labels") if isinstance(lab, dict) else None):
        sf = e.get("synthetic_field") if isinstance(e, dict) else None
        if isinstance(sf, str) and "." in sf:
            t, c = sf.split(".", 1)
            out.setdefault(t, []).append(c)
    return out


def _splits_or_finding(pkg, rule):
    rows, _, probs = level3.splits_rows(pkg)
    if rows is None:
        return [Finding("E", f"{probs[0] if probs else level3.SPLITS + ' not found'}; the split of each record is "
                             f"unknown ({rule})", level3.SPLITS)]
    return []


# ---- P3-SYN-01 --------------------------------------------------------------------------------------------

def _synthetic_activities(pkg, path):
    """Activities on the lineage of `path` that carry a `synthetic` block (R6-34, P31-13)."""
    prov, _ = level2.provenance(pkg)
    acts = _activities(prov)
    outs = _outputs(pkg, acts)
    return [acts[i] for i in sorted(_lineage(acts, outs, path)) if isinstance(acts[i].get("synthetic"), dict)]


@check("P3-SYN-01", "A synthetic record or label in the test split needs a justification pointer; synthetic records "
       "in train and tune are reported (R6-34)", level=3)
def syn_01(pkg, opts):
    out = _splits_or_finding(pkg, "R6-34")
    if out and level3.dataset_role(pkg) != "monitoring":
        return out
    out = []  # a monitoring package holds baseline data only and need not split it (R4-18, P35-3)
    so = level3.split_of(pkg)
    label_cols = _label_synthetic_fields(pkg)
    reported = {"train": 0, "tune": 0}
    for r, s in split_tables(pkg):
        name, where = str(r.get("name")), _where(r)
        flag_f = _field(s, FLAG)
        recs, err = _records(pkg, r, s)
        if err:
            out.append(Finding("E", f"table {name!r} {err}; synthetic records cannot be found (R6-34)", where))
            continue
        cols = [(c, _field(s, c)) for c in label_cols.get(name, [])]
        syn = {}  # split -> [record ids]
        for rid, d in recs:
            is_syn = flag_f is not None and _bool(d.get(FLAG), flag_f) is True
            is_syn = is_syn or any(_bool(d.get(c), f) is True for c, f in cols)
            if is_syn:
                syn.setdefault(level3.split_lookup(so, name, rid) or "", []).append(rid)
        if not syn:
            continue
        for sp in reported:
            reported[sp] += len(syn.get(sp, []))
        acts = _synthetic_activities(pkg, str(r.get("path")))
        if not acts:
            out.append(Finding("E", f"table {name!r} holds synthetic records or labels, but no provenance activity on "
                                    "its lineage records the generator and a justification pointer (`synthetic`) "
                                    "(R6-34)", where))
            continue
        just = []
        for a in acts:
            jr = a["synthetic"].get("justification_ref")
            if isinstance(jr, str) and jr.strip():
                if listed(pkg, jr):
                    just.append(jr)
                else:
                    out.append(unlisted_finding(f"provenance activity {a.get('id')!r} synthetic.justification_ref",
                                                jr, level2.PROVENANCE))
        test = syn.get("test", [])
        if test and not just:
            out.append(Finding("E", f"{len(test)} synthetic records or labels of table {name!r} are in the test split "
                                    f"({_sample(test)}) with no listed justification pointer in provenance "
                                    "(R6-34)", where))
    for sp, n in reported.items():
        if n:
            out.append(Finding("A", f"{n} synthetic records or labels in the {sp} split (reported, R6-34)",
                               level3.SPLITS))
    return out


# ---- P3-SYN-02 --------------------------------------------------------------------------------------------

def _gmp_only(pkg):
    if pkg.record_class == "gmp_record":
        return True, ""
    return False, f"record_class is {pkg.record_class!r}; R6-34a covers the data tables of a gmp_record package"


@check("P3-SYN-02", "No gmp_record data table outside a _synthetic resource has a row with is_synthetic = true "
       "(R6-34a)", level=3, applies=_gmp_only)
def syn_02(pkg, opts):
    if pkg.lusmid.get("synthetic_example") is True:
        raise NotApplicable("declared fictional example (lusmid.synthetic_example = true): R6-34a exempts it")
    out = []
    for r, s in level2.data_tables(pkg):
        name, where = str(r.get("name")), _where(r)
        f = _field(s, FLAG)
        recs, err = _records(pkg, r, s)
        t = level2.rows(pkg, r)
        if t.error:
            out.append(Finding("E", f"table {name!r} cannot be read ({t.error}); R6-34a cannot be shown (R6-34a)",
                               where))
            continue
        col = t.column(FLAG)
        flags = [_bool(v, f) for v in col] if col is not None else None
        ids = [rid for rid, _ in recs] if not err else [str(i + 1) for i in range(len(t.rows))]
        if name.endswith(SYN_SUFFIX):
            if r.get("lusmid:synthetic") is not True:
                out.append(Finding("E", f"synthetic resource {name!r} does not declare lusmid:synthetic = true "
                                        "(R6-34a)", where))
            if flags is None:
                out.append(Finding("E", f"synthetic resource {name!r} has no {FLAG} column, so it cannot be shown "
                                        "that every row is synthetic (R6-34a)", where))
            else:
                bad = [i for i, v in zip(ids, flags) if v is not True]
                if bad:
                    out.append(Finding("E", f"{len(bad)} rows of synthetic resource {name!r} do not have {FLAG} = "
                                            f"true ({_sample(bad)}) (R6-34a)", where))
        elif flags is not None:
            bad = [i for i, v in zip(ids, flags) if v is True]
            if bad:
                out.append(Finding("E", f"{len(bad)} rows with {FLAG} = true in GMP table {name!r} "
                                        f"({_sample(bad)}): synthetic records go in a separate resource whose name "
                                        f"ends {SYN_SUFFIX!r} (R6-34a)", where))
    return out


# ---- P3-SYN-03 --------------------------------------------------------------------------------------------

@check("P3-SYN-03", "is_synthetic (boolean) is present in every data table and set on every record (R6-34)",
       level=3)
def syn_03(pkg, opts):
    out = []
    label_cols = _label_synthetic_fields(pkg)
    tables = level2.data_tables(pkg)
    names = {str(r.get("name")) for r, _ in tables}
    for r, s in tables:
        name, where = str(r.get("name")), _where(r)
        for col in [FLAG] + label_cols.get(name, []):
            what = "" if col == FLAG else " (labels.json synthetic_field)"
            f = _field(s, col)
            if f is None:
                out.append(Finding("E", f"table {name!r} has no {col!r} field{what} (R6-34)", where))
                continue
            if f.get("type") != "boolean":
                out.append(Finding("E", f"field {name}.{col}{what} is of type {f.get('type')!r}, not boolean "
                                        "(R6-34)", where))
            t = level2.rows(pkg, r)
            if t.error:
                out.append(Finding("E", f"table {name!r} cannot be read ({t.error}) (R6-34)", where))
                continue
            vals = t.column(col)
            if vals is None:
                out.append(Finding("E", f"table {name!r} has no {col!r} column in its data{what} (R6-34)", where))
                continue
            empty = [str(i + 1) for i, v in enumerate(vals) if _cell(v) == ""]
            other = [str(i + 1) for i, v in enumerate(vals) if _cell(v) != "" and _bool(v, f) is None]
            if empty:
                out.append(Finding("E", f"{len(empty)} rows of table {name!r} have an empty {col!r} (data rows "
                                        f"{_sample(empty)}); every record carries the flag (R6-34)", where))
            if other:
                out.append(Finding("E", f"{len(other)} rows of table {name!r} have a {col!r} value that is not a "
                                        f"boolean (data rows {_sample(other)}) (R6-34)", where))
    for t in sorted(set(label_cols) - names):
        out.append(Finding("E", f"labels.json synthetic_field names table {t!r}, which is not a data table (R6-34)",
                           level3.LABELS))
    return out


# ---- P3-PRE-01 --------------------------------------------------------------------------------------------

PRE = level2.PREPROCESSING


def _step_tables(pkg, step):
    """[(name, path)] of the data tables named in the step's `fields` ("table.column"); when it names none, the
    split tables (P40-A7)."""
    paths = {str(r.get("name")): str(r.get("path")) for r, _ in level2.data_tables(pkg)}
    named = []
    for f in level3.as_list(step.get("fields")):
        t = f.split(".", 1)[0] if isinstance(f, str) and "." in f else None
        if t in paths and t not in named:
            named.append(t)
    if not named:
        named = [str(r.get("name")) for r, _ in split_tables(pkg)]
    return [(n, paths.get(n)) for n in named]


def _lineage_ids(pkg, paths):
    """IDs of the provenance activities on the lineage of any of `paths` (l2_provenance._lineage)."""
    prov, _ = level2.provenance(pkg)
    acts = _activities(prov)
    outs = _outputs(pkg, acts)
    on = set()
    for path in paths:
        on |= _lineage(acts, outs, path)
    return {str(acts[i].get("id")).strip() for i in on if acts[i].get("id")}


@check("P3-PRE-01", "preprocessing.json exists, each step's code hash matches its lineage activity, and specified_at "
       "precedes the first test use (R6-35)", level=3)
def pre_01(pkg, opts):
    pre, probs = level2.preprocessing(pkg)
    if not isinstance(pre, dict):
        return [Finding("E", f"{probs[0] if probs else PRE + ' is not a JSON object'}; the pre-specified steps are "
                             "required at Level 3 (R6-35)", PRE)]
    out = level3.findings_from(probs, "R6-35", PRE)
    if not (isinstance(pre.get("rationale"), str) and pre["rationale"].strip()):
        out.append(Finding("E", "no rationale that the steps reflect intended-use conditions (R6-35)",
                           f"{PRE}#rationale"))
    prov, _ = level2.provenance(pkg)
    acts = {str(a.get("id")): a for a in _activities(prov) if a.get("id")}
    for i, st in enumerate(level3.as_list(pre.get("steps"))):
        if not isinstance(st, dict):
            continue
        sid = str(st.get("id") or f"steps[{i}]")
        where = f"{PRE}#{sid}"
        aid, ch = st.get("activity"), st.get("code_hash")
        if not (isinstance(aid, str) and aid.strip()):
            out.append(Finding("E", f"step {sid!r} names no provenance activity (`activity`), so its code hash "
                                    "cannot be matched with the lineage (R6-35)", where))
            continue
        a = acts.get(aid.strip())
        if a is None:
            out.append(Finding("E", f"step {sid!r} names activity {aid!r}, which is not in provenance.json (R6-35)",
                               where))
            continue
        names = _step_tables(pkg, st)
        if aid.strip() not in _lineage_ids(pkg, [path for _n, path in names]):
            out.append(Finding("E", f"step {sid!r} names activity {aid!r}, which is not on the data lineage of "
                                    f"{', '.join(repr(n) for n, _p in names) or 'any data table'} in provenance.json; "
                                    "the step's code cannot be shown to have produced the data (R6-35)", where))
        if not (isinstance(ch, str) and ch.strip()):
            continue  # the schema problem is reported above
        cvs = _code_versions(a.get("code") if isinstance(a.get("code"), dict) else {})
        if not cvs:
            out.append(Finding("E", f"activity {aid!r} of step {sid!r} names no code version (repo_commit or "
                                    "script_version) to match the step code_hash (R6-35)", where))
        elif not any(_same_version(k, ch.strip(), v) for k, v in cvs):
            ran = " / ".join(f"{k} {v!r}" for k, v in cvs)
            out.append(Finding("E", f"step {sid!r} code_hash {ch!r} does not match activity {aid!r} ({ran}) "
                                    "(R6-35)", where))
    spec = level2.parse_datetime(pre.get("specified_at"))
    if spec is None:
        out.append(Finding("E", f"specified_at {pre.get('specified_at')!r} is missing or not a real RFC 3339 "
                                "date-time; it cannot be shown to precede the first test use (R6-35)",
                           f"{PRE}#specified_at"))
        return out
    out += acceptance_time_findings(pkg)
    try:
        first, src = level3.first_test_use(pkg)
    except NotRun:
        if out:
            return out
        raise
    if not spec < first:
        out.append(Finding("E", f"specified_at {pre['specified_at']} is not earlier than the first test use "
                                f"{first.isoformat()} ({src}) (R6-35, R6-45a)", f"{PRE}#specified_at"))
    return out


# ---- P3-COV-01 --------------------------------------------------------------------------------------------

QUAL = level2.QUALITY
ROLE_SPLITS = {"development": ("train", "tune"), "test": ("test",), "full": level3.SPLIT_NAMES}


def _subgroup_column(schema, sid):
    for f in level3.as_list(schema.get("fields")):
        if isinstance(f, dict):
            v = f.get("lusmid:subgroup")
            if v == sid or (isinstance(v, list) and sid in v):
                return f.get("name")
    return None


def _num(x):
    return x if isinstance(x, int) and not isinstance(x, bool) else None


@check("P3-COV-01", "quality.json has a coverage section for every split and subgroup, train and tune included, "
       "with counts that match the data (R6-30, R6-40)", level=3)
def cov_01(pkg, opts):
    q, qprobs = level2.quality(pkg)
    if not isinstance(q, dict):
        return [Finding("E", f"{qprobs[0] if qprobs else QUAL + ' is not a JSON object'}; the coverage section is "
                             "required at Level 3 (R6-30)", QUAL)]
    cov = q.get("coverage")
    if not isinstance(cov, dict):
        return [Finding("E", "quality.json has no coverage section (R6-30)", f"{QUAL}#coverage")]
    out = level3.findings_from([p for p in qprobs if "coverage" in p], "R6-30", f"{QUAL}#coverage")
    miss = _splits_or_finding(pkg, "R6-30")
    if miss:
        return out + miss
    so = level3.split_of(pkg)

    # recount: records of the split tables that splits.csv assigns
    recs = []  # (table, schema, split, row dict, record id)
    for r, s in split_tables(pkg):
        name = str(r.get("name"))
        rows, err = _records(pkg, r, s)
        if err:
            out.append(Finding("E", f"table {name!r} {err}; coverage cannot be recounted (R6-30)", _where(r)))
            continue
        for rid, d in rows:
            sp = so.get((name, rid))
            if sp:
                recs.append((name, s, sp, d, rid))
    count = {sp: sum(1 for x in recs if x[2] == sp) for sp in level3.SPLIT_VALUES}
    role = level3.dataset_role(pkg)
    need = [sp for sp in level3.SPLIT_NAMES if sp in ROLE_SPLITS.get(role, level3.SPLIT_NAMES) or count[sp]]

    # by_split
    bs = cov.get("by_split") if isinstance(cov.get("by_split"), dict) else {}
    for sp in level3.SPLIT_VALUES:
        if sp in need and sp not in bs:
            out.append(Finding("E", f"coverage.by_split has no {sp!r} count (recount {count[sp]}) (R6-30, R6-40)",
                               f"{QUAL}#coverage.by_split"))
        elif sp in bs and _num(bs[sp]) != count[sp]:
            out.append(Finding("E", f"coverage.by_split {sp!r} is {bs[sp]!r}, the recount from {level3.SPLITS} is "
                                    f"{count[sp]} (R6-30)", f"{QUAL}#coverage.by_split"))

    # by_subgroup
    claimed = {}
    for e in level3.as_list(cov.get("by_subgroup")):
        if isinstance(e, dict):
            k = (str(e.get("subgroup")), str(e.get("value")), str(e.get("split")))
            if k in claimed:
                out.append(Finding("E", f"coverage.by_subgroup lists {k[0]}={k[1]} / {k[2]} more than once (R6-30)",
                                   f"{QUAL}#coverage.by_subgroup"))
            claimed[k] = e.get("n")
    want = {}
    for sg in level3.subgroups(pkg):
        sid = sg["id"]
        cols = [(name, _subgroup_column(s, sid)) for name, s in {x[0]: x[1] for x in recs}.items()]
        if not any(c for _, c in cols):
            out.append(Finding("E", f"subgroup {sid!r} has no column marked lusmid:subgroup in the split tables; its "
                                    "coverage cannot be recounted (R6-30)", f"{QUAL}#coverage.by_subgroup"))
            continue
        colmap = dict(cols)
        values = set()
        blank = []  # records of a reported split whose subgroup cell is empty (P40-A6)
        several = len({x[0] for x in recs}) > 1
        for name, s, sp, d, rid in recs:
            c = colmap.get(name)
            v = _cell(d.get(c)) if c else ""
            if v:
                values.add(v)
                if sp in level3.SPLIT_NAMES:
                    want[(sid, v, sp)] = want.get((sid, v, sp), 0) + 1
            elif c and sp in need:
                blank.append(f"{name}/{rid}" if several else rid)
        if blank:
            out.append(Finding("E", f"{len(blank)} record{'s' if len(blank) != 1 else ''} of the reported splits "
                                    f"{'have' if len(blank) != 1 else 'has'} an empty subgroup {sid!r} cell "
                                    f"({_sample(blank)}), so {'they drop' if len(blank) != 1 else 'it drops'} out of "
                                    "the coverage counts; every record carries its subgroup value in the marked "
                                    "per-record column (R6-26, R6-30)", f"{QUAL}#coverage.by_subgroup"))
        for v in sorted(values):
            for sp in need:
                want.setdefault((sid, v, sp), 0)
    for k in sorted(want):
        if k not in claimed:
            out.append(Finding("E", f"coverage.by_subgroup has no entry for subgroup {k[0]} = {k[1]!r} in the {k[2]} "
                                    f"split (recount {want[k]}) (R6-30, R6-40)", f"{QUAL}#coverage.by_subgroup"))
        elif _num(claimed[k]) != want[k]:
            out.append(Finding("E", f"coverage.by_subgroup {k[0]} = {k[1]!r} / {k[2]}: n is {claimed[k]!r}, the "
                                    f"recount is {want[k]} (R6-30)", f"{QUAL}#coverage.by_subgroup"))
    sids = {sg["id"] for sg in level3.subgroups(pkg)}
    for k, n in sorted(claimed.items()):
        if k not in want and k[0] in sids and _num(n) != 0:
            out.append(Finding("E", f"coverage.by_subgroup {k[0]} = {k[1]!r} / {k[2]}: n is {n!r}, the recount is 0 "
                                    "(R6-30)", f"{QUAL}#coverage.by_subgroup"))

    # rare_variations: one entry per sample_space.rare string, with a count for every reported split
    iu, _ = level3.intended_use(pkg)
    ss = iu.get("sample_space") if isinstance(iu, dict) and isinstance(iu.get("sample_space"), dict) else {}
    rare = [x for x in level3.as_list(ss.get("rare")) if isinstance(x, str)]
    rv = {str(e.get("variation")): e for e in level3.as_list(cov.get("rare_variations")) if isinstance(e, dict)}
    for v in rare:
        e = rv.get(v)
        if e is None:
            out.append(Finding("E", f"coverage.rare_variations has no entry for the rare variation {v!r} of "
                                    f"{level3.INTENDED_USE} (R6-30)", f"{QUAL}#coverage.rare_variations"))
            continue
        nb = e.get("n_by_split") if isinstance(e.get("n_by_split"), dict) else {}
        for sp in need:
            n = _num(nb.get(sp))
            if n is None:
                out.append(Finding("E", f"coverage.rare_variations {v!r} has no {sp} count (R6-30, R6-40)",
                                   f"{QUAL}#coverage.rare_variations"))
            elif n > count[sp]:
                out.append(Finding("E", f"coverage.rare_variations {v!r} counts {n} in the {sp} split, which has "
                                        f"only {count[sp]} records (R6-30)", f"{QUAL}#coverage.rare_variations"))

    # class_balance: each labels.json field, each reported split, counts equal to the recount
    lab, lprobs = level3.labels(pkg)
    if not isinstance(lab, dict):
        out.append(Finding("E", f"{lprobs[0] if lprobs else level3.LABELS + ' is not a JSON object'}; the class "
                                "balance cannot be recounted (R6-30)", f"{QUAL}#coverage.class_balance"))
        return out
    cb = {}
    for e in level3.as_list(cov.get("class_balance")):
        if isinstance(e, dict):
            cb[(str(e.get("field")), str(e.get("split")))] = e.get("counts")
    for le in level3.as_list(lab.get("labels")):
        fld = le.get("field") if isinstance(le, dict) else None
        if not (isinstance(fld, str) and "." in fld):
            continue
        table, col = fld.split(".", 1)
        for sp in need:
            got = {}
            for name, _s, rsp, d, _rid in recs:
                if name == table and rsp == sp:
                    v = _cell(d.get(col))
                    if v:
                        got[v] = got.get(v, 0) + 1
            c = cb.get((fld, sp))
            if not isinstance(c, dict):
                out.append(Finding("E", f"coverage.class_balance has no entry for label {fld} in the {sp} split "
                                        f"(recount {got}) (R6-30, R6-40)", f"{QUAL}#coverage.class_balance"))
                continue
            claimed_c = {str(k): v for k, v in c.items() if v != 0}
            if claimed_c != got:
                out.append(Finding("E", f"coverage.class_balance {fld} / {sp}: counts {c} differ from the recount "
                                        f"{got} (R6-30)", f"{QUAL}#coverage.class_balance"))
    return out
