"""AI test data check (lusmid testdata): is the test data independent of the training data, large enough per
subgroup, and not generated?

A light self-check on plain files (CSV, Excel, Parquet), usable before anyone builds a LUSMID package. It does not
replace the package-level test custody checks of LUSMID Level 3 and 3+C (P3-SPL-*, P3C-*), and it shares no code
with them. Background: the July 2025 draft EU GMP Annex 22 (Artificial Intelligence), sections 5 (test data) and 6
(independence of test data). The draft can change; this tool never claims that data meets it.

Standard library only (it runs in the browser under Pyodide too).
"""
from __future__ import annotations

import datetime as _dt
import math
import re

from ..qms_import import parse_date
from ..tabular import row_fingerprint
from . import base
from .base import ToolProblem

COMMAND = "testdata"
TITLE = "AI test data check"
SUMMARY = ("Checks that AI test data does not overlap the training data, is large enough for each subgroup, "
           "and is not generated.")
HELP = (
    "Give the training file and the test file, and the validation file if you have one. The tool looks for rows "
    "that appear in more than one set, the same batch, lot, sample or other ID in more than one set, labels the "
    "model never saw in training, subgroups too small for the confidence you need, generated (synthetic) test "
    "rows, and test rows dated before the end of the training data. "
    "Background: the July 2025 draft EU GMP Annex 22 (Artificial Intelligence), section 5 (test data) and "
    "section 6 (independence of test data). The draft can still change. "
    "This is a self-check on plain files. It cannot see data that is related in ways a file comparison cannot "
    "detect, so a clean result does not prove independence. It is a lighter pre-check than the test custody "
    "checks of a LUSMID Level 3 or 3+C package, and can be used before a package exists."
)

ACCEPT = ".csv,.xlsx,.xlsm,.parquet"
INPUTS = [
    {"id": "train", "label": "Training data", "help": "The data the model was trained on.", "accept": ACCEPT,
     "required": True, "multiple": False},
    {"id": "test", "label": "Test data", "help": "The data the model will be tested on.", "accept": ACCEPT,
     "required": True, "multiple": False},
    {"id": "validation", "label": "Validation data (optional)",
     "help": "Data used to tune the model during development, if kept apart from training.", "accept": ACCEPT,
     "required": False, "multiple": False},
]

OPTIONS = [
    {"id": "key", "label": "ID columns", "type": "columns", "input": "test", "multiple": True,
     "help": "Record, batch, lot, sample, subject or equipment IDs. The same ID in two sets is flagged. Each "
             "column is checked on its own and all together, so give columns that each name one item.",
     "synonyms": ["batch", "batch number", "lot", "sample id", "record id", "id", "subject", "patient id",
                  "equipment id", "tablet id"]},
    {"id": "ignore", "label": "Columns to leave out", "type": "columns", "input": "test", "multiple": True,
     "help": "Columns left out of the row comparison, such as a split column or a row number. Rows that match "
             "on all other columns still count as the same row."},
    {"id": "group", "label": "Subgroup column", "type": "columns", "input": "test", "multiple": False,
     "help": "Subgroup to size-check, such as product, site, strength, line or equipment.",
     "synonyms": ["product", "site", "strength", "line", "equipment", "group", "subgroup", "category"]},
    {"id": "label", "label": "Label column", "type": "columns", "input": "test", "multiple": False,
     "help": "The answer the model must give (class, outcome, pass or fail).",
     "synonyms": ["label", "target", "class", "outcome", "result", "pass fail", "y"]},
    {"id": "generated", "label": "Generated-row flag column", "type": "columns", "input": "test", "multiple": False,
     "help": "A column that marks generated, synthetic or augmented rows (true, yes, 1, y, synthetic, generated, "
             "augmented).",
     "synonyms": ["synthetic", "generated", "augmented", "is synthetic", "simulated"]},
    {"id": "date", "label": "Date column", "type": "columns", "input": "test", "multiple": False,
     "help": "A date or time column, to see whether test rows come after the training data.",
     "synonyms": ["date", "timestamp", "manufacture date", "sample date", "test date"]},
    {"id": "expected", "label": "Expected performance", "type": "number", "default": 0.9, "min": 0.5, "max": 0.999,
     "help": "The rate the model is expected to reach, for example accuracy 0.9. Used for the size check."},
    {"id": "margin", "label": "Margin", "type": "number", "default": 0.05, "min": 0.005, "max": 0.25,
     "help": "The largest acceptable half-width of the confidence interval, for example 0.05 for plus or minus "
             "5 points."},
    {"id": "confidence", "label": "Confidence", "type": "select", "default": "95",
     "choices": [("90", "90 %"), ("95", "95 %"), ("99", "99 %")],
     "help": "Confidence level for the size check."},
]

Z = {"90": 1.645, "95": 1.960, "99": 2.576}
ROLE_NAME = {"train": "training", "validation": "validation", "test": "test"}
TRUTHY = {"true", "yes", "1", "y", "synthetic", "generated", "augmented"}
SHIFT = 0.2
EXAMPLES = 1000
_NUMERIC_DATE = re.compile(r"^\s*(\d{1,2})[./\-](\d{1,2})[./\-](\d{2,4})\b")


# ---- small helpers ------------------------------------------------------------------------------------------

def min_rows(expected: float, margin: float, z: float) -> int:
    """Rows needed so that the normal-approximation interval at rate `expected` is no wider than +/- `margin`."""
    n = z * z * expected * (1 - expected) / (margin * margin)
    return max(1, math.ceil(n - 1e-9))


def wilson_half_width(p: float, n: int, z: float) -> float | None:
    """Half-width of the Wilson score interval for an observed rate p over n rows."""
    if n <= 0:
        return None
    z2 = z * z
    return z / (1 + z2 / n) * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n))


def _rows_text(nums, show: int = 5) -> str:
    nums = sorted(nums)
    s = ", ".join(str(n) for n in nums[:show])
    return s + (f" ... ({len(nums)} in all)" if len(nums) > show else "")


def _values_text(vals, limit: int = 200) -> str:
    s = " | ".join(vals)
    return s if len(s) <= limit else s[:limit - 3] + "..."


def _share(n: int, total: int) -> str:
    return f"{n / total:.3f}" if total else "-"


def _col(t: dict, name: str | None):
    if not name:
        return None
    try:
        return t["columns"].index(name)
    except ValueError:
        return None


def _sortable(d):
    if isinstance(d, _dt.datetime):
        if d.tzinfo is not None:
            d = d.astimezone(_dt.timezone.utc).replace(tzinfo=None)
        return d
    return _dt.datetime(d.year, d.month, d.day)


def _show(d) -> str:
    return d.date().isoformat() if (d.hour, d.minute, d.second, d.microsecond) == (0, 0, 0, 0) else d.isoformat()


def _find_order(values):
    """('dmy'|'mdy'|None, how it was found) from numeric dates such as 03/04/2026."""
    dmy = mdy = False
    for v in values:
        m = _NUMERIC_DATE.match(v)
        if not m:
            continue
        a, b = int(m[1]), int(m[2])
        if a > 12 >= b:
            dmy = True
        elif b > 12 >= a:
            mdy = True
    if dmy and not mdy:
        return "dmy", "day first (found from the data: a first number above 12)"
    if mdy and not dmy:
        return "mdy", "month first (found from the data: a second number above 12)"
    if dmy and mdy:
        return None, "unclear (the data has both day-first and month-first dates); dates such as 03/04/2026 are not used"
    return None, "not needed or unclear (no number above 12 shows the order); dates such as 03/04/2026 are not used"


# ---- the check ----------------------------------------------------------------------------------------------

def run(inputs: dict, options: dict) -> base.Report:
    rep = base.Report(COMMAND, TITLE)
    tables = {}
    for role in ("train", "validation", "test"):
        items = inputs.get(role) or []
        if not items:
            continue
        t = base.table_of(rep, role, items[0])
        if not t["rows"]:
            raise ToolProblem(f"{items[0][0]}: the file has column names but no data rows.")
        tables[role] = t
    rep.options(options)
    test = tables["test"]
    roles = [r for r in ("train", "validation", "test") if r in tables]
    others = [r for r in ("train", "validation") if r in tables]

    keys = list(dict.fromkeys(options.get("key") or []))
    ignore = list(dict.fromkeys(options.get("ignore") or []))
    group, label, gen, date = (options.get(k) or None for k in ("group", "label", "generated", "date"))
    for c in keys + ignore + [x for x in (group, label, gen, date) if x]:
        if c not in test["columns"]:
            raise ToolProblem(f"There is no column {c!r} in the test file. Columns: {', '.join(test['columns'])}")
    expected, margin = float(options["expected"]), float(options["margin"])
    conf = options.get("confidence") or "95"
    z = Z[conf]

    fails, warns = [], []
    n_rows = {r: len(tables[r]["rows"]) for r in roles}
    rep.tile("Rows: training", n_rows["train"])
    if "validation" in tables:
        rep.tile("Rows: validation", n_rows["validation"])
    rep.tile("Rows: test", n_rows["test"])

    # -- columns ----------------------------------------------------------------------------------------------
    col_items = []
    for r in others:
        a, b = set(tables[r]["columns"]), set(test["columns"])
        only_test = [c for c in test["columns"] if c not in a]
        only_other = [c for c in tables[r]["columns"] if c not in b]
        if only_test:
            col_items.append(f"In test but not in {ROLE_NAME[r]}: {', '.join(only_test)}")
        if only_other:
            col_items.append(f"In {ROLE_NAME[r]} but not in test: {', '.join(only_other)}")
    if col_items:
        warns.append("the sets have different columns")
        rep.section("Columns", "The sets do not have the same columns. Rows are compared on the columns that all "
                    "sets share. Check that the sets were exported the same way.", items=col_items, status="warn")
    else:
        rep.section("Columns", "All sets have the same columns.", status="pass")

    # -- exact duplicate rows ---------------------------------------------------------------------------------
    shared_cols = [c for c in test["columns"] if c not in ignore and all(c in tables[r]["columns"] for r in roles)]
    shared_train_test = 0
    if not shared_cols:
        warns.append("rows could not be compared (no shared columns)")
        rep.section("Rows found in more than one set", "No column is shared by all sets once the left-out columns "
                    "are removed, so rows could not be compared.", status="warn")
    else:
        fps, vals = {}, {}
        for r in roles:
            idx = [tables[r]["columns"].index(c) for c in shared_cols]
            m = {}
            for i, row in enumerate(tables[r]["rows"], 1):
                v = [row[j].strip() for j in idx]
                fp = row_fingerprint(v)
                lst = m.get(fp)
                if lst is None:
                    m[fp] = [i]
                    if r == "test" or fp not in vals:
                        vals[fp] = v
                else:
                    lst.append(i)
            fps[r] = m
        pairs = [(a, b) for a, b in (("train", "test"), ("validation", "test"), ("train", "validation"))
                 if a in fps and b in fps]
        summary = []
        for a, b in pairs:
            common = fps[a].keys() & fps[b].keys()
            n = sum(len(fps[b][fp]) for fp in common)
            bad = b == "test" and n > 0
            status = "fail" if bad else ("info" if n else "pass")
            if bad:
                fails.append(f"{n} test rows also in the {ROLE_NAME[a]} data")
            if (a, b) == ("train", "test"):
                shared_train_test = n
            summary.append([f"{ROLE_NAME[a].capitalize()} and {ROLE_NAME[b]}", n, len(common),
                            {"fail": "FAIL", "info": "Review", "pass": "None found"}[status]])
            if n:
                ex = [[_rows_text(fps[b][fp]), _rows_text(fps[a][fp]), _values_text(vals[fp])]
                      for fp in sorted(common, key=lambda f: fps[b][f][0])]
                txt = (f"{n} {ROLE_NAME[b]} rows are exact copies of {ROLE_NAME[a]} rows ({len(common)} distinct rows)."
                       + (" Test data must not overlap the data the model learned from or was tuned on."
                          if b == "test" else
                          " Overlap between training and validation data can make tuning results look better than "
                          "they are; it does not change the result of this check."))
                rep.section(f"Rows in both the {ROLE_NAME[a]} and {ROLE_NAME[b]} data", txt,
                            columns=[f"{ROLE_NAME[b].capitalize()} row", f"{ROLE_NAME[a].capitalize()} row",
                                     "Row values"], rows=ex, status=status, limit=EXAMPLES,
                            key=f"rows_{a}_{b}")
        rep.section("Rows found in more than one set",
                    "Rows are compared on these columns after trimming spaces: " + ", ".join(shared_cols)
                    + (f". Left out: {', '.join(ignore)}" if ignore else "")
                    + ". Row numbers count data rows: 1 is the first row under the header.",
                    columns=["Sets", "Rows in the second set found in the first", "Distinct rows", "Result"],
                    rows=summary, status="fail" if shared_train_test or any(r[3] == "FAIL" for r in summary) else "pass",
                    key="rows_overlap")
        dup = [fp for fp, lst in fps["test"].items() if len(lst) > 1]
        if dup:
            extra = sum(len(fps["test"][fp]) - 1 for fp in dup)
            rep.section("Repeated rows inside the test data",
                        f"{extra} test rows repeat another test row ({len(dup)} distinct rows). Repeats give the "
                        "same evidence twice, so the test set holds less information than its row count suggests.",
                        columns=["Test rows", "Row values"],
                        rows=[[_rows_text(fps["test"][fp]), _values_text(vals[fp])]
                              for fp in sorted(dup, key=lambda f: fps["test"][f][0])],
                        status="info", limit=EXAMPLES, key="rows_test_repeats")
    rep.tile("Rows shared training-test", shared_train_test, "fail" if shared_train_test else "pass")

    # -- entities (IDs) ---------------------------------------------------------------------------------------
    if keys:
        ent_fail = 0
        summary, shared_list, notes = [], [], []
        checks = [(k, [k]) for k in keys] + ([(" + ".join(keys), keys)] if len(keys) > 1 else [])
        for label_k, cols in checks:
            per = {}
            for r in roles:
                idx = [_col(tables[r], c) for c in cols]
                if any(i is None for i in idx):
                    if r != "test":
                        notes.append(f"{label_k}: not checked against the {ROLE_NAME[r]} data (column missing there)")
                    continue
                m = {}
                for i, row in enumerate(tables[r]["rows"], 1):
                    v = tuple(row[j].strip() for j in idx)
                    if not any(v):
                        continue
                    e = m.get(v)
                    if e is None:
                        m[v] = [1, i]
                    else:
                        e[0] += 1
                per[r] = m
            for a, b in (("train", "test"), ("validation", "test"), ("train", "validation")):
                if a not in per or b not in per:
                    continue
                common = per[a].keys() & per[b].keys()
                bad = b == "test" and bool(common)
                if bad:
                    ent_fail += len(common)
                    fails.append(f"{len(common)} {label_k} values in both the {ROLE_NAME[a]} and test data")
                summary.append([label_k, f"{ROLE_NAME[a].capitalize()} and {ROLE_NAME[b]}", len(common),
                                "FAIL" if bad else ("Review" if common else "None found")])
                for v in sorted(common):
                    shared_list.append([label_k, " + ".join(v), f"{ROLE_NAME[a].capitalize()} and {ROLE_NAME[b]}",
                                        f"{per[b][v][0]} (first row {per[b][v][1]})",
                                        f"{per[a][v][0]} (first row {per[a][v][1]})"])
        for n in notes:
            rep.note(n)
        rep.section("Same ID in more than one set",
                    "An item (batch, lot, sample, subject, equipment) with rows in both the training and the test "
                    "data lets the model meet the test item during training, even when no row is an exact copy.",
                    columns=["ID column", "Sets", "Shared values", "Result"], rows=summary,
                    status="fail" if ent_fail else "pass", key="ids_overlap")
        if shared_list:
            rep.section("Shared ID values", "Each shared value, with its row count in the second and first set.",
                        columns=["ID column", "Value", "Sets", "Rows in second set", "Rows in first set"],
                        rows=shared_list, status="fail" if ent_fail else "info", limit=EXAMPLES, key="ids_shared")
        rep.tile("IDs shared with test", ent_fail, "fail" if ent_fail else "pass")
    else:
        rep.tile("IDs shared with test", "not checked", note="choose ID columns")

    # -- labels -----------------------------------------------------------------------------------------------
    if label:
        counts = {}
        for r in roles:
            j = _col(tables[r], label)
            if j is None:
                rep.note(f"Label column {label!r} is not in the {ROLE_NAME[r]} data; labels not compared for it.")
                continue
            c = {}
            for row in tables[r]["rows"]:
                v = row[j].strip() or "(blank)"
                c[v] = c.get(v, 0) + 1
            counts[r] = c
        lab_roles = [r for r in roles if r in counts]
        all_labels = sorted(set().union(*[counts[r].keys() for r in lab_roles]))
        rows, items = [], []
        for v in all_labels:
            row = [v]
            for r in lab_roles:
                n = counts[r].get(v, 0)
                row += [n, _share(n, n_rows[r])]
            if "train" in counts:
                d = counts["test"].get(v, 0) / n_rows["test"] - counts["train"].get(v, 0) / n_rows["train"]
                row.append(f"{d:+.3f}")
                if abs(d) > SHIFT:
                    items.append(f"Label {v!r}: share in test differs from training by {d:+.3f} (more than {SHIFT}).")
            rows.append(row)
        cols = ["Label"] + sum([[f"{ROLE_NAME[r].capitalize()} rows", f"{ROLE_NAME[r].capitalize()} share"]
                                for r in lab_roles], []) + (["Test minus training share"] if "train" in counts else [])
        unseen = sorted(v for v in counts["test"] if "train" in counts and v not in counts["train"] and v != "(blank)")
        status = "pass"
        if unseen:
            warns.append(f"{len(unseen)} test labels never seen in training")
            items.insert(0, f"Labels in test but never in training: {', '.join(unseen)}. The model cannot have "
                            "learned them.")
            status = "warn"
        elif items:
            status = "info"
        blank = counts["test"].get("(blank)", 0)
        if blank:
            items.append(f"{blank} test rows have no label. Draft Annex 22 section 5 expects verified labels for "
                         "test data; explain why these rows are kept or leave them out.")
            status = "warn" if status == "warn" else "info"
        rep.section("Labels", "Counts and shares of each label in each set. A large shift is not wrong in itself "
                    "but should be explained.", columns=cols, rows=rows, items=items or None, status=status)

    # -- subgroups --------------------------------------------------------------------------------------------
    need = min_rows(expected, margin, z)
    whole_hw = wilson_half_width(expected, n_rows["test"], z)
    size_note = (f"Size check: to show a rate of about {expected:g} within plus or minus {margin:g} at {conf} % "
                 f"confidence, a set needs at least {need} rows. The tool uses the usual normal approximation: "
                 f"rows = z x z x p x (1 - p) / (margin x margin), rounded up, with p the expected rate and z "
                 f"{z} for {conf} %. The 'half-width' column gives the plus-or-minus that a group of that size "
                 "would give if the model reached the expected rate (Wilson interval). This is a rough guide for "
                 "planning, not a full statistical plan.")
    if n_rows["test"] < need:
        warns.append(f"the test set has fewer than {need} rows")
    if group:
        gt = {}
        j = test["columns"].index(group)
        for row in test["rows"]:
            v = row[j].strip() or "(blank)"
            gt[v] = gt.get(v, 0) + 1
        gtr = None
        jt = _col(tables["train"], group)
        if jt is None:
            rep.note(f"Subgroup column {group!r} is not in the training data; missing subgroups not checked.")
        else:
            gtr = {}
            for row in tables["train"]["rows"]:
                v = row[jt].strip() or "(blank)"
                gtr[v] = gtr.get(v, 0) + 1
        rows, small, items = [], [], []
        for v in sorted(gt, key=lambda k: (gt[k], k)):
            hw = wilson_half_width(expected, gt[v], z)
            ok = gt[v] >= need
            if not ok:
                small.append(v)
            rows.append([v, gt[v], "-" if gtr is None else gtr.get(v, 0), need, f"{hw:.3f}",
                         "Enough" if ok else f"Below minimum (short by {need - gt[v]})"])
        rows.append(["(whole test set)", n_rows["test"], n_rows["train"], need, f"{whole_hw:.3f}",
                     "Enough" if n_rows["test"] >= need else f"Below minimum (short by {need - n_rows['test']})"])
        missing = sorted(v for v in (gtr or {}) if v not in gt)
        new = sorted(v for v in gt if gtr is not None and v not in gtr)
        if small:
            warns.append(f"{len(small)} subgroups below {need} rows")
            items.append(f"Subgroups below the minimum: {', '.join(small)}.")
        if missing:
            warns.append(f"{len(missing)} training subgroups missing from test")
            items.append(f"Subgroups in training but not in test: {', '.join(missing)}. The model is not tested "
                         "on them.")
        if new:
            items.append(f"Subgroups in test but not in training: {', '.join(new)}. Results here show how the "
                         "model handles new conditions; read them apart.")
        st = "warn" if (small or missing or n_rows["test"] < need) else "pass"
        rep.section("Subgroup sizes", size_note, columns=["Subgroup", "Test rows", "Training rows", "Minimum rows",
                    "Half-width this size gives", "Result"], rows=rows, items=items or None, status=st)
        smallest = min(gt, key=lambda k: (gt[k], k))
        rep.tile("Smallest subgroup vs minimum", f"{gt[smallest]} / {need}", "warn" if small else "pass",
                 note=smallest)
    else:
        st = "warn" if n_rows["test"] < need else "pass"
        rep.section("Test set size", size_note, columns=["Set", "Test rows", "Minimum rows",
                    "Half-width this size gives", "Result"],
                    rows=[["(whole test set)", n_rows["test"], need, f"{whole_hw:.3f}",
                           "Enough" if n_rows["test"] >= need else f"Below minimum (short by {need - n_rows['test']})"]],
                    items=["Choose a subgroup column (product, site, strength, equipment) to check each subgroup."],
                    status=st)
        rep.tile("Test rows vs minimum", f"{n_rows['test']} / {need}", st)

    # -- generated rows ---------------------------------------------------------------------------------------
    if gen:
        rows, n_test = [], 0
        for r in roles:
            j = _col(tables[r], gen)
            if j is None:
                rows.append([ROLE_NAME[r].capitalize(), "column missing", n_rows[r], "-"])
                continue
            n = sum(1 for row in tables[r]["rows"] if row[j].strip().lower() in TRUTHY)
            if r == "test":
                n_test = n
            rows.append([ROLE_NAME[r].capitalize(), n, n_rows[r], _share(n, n_rows[r])])
        if n_test:
            warns.append(f"{n_test} generated rows in test")
        rep.section("Generated rows", "Rows whose flag says true, yes, 1, y, synthetic, generated or augmented. "
                    "The July 2025 draft Annex 22 (section 5) discourages generated test data unless its use is "
                    "justified." + (" Record the justification, or test without these rows." if n_test else ""),
                    columns=["Set", "Generated rows", "All rows", "Share"], rows=rows,
                    status="warn" if n_test else "pass")
        rep.tile("Generated rows in test", n_test, "warn" if n_test else "pass")

    # -- time split -------------------------------------------------------------------------------------------
    if date:
        cols = {r: _col(tables[r], date) for r in roles}
        distinct = set()
        for r in roles:
            if cols[r] is not None:
                distinct.update(row[cols[r]].strip() for row in tables[r]["rows"])
        order, how = _find_order(distinct)
        cache = {}

        def parsed(s):
            if s not in cache:
                v, prob = parse_date(s, order)
                cache[s] = (_sortable(v) if v is not None else None, prob)
            return cache[s]

        per, unclear, rng = {}, [], []
        for r in roles:
            if cols[r] is None:
                rep.note(f"Date column {date!r} is not in the {ROLE_NAME[r]} data; time split not checked for it.")
                continue
            ds, bad, blank = [], 0, 0
            for i, row in enumerate(tables[r]["rows"], 1):
                s = row[cols[r]].strip()
                if not s:
                    blank += 1
                    ds.append(None)
                    continue
                v, prob = parsed(s)
                if v is None:
                    bad += 1
                    if len(unclear) < EXAMPLES:
                        unclear.append([ROLE_NAME[r].capitalize(), i, s, prob or "not a date"])
                ds.append(v)
            per[r] = ds
            good = [d for d in ds if d is not None]
            rng.append([ROLE_NAME[r].capitalize(), _show(min(good)) if good else "-",
                        _show(max(good)) if good else "-", len(good), bad, blank])
        items, st = [], "pass"
        if "train" in per and "test" in per and any(d is not None for d in per["train"]):
            last = max(d for d in per["train"] if d is not None)
            early = sum(1 for d in per["test"] if d is not None and d < last)
            if early:
                warns.append(f"{early} test rows dated before the latest training date")
                st = "warn"
                items.append(f"{early} test rows are dated before the latest training date ({_show(last)}). "
                             "Records from the same period as training can share conditions the model has learned. "
                             "If you chose a random split on purpose, read this as information only and record why.")
            else:
                items.append(f"All dated test rows are on or after the latest training date ({_show(last)}).")
        if unclear:
            items.append(f"{sum(r[4] for r in rng)} dates could not be read and were left out; see the table below.")
            st = "warn" if st == "warn" else "info"
        rep.section("Time split", f"Dates in {date!r}. Date order: {how}.",
                    columns=["Set", "Earliest", "Latest", "Dated rows", "Unreadable", "Blank"], rows=rng,
                    items=items, status=st)
        if unclear:
            rep.section("Dates that could not be read", None, columns=["Set", "Row", "Value", "Why"], rows=unclear,
                        status="info", limit=EXAMPLES, key="dates_unread")

    # -- record and verdict -----------------------------------------------------------------------------------
    rep.note("The SHA-256 values of the input files record which data was checked, and the run time records when. "
             "Keep this report with the test record (draft Annex 22 section 6 asks to record which data was used "
             "and when).")
    rep.note("Row and ID comparisons are exact after trimming spaces: 'Lot 1' and 'lot 1' are different values.")
    if fails:
        rep.verdict("fail", "The test data overlaps the training or validation data: " + "; ".join(fails)
                    + ". Remove the overlap before testing.")
    elif warns:
        rep.verdict("warn", "No row or ID overlap with the test data was found, but some points need review: "
                    + "; ".join(warns) + ".")
    else:
        rep.verdict("pass", "No overlap found between the test data and the training"
                    + (" or validation" if "validation" in tables else "") + " data, and no other point needs "
                    "review; this does not prove independence.")
    return rep
