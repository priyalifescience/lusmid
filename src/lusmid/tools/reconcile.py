"""Data move check: compare the export made before a data transfer, migration or archive with the export made after
it, and show what was lost, added or changed.

Background (drafts only): the July 2025 consultation draft of the revised EU GMP Annex 11 asks for evidence that
data are complete and unchanged after a transfer (section 10.2) and a migration (10.3), and for the integrity of
archived data to be verified, for example by checksum, before the original data are deleted (17.2). This tool is a
self-check that helps a reviewer collect that evidence. It never changes a value.

How records are matched:
- With a key (one or more columns that name a record, such as a batch number), rows are matched by key. Each record
  is then missing, added, changed (the cells that differ are listed) or the same.
- Without a key, both files are compared as bags of whole rows: order does not matter, each row before must have an
  identical row after, and the rows left over on either side are listed.

Comparison modes: "exact" compares the text of each cell. "values" also treats numbers that are equal as the same
("1.0" = "1", "1e3" = "1000"); a number with leading zeros ("007") or a decimal comma ("1,0") stays text, because
a lost leading zero is a classic migration fault. Dates are always compared as text.

Pure standard library (runs the same in the browser under Pyodide).
"""
from __future__ import annotations

import hashlib
import re
from collections import Counter
from decimal import Decimal, InvalidOperation
from operator import itemgetter

from ..qms_import import norm_header
from .base import Report, ToolProblem, table_of

COMMAND = "reconcile"
TITLE = "Data move check"
SUMMARY = ("Compare the export made before a data transfer, migration or archive with the export made after it, "
           "and see any record or value that was lost, added or changed.")
HELP = ("Export the same data before and after the move, as CSV, Excel or Parquet. Choose the column that names "
        "each record (for example the batch or sample number) so that changed values can be shown cell by cell. "
        "Without a key the tool compares whole rows. Leave out columns that are expected to differ, such as an "
        "export time stamp, and list columns that the move renamed. The result shows records missing, added and "
        "changed, columns lost, added or now empty, and a fingerprint of each data set. It is a review aid: a "
        "person still decides whether the move was acceptable.")

ACCEPT = ".csv,.xlsx,.xlsm,.parquet"
INPUTS = [
    {"id": "before", "label": "Export before the move", "help": "the data as exported from the old system or "
     "location, before the move", "accept": ACCEPT, "required": True, "multiple": False},
    {"id": "after", "label": "Export after the move", "help": "the same data as exported from the new system or "
     "location, after the move", "accept": ACCEPT, "required": True, "multiple": False},
]
OPTIONS = [
    {"id": "key", "label": "Record key", "type": "columns", "input": "before", "multiple": True, "required": False,
     "help": "column or columns that name each record, for example the batch number; leave empty to compare whole rows",
     "synonyms": ["record id", "id", "batch", "batch number", "batch no", "lot", "lot number", "sample id",
                  "sample number", "document number", "document id", "record number", "unique id", "uid",
                  "test id", "result id"]},
    {"id": "ignore", "label": "Columns to leave out", "type": "columns", "input": "before", "multiple": True,
     "required": False, "help": "columns that are expected to differ, for example an export time stamp"},
    {"id": "renames", "label": "Columns renamed by the move", "type": "text", "required": False,
     "help": "old=new pairs separated by semicolons, for example: Lot=Batch number; Result=Value"},
    {"id": "compare", "label": "How to compare cells", "type": "select", "default": "exact", "required": False,
     "choices": [("exact", "Text must be identical"),
                 ("values", "Same value: 1.0 = 1, spaces at the ends ignored")],
     "help": "exact: the text of each cell must be identical; values: numbers that are equal count as the same"},
]

# A plain number: optional sign, no leading zeros (except a single 0 before the point), optional exponent.
# "1,0", "007", "1 000", "NaN" and "inf" are not numbers here and stay text.
_NUM = re.compile(r"[+-]?(?:(?:0|[1-9]\d*)(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?\Z")


# Already in canonical form (no sign "+", no exponent, no trailing zeros after the point): returned as it is.
_CANON = re.compile(r"-?(?:0|[1-9]\d*)(?:\.\d*[1-9])?\Z")


def number_key(s: str) -> str:
    """The text itself (spaces at the ends removed), or for a plain number one exact canonical form, so that equal
    numbers compare equal: "1.0", "1", "+1" and "1e0" all give "1"; "1e3" gives "1000". No rounding: every decimal
    digit is kept. Very large or small exponents keep the form "<digits>e<exponent>"."""
    t = s.strip()
    if not t or t[0] not in "+-.0123456789":
        return t
    if len(t) <= 30 and t != "-0" and _CANON.match(t):
        return t
    if not _NUM.match(t):
        return t
    try:
        sign, digits, exp = Decimal(t).as_tuple()
    except (InvalidOperation, ValueError):  # pragma: no cover - the pattern only lets plain numbers through
        return t
    ds = "".join(map(str, digits)).lstrip("0")
    if not ds:
        return "0"
    d = ds.rstrip("0")
    e = exp + len(ds) - len(d)
    neg = "-" if sign else ""
    if e > 30 or e < -30:
        return f"{neg}{d}e{e}"
    if e >= 0:
        return neg + d + "0" * e
    if len(d) > -e:
        return f"{neg}{d[:e]}.{d[e:]}"
    return f"{neg}0.{'0' * (-e - len(d))}{d}"


def _getter(idx):
    """A function that returns the cells at positions idx as a tuple (also for zero or one position)."""
    idx = list(idx)
    if not idx:
        return lambda r: ()
    if len(idx) == 1:
        i = idx[0]
        return lambda r: (r[i],)
    return itemgetter(*idx)


def _parse_renames(text: str, before_cols, after_cols) -> dict:
    """{old name (before): new name (after)} from "old=new; old2=new2"."""
    out = {}
    for piece in re.split(r"[;\n]", text or ""):
        piece = piece.strip()
        if not piece:
            continue
        if piece.count("=") != 1:
            raise ToolProblem(f"Renames: {piece!r} is not in the form old=new. Separate pairs with semicolons.")
        old, new = (x.strip() for x in piece.split("="))
        if not old or not new:
            raise ToolProblem(f"Renames: {piece!r} needs a column name on both sides of '='.")
        if old not in before_cols:
            raise ToolProblem(f"Renames: there is no column {old!r} in the before file. Columns: {', '.join(before_cols)}")
        if new not in after_cols:
            raise ToolProblem(f"Renames: there is no column {new!r} in the after file. Columns: {', '.join(after_cols)}")
        if old in out:
            raise ToolProblem(f"Renames: {old!r} is given twice.")
        if new in out.values():
            raise ToolProblem(f"Renames: {new!r} is the new name of two columns.")
        out[old] = new
    return out


def _dataset_fingerprint(rows, cols, idx, canon=None, fixcols=()) -> str:
    """sha256 over the column names (sorted) and the sorted row fingerprints of those columns (in values mode a
    cell found in the dict `canon` is replaced by its canonical number). Equal fingerprints mean the same columns
    and the same rows, in any order."""
    order = sorted(range(len(cols)), key=lambda j: cols[j])
    get = _getter([idx[j] for j in order])
    sha = hashlib.sha256
    # only the columns that hold a number written in a non-canonical way are passed through canon
    fix = [n for n, j in enumerate(order) if idx[j] in fixcols] if canon else []
    if not fix:
        fps = sorted(sha("\x1f".join(get(r)).encode("utf-8")).hexdigest() for r in rows)
    else:
        def row(r):
            v = list(get(r))
            for n in fix:
                v[n] = canon.get(v[n], v[n])
            return "\x1f".join(v)
        fps = sorted(sha(row(r).encode("utf-8")).hexdigest() for r in rows)
    h = hashlib.sha256()
    h.update(("columns:" + "\x1f".join(cols[j] for j in order) + "\n").encode("utf-8"))
    for fp in fps:
        h.update(fp.encode("ascii") + b"\n")
    return h.hexdigest()


def _n(count: int, one: str, many: str | None = None) -> str:
    return f"{count} {one if count == 1 else (many or one + 's')}"


def run(inputs: dict, options: dict) -> Report:
    rep = Report(COMMAND, TITLE)
    rep.options(options)
    tb = table_of(rep, "before", inputs["before"][0])
    ta = table_of(rep, "after", inputs["after"][0])
    bcols, acols = tb["columns"], ta["columns"]
    rows_b, rows_a = tb["rows"], ta["rows"]
    mode = options.get("compare") or "exact"
    key = list(options.get("key") or [])
    ignore_in = list(options.get("ignore") or [])

    # ---- column names: renames, ignore, key -----------------------------------------------------------------
    renames = _parse_renames(options.get("renames") or "", bcols, acols)
    back = {new: old for old, new in renames.items()}
    amapped = [back.get(c, c) for c in acols]  # after columns under their before names
    for old, new in renames.items():
        if old in acols and old not in back:
            raise ToolProblem(f"Renames: {old!r} is still a column in the after file, so it cannot also have been "
                              f"renamed to {new!r}.")
    if len(set(amapped)) != len(amapped):
        dup = sorted({c for c in amapped if amapped.count(c) > 1})
        raise ToolProblem(f"Renames: after renaming, the after file would have two columns named {', '.join(map(repr, dup))}.")
    bset, aset = set(bcols), set(amapped)

    ignore = []
    for c in ignore_in:
        if c in bset:
            name = c
        elif c in acols:
            name = back.get(c, c)
        else:
            raise ToolProblem(f"Columns to leave out: there is no column {c!r} in either file. Before: "
                              f"{', '.join(bcols)}. After: {', '.join(acols)}")
        if name not in ignore:
            ignore.append(name)
    iset = set(ignore)

    for c in key:
        if c not in bset:
            raise ToolProblem(f"Record key: there is no column {c!r} in the before file. Columns: {', '.join(bcols)}")
        if c not in aset:
            raise ToolProblem(f"Record key: the column {c!r} is not in the after file. If the move renamed it, add "
                              f"it to the renames (old=new). Columns after: {', '.join(acols)}")
        if c in iset:
            raise ToolProblem(f"Record key: {c!r} cannot be both the key and a column to leave out.")
    if len(set(key)) != len(key):
        raise ToolProblem("Record key: a column is named twice.")

    bidx = {c: i for i, c in enumerate(bcols)}
    aidx = {c: i for i, c in enumerate(amapped)}
    common = [c for c in bcols if c in aset and c not in iset]  # in before order
    compare_cols = [c for c in common if c not in key]
    lost = [c for c in bcols if c not in aset and c not in iset]
    added = [acols[i] for i, c in enumerate(amapped) if c not in bset and c not in iset]

    # columns that had values before and have none after
    now_empty = []
    for c in common:
        col = list(map(itemgetter(bidx[c]), rows_b))
        filled = len(col) - col.count("")
        if filled and not any(map(itemgetter(aidx[c]), rows_a)):
            now_empty.append((c, filled))
    if now_empty:  # a column emptied by the move is reported once (Columns), not again in every record
        gone = {c for c, _ in now_empty}
        compare_cols = [c for c in compare_cols if c not in gone]
        rep.note("Columns that are now empty are reported once under Columns and left out of the record-by-record "
                 "comparison, so they do not make every record look changed.")

    # ---- comparison helpers ---------------------------------------------------------------------------------
    # Cells are compared on their text first (fast). In "values" mode only cells whose text differs are compared
    # again as numbers, so the files are never copied.
    if mode == "values":
        canon = {}  # only the texts that change: numbers not written in canonical form
        plain = set()  # texts already checked that stay as they are
        fix_b, fix_a = set(), set()  # columns (by position) that hold such a text
        for rows, fix in ((rows_b, fix_b), (rows_a, fix_a)):
            for j in range(len(rows[0]) if rows else 0):
                for v in set(map(itemgetter(j), rows)) - plain:
                    if v in canon:
                        fix.add(j)
                        continue
                    k = number_key(v)
                    if k != v:
                        canon[v] = k
                        fix.add(j)
                    else:
                        plain.add(v)
        cget = canon.get

        def norm(g):
            if not canon:
                return g
            return lambda r: tuple(cget(x, x) for x in g(r))

        def same(p, q):
            return p == q or cget(p, p) == cget(q, q)
    else:
        canon, fix_b, fix_a = None, (), ()

        def norm(g):
            return g

        def same(p, q):
            return p == q

    # ---- dataset fingerprints --------------------------------------------------------------------------------
    fcols_b = [c for c in bcols if c not in iset]
    fcols_a = [c for c in amapped if c not in iset]
    fp_b = _dataset_fingerprint(rows_b, fcols_b, [bidx[c] for c in fcols_b], canon, fix_b)
    fp_a = _dataset_fingerprint(rows_a, fcols_a, [aidx[c] for c in fcols_a], canon, fix_a)

    vb = _getter([bidx[c] for c in compare_cols])
    va = _getter([aidx[c] for c in compare_cols])
    nvb, nva = norm(vb), norm(va)
    missing, added_rows, changed_rows, per_col = [], [], [], Counter()
    n_missing = n_added = n_changed = n_cells = 0
    format_only = 0  # values mode: cells equal only as numbers; exact mode: changed cells that are equal numbers
    dup_rows, order_text = [], None
    show = 1000

    if key:
        rkb = _getter([bidx[c] for c in key])
        rka = _getter([aidx[c] for c in key])
        kb, ka = norm(rkb), norm(rka)
        first_b, dups_b = {}, {}
        for i, r in enumerate(rows_b):
            k = kb(r)
            if k in first_b:
                dups_b.setdefault(k, [first_b[k]]).append(i)
            else:
                first_b[k] = i
        first_a, dups_a = {}, {}
        for i, r in enumerate(rows_a):
            k = ka(r)
            if k in first_a:
                dups_a.setdefault(k, [first_a[k]]).append(i)
            else:
                first_a[k] = i
        if rows_b:
            if all(not any(k) for k in first_b):
                raise ToolProblem(f"Record key: the key column(s) {', '.join(key)} are empty in every row of the "
                                  "before file. Choose another key, or leave the key empty to compare whole rows.")
            shared = sum(len(g) for g in dups_b.values())
            if shared * 2 > len(rows_b):  # most rows share their key: the key does not name records
                raise ToolProblem(f"Record key: {', '.join(key)} does not name each record: {shared} of the "
                                  f"{len(rows_b)} rows in the before file share their key value with another row. "
                                  "Choose a key with one value per record (add a second column if needed), or leave "
                                  "the key empty to compare whole rows.")
        dupkeys = set(dups_b) | set(dups_a)

        def group_rows(k, first, dups):
            if k in dups:
                return dups[k]
            return [first[k]] if k in first else []

        for k, i in first_b.items():
            if k in dupkeys:
                continue
            j = first_a.get(k)
            if j is None:
                n_missing += 1
                if len(missing) < show:
                    missing.append(list(rkb(rows_b[i])) + [i + 1, ""])
                continue
            xb, xa = vb(rows_b[i]), va(rows_a[j])
            if xb == xa:
                continue
            diff = []
            for col, p, q in zip(compare_cols, xb, xa):
                if p != q:
                    if same(p, q):
                        format_only += 1
                    else:
                        diff.append((col, p, q))
            if not diff:
                continue
            n_changed += 1
            kshow = list(rkb(rows_b[i]))
            for col, p, q in diff:
                n_cells += 1
                per_col[col] += 1
                if mode == "exact" and number_key(p) == number_key(q):
                    format_only += 1
                if len(changed_rows) < show:
                    changed_rows.append(kshow + [col, p, q])
        for k, j in first_a.items():
            if k in first_b or k in dupkeys:
                continue
            n_added += 1
            if len(added_rows) < show:
                added_rows.append(list(rka(rows_a[j])) + [j + 1, ""])
        # keys used more than once: compare the whole rows of each such key as a bag
        why = "key used more than once; whole rows compared"
        dup_order = [k for k in first_b if k in dupkeys] + [k for k in first_a if k in dupkeys and k not in first_b]
        for k in dup_order:
            gb, ga = group_rows(k, first_b, dups_b), group_rows(k, first_a, dups_a)
            kshow = list(rkb(rows_b[gb[0]])) if gb else list(rka(rows_a[ga[0]]))
            dup_rows.append(kshow + [len(gb), len(ga)])
            left = Counter(nva(rows_a[j]) for j in ga)
            for i in gb:
                t = nvb(rows_b[i])
                if left[t]:
                    left[t] -= 1
                else:
                    n_missing += 1
                    if len(missing) < show:
                        missing.append(list(rkb(rows_b[i])) + [i + 1, why])
            left = Counter(nvb(rows_b[i]) for i in gb)
            for j in ga:
                t = nva(rows_a[j])
                if left[t]:
                    left[t] -= 1
                else:
                    n_added += 1
                    if len(added_rows) < show:
                        added_rows.append(list(rka(rows_a[j])) + [j + 1, why])
        seq_b = [k for k in first_b if k in first_a and k not in dupkeys]
        seq_a = [k for k in first_a if k in first_b and k not in dupkeys]
        if seq_b != seq_a:
            at = next(n for n, (p, q) in enumerate(zip(seq_b, seq_a)) if p != q)
            k = seq_b[at]
            order_text = (f"The records are in a different order after the move. The first difference: record "
                          f"{' | '.join(rkb(rows_b[first_b[k]]))} is data row {first_b[k] + 1} before and data row "
                          f"{first_a[k] + 1} after. Order alone does not count as a difference.")
    else:
        # whole rows as bags: identical text first, then (values mode) equal numbers among the rows left over
        left = Counter(map(va, rows_a))
        un_b = []
        for i, r in enumerate(rows_b):
            t = vb(r)
            if left[t]:
                left[t] -= 1
            else:
                un_b.append(i)
        left = Counter(map(vb, rows_b))
        un_a = []
        for j, r in enumerate(rows_a):
            t = va(r)
            if left[t]:
                left[t] -= 1
            else:
                un_a.append(j)
        if mode == "values" and un_b and un_a:
            left = Counter(nva(rows_a[j]) for j in un_a)
            still_b = []
            for i in un_b:
                t = nvb(rows_b[i])
                if left[t]:
                    left[t] -= 1
                    format_only = -1  # rows equal only as numbers; not counted per cell without a key
                else:
                    still_b.append(i)
            left = Counter(nvb(rows_b[i]) for i in un_b)
            still_a = []
            for j in un_a:
                t = nva(rows_a[j])
                if left[t]:
                    left[t] -= 1
                else:
                    still_a.append(j)
            un_b, un_a = still_b, still_a
        n_missing, n_added = len(un_b), len(un_a)
        missing = [[i + 1] + list(vb(rows_b[i])) for i in un_b[:show]]
        added_rows = [[j + 1] + list(va(rows_a[j])) for j in un_a[:show]]
        if not n_missing and not n_added:
            at = next((n for n, (p, q) in enumerate(zip(rows_b, rows_a))
                       if vb(p) != va(q) and not all(map(same, vb(p), va(q)))), None)
            if at is not None:
                order_text = (f"The rows are in a different order after the move (first difference at data row "
                              f"{at + 1}). Order alone does not count as a difference.")

    # ---- tiles ----------------------------------------------------------------------------------------------
    def st(n, bad="fail"):
        return bad if n else "pass"

    rep.tile("Rows before", len(rows_b))
    rep.tile("Rows after", len(rows_a), "pass" if len(rows_a) == len(rows_b) else "fail")
    word = "records" if key else "rows"
    rep.tile(f"{word.capitalize()} missing after the move", n_missing, st(n_missing),
             None if key else "whole rows compared (no key)")
    rep.tile(f"{word.capitalize()} added", n_added, st(n_added))
    if key:
        cells = _n(n_cells, "cell") + (" differs" if n_cells == 1 else " differ")
        rep.tile("Records changed", n_changed, st(n_changed), cells if n_cells else None)
    else:
        rep.tile("Records changed", "-", "info", "needs a record key; changed rows show as missing plus added")
    rep.tile("Columns lost", len(lost), st(len(lost)))
    rep.tile("Columns added", len(added), st(len(added), "warn"))
    rep.tile("Columns now empty", len(now_empty), st(len(now_empty)))

    # ---- sections -------------------------------------------------------------------------------------------
    col_rows = []
    added_norm = {norm_header(c): c for c in added}
    for c in lost:
        hint = added_norm.get(norm_header(c))
        col_rows.append([c, "lost", "In the before file only." + (f" It may be the added column {hint!r}: if the "
                                                                   "move renamed it, add it to the renames." if hint else "")])
    for c in added:
        col_rows.append([c, "added", "In the after file only."])
    for old, new in renames.items():
        col_rows.append([old, "renamed", f"Now called {new!r} (from the renames option)."])
    for c, filled in now_empty:
        col_rows.append([c, "now empty", f"Had values in {_n(filled, 'row')} before, none after. This often means "
                         "metadata or audit trail fields were dropped by the move."])
    for c in ignore:
        col_rows.append([c, "left out", "Not compared (columns to leave out)."])
    col_status = "fail" if lost or now_empty else "warn" if added else "pass"
    rep.section("Columns", f"{len(common)} columns are compared"
                + (f", including the key {', '.join(key)}" if key else "") + "."
                + ("" if col_rows else " No column was lost, added, renamed or emptied."),
                columns=["Column", "Change", "Detail"] if col_rows else None, rows=col_rows or None, status=col_status)

    kcols = list(key)
    if key:
        if dup_rows:
            rep.section("Duplicate keys", f"{_n(len(dup_rows), 'key value')} are used by more than one row in the "
                        "before or after file, so these rows cannot be matched one to one. Their whole rows were "
                        "compared instead: each row before needs an identical row after with the same key. Rows "
                        "that do not match show as missing and added. Check why a record key is not unique.",
                        columns=kcols + ["Rows before", "Rows after"], rows=dup_rows, status="warn")
        else:
            rep.section("Duplicate keys", "Every key value is used once in each file.", status="pass")

    def table(title, text_none, text_some, n, rows, cols, status_bad):
        s = rep.section(title, text_some if n else text_none, columns=cols if n else None, rows=rows if n else None,
                        status=status_bad if n else "pass")
        if n:
            s["rows_total"] = n
        return s

    if key:
        table("Records missing after the move", "Every record before the move is in the after file.",
              f"{_n(n_missing, 'record')} from the before file {'is' if n_missing == 1 else 'are'} not in the after "
              "file. Data row 1 is the first row under the column names.",
              n_missing, missing, kcols + ["Data row before", "Note"], "fail")
        table("Records added", "No record was added by the move.",
              f"{_n(n_added, 'record')} in the after file {'was' if n_added == 1 else 'were'} not in the before file.",
              n_added, added_rows, kcols + ["Data row after", "Note"], "fail")
        table("Changed values", "Every value of every matched record is the same.",
              f"{_n(n_cells, 'cell')} in {_n(n_changed, 'record')} {'differs' if n_cells == 1 else 'differ'}. "
              "Values are shown as they are in the files.",
              n_cells, changed_rows, kcols + ["Column", "Value before", "Value after"], "fail")
        if per_col:
            matched = sum(1 for k in first_b if k in first_a and k not in dupkeys)
            rep.section("Changes per column", f"How many of the {matched} matched records changed in each column.",
                        columns=["Column", "Records changed", "Share of matched records"],
                        rows=[[c, per_col[c], f"{100.0 * per_col[c] / matched:.1f}%"]
                              for c in compare_cols if per_col[c]], status="fail")
    else:
        table("Rows missing after the move", "Every row before the move has an identical row in the after file.",
              f"{_n(n_missing, 'row')} from the before file {'has' if n_missing == 1 else 'have'} no identical row "
              "in the after file. Without a record key a changed row shows here and again under rows added. Choose a "
              "key to see the changed cells.", n_missing, missing, ["Data row before"] + compare_cols, "fail")
        table("Rows added", "No row was added by the move.",
              f"{_n(n_added, 'row')} in the after file {'has' if n_added == 1 else 'have'} no identical row in the "
              "before file.", n_added, added_rows, ["Data row after"] + compare_cols, "fail")

    rep.section("Order", order_text or ("The rows are in the same order." if (rows_b or rows_a) else "No rows."),
                status="info")

    same_fp = fp_b == fp_a
    rep.section("Dataset fingerprint",
                "SHA-256 over the column names (sorted) and the sorted fingerprints of every row, after leaving out "
                "and renaming columns and using the chosen comparison mode. Equal fingerprints mean the same columns "
                "and the same rows, in any order. Keep them with the move record: a later export can be checked "
                "against them. The two fingerprints are " + ("equal." if same_fp else "different."),
                columns=["File", "Rows", "Columns", "SHA-256"],
                rows=[["before: " + tb["name"], len(rows_b), len(fcols_b), fp_b],
                      ["after: " + ta["name"], len(rows_a), len(fcols_a), fp_a]],
                status="pass" if same_fp else "fail" if (n_missing or n_added or n_changed or lost or now_empty) else "warn")

    # ---- notes ----------------------------------------------------------------------------------------------
    if mode == "values":
        rep.note("Comparison mode: values. Numbers that are equal count as the same (1.0 = 1, 1e3 = 1000). Numbers "
                 "with leading zeros (007) or a decimal comma (1,0) are compared as text.")
        if format_only > 0:
            rep.note(f"{_n(format_only, 'cell')} differ only in how a number is written; they count as the same "
                     "in this mode. The exact mode would show them.")
        elif format_only < 0:
            rep.note("Some cells differ only in how a number is written; they count as the same in this mode. The "
                     "exact mode would show them.")
    else:
        rep.note("Comparison mode: exact. The text of each cell must be identical.")
        if format_only:
            rep.note(f"{_n(format_only, 'changed cell')} hold the same number written differently (for example 1.0 "
                     "and 1). The 'values' mode treats those as the same; decide which is right for this move.")
    rep.note("Spaces at the ends of cells are removed when the files are read, in both modes.")
    rep.note("Dates and times are compared as text: 2026-03-01 and 01/03/2026 count as different. Export both "
             "files with the same date format.")
    if ignore:
        rep.note(f"Left out of the comparison: {', '.join(ignore)}. Differences in these columns are not checked.")
    if [c for c in bcols if c in aset and c not in iset] != [c for c in amapped if c in bset and c not in iset]:
        rep.note("The columns are in a different order after the move. This does not count as a difference.")
    rep.note("Background (drafts): the July 2025 consultation draft of the revised EU GMP Annex 11 asks for evidence "
             "that data are complete and unchanged after a transfer (section 10.2) or a migration (10.3), and for "
             "integrity to be verified, for example by checksum, before data are deleted (17.2). The final text may "
             "differ.")

    # ---- verdict --------------------------------------------------------------------------------------------
    problems = []
    if n_missing:
        problems.append(_n(n_missing, "record" if key else "row") + " missing")
    if n_added:
        problems.append(_n(n_added, "record" if key else "row") + " added")
    if n_changed:
        problems.append(_n(n_changed, "record") + " changed")
    if lost:
        problems.append(_n(len(lost), "column") + " lost")
    if now_empty:
        problems.append(_n(len(now_empty), "column") + " now empty")
    if problems:
        rep.verdict("fail", "The data changed in the move: " + ", ".join(problems) + ". Review each difference "
                    "before the old data are deleted.")
    elif not rows_b:
        rep.verdict("warn", "The before file has no data rows, so there was nothing to compare.")
    elif added:
        rep.verdict("warn", f"Every record and value matches, but the after file has {_n(len(added), 'new column')}: "
                    f"{', '.join(added)}. Check that this is expected.")
    else:
        extra = []
        if order_text:
            extra.append("The row order differs, which does not count as a difference.")
        if ignore:
            extra.append(f"{_n(len(ignore), 'column')} left out of the comparison.")
        if renames:
            extra.append(f"{_n(len(renames), 'column')} renamed as listed.")
        rep.verdict("pass", ("Every record and value matches." if key else "Every row matches.")
                    + "".join(" " + x for x in extra))
        if dup_rows:
            rep.note(f"All rows match, but {_n(len(dup_rows), 'key value')} are used more than once in the files.")
    return rep
