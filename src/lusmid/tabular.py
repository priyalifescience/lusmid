"""Read one table (CSV, Excel or Parquet export) into column names and text rows, for the review tools.

Shared by lusmid.tools (data move check, audit trail review, test data check, exchange package). Cells become text:
Excel dates as ISO dates or date-times, whole numbers without ".0", everything else as written. Reading never
changes a value it cannot represent: a cell that is a float stays its Python repr, so two exports can be compared
exactly.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import io

from .qms_import import ImportProblem, headers, read_export


class TableProblem(ValueError):
    """The file cannot be read as a table; the message says why in plain words."""


def _text(v) -> str:
    if v is None:
        return ""
    if isinstance(v, _dt.datetime):
        return v.date().isoformat() if (v.hour, v.minute, v.second, v.microsecond) == (0, 0, 0, 0) else v.isoformat()
    if isinstance(v, (_dt.date, _dt.time)):
        return v.isoformat()
    if isinstance(v, float):
        return str(int(v)) if v.is_integer() and abs(v) < 1e15 else repr(v)
    return str(v).strip()


def _header_row(rows, limit: int = 25) -> int:
    """First row (in the first `limit`) with at least two filled cells and no more filled cells in the next row."""
    best = None
    for i, r in enumerate(rows[:limit]):
        n = sum(1 for c in r if c not in ("", None))
        if n >= 2:
            nxt = sum(1 for c in (rows[i + 1] if i + 1 < len(rows) else []) if c not in ("", None))
            if best is None or n > best[1]:
                best = (i, n)
            if nxt <= n:
                return i
    if best is None:
        raise TableProblem("No header row was found: the file needs a row of column names.")
    return best[0]


def read_table(data: bytes, filename: str = "", sheet: str | None = None, header_row: int | None = None) -> dict:
    """{"columns", "rows" (list of lists of text, as long as columns), "header_row" (1-based), "sheet", "sheets",
    "notes", "sha256", "size", "name"}. Raises TableProblem."""
    name = (filename or "").replace("\\", "/").split("/")[-1]
    out = {"name": name, "sha256": hashlib.sha256(data).hexdigest(), "size": len(data), "notes": [], "sheet": None,
           "sheets": []}
    if name.lower().endswith(".parquet") or data[:4] == b"PAR1":
        try:
            import pandas as pd
            df = pd.read_parquet(io.BytesIO(data))
        except Exception as e:  # pyarrow missing or a damaged file
            raise TableProblem(f"This Parquet file could not be read ({type(e).__name__}).") from e
        cols = [str(c) for c in df.columns]
        rows = [[_text(None if (v is None or (isinstance(v, float) and v != v)) else v) for v in r]
                for r in df.astype(object).itertuples(index=False, name=None)]
        out.update(columns=cols, rows=rows, header_row=1)
        return out
    try:
        ex = read_export(data, name, sheet)
    except ImportProblem as e:
        raise TableProblem(str(e)) from e
    rows = ex["rows"]
    if not rows:
        raise TableProblem("The file is empty.")
    hr = _header_row(rows) if header_row in (None, "") else int(header_row)
    if hr >= len(rows):
        raise TableProblem("The header row is past the end of the file.")
    cols = headers(rows, hr)
    body = []
    for r in rows[hr + 1:]:
        if not any(c not in ("", None) for c in r):
            continue
        t = [_text(c) for c in r[:len(cols)]]
        body.append(t + [""] * (len(cols) - len(t)))
    out.update(columns=cols, rows=body, header_row=hr + 1, sheet=ex["sheet"], sheets=ex["sheets"], notes=ex["notes"])
    extra = sum(1 for r in rows[hr + 1:] if any(c not in ("", None) for c in r[len(cols):]))
    if extra:
        out["notes"].append(f"{extra} rows have values to the right of the last named column; those values were ignored.")
    return out


def column_index(table: dict, name: str | None):
    if not name:
        return None
    try:
        return table["columns"].index(name)
    except ValueError:
        raise TableProblem(f"There is no column {name!r}. Columns: {', '.join(table['columns'])}") from None


def row_fingerprint(values) -> str:
    """sha256 of a row's values (unit separator between cells), the same in CLI and browser."""
    return hashlib.sha256("\x1f".join(values).encode("utf-8")).hexdigest()
