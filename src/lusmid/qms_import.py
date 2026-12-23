"""Turn a document-list export from any eQMS (CSV or Excel report) into the LUSMID QMS index (R13-10, R13-10a).

The site exports its controlled-document list from its own eQMS (a standard report: document number, version,
status, dates). This module maps the export's columns to the 10 columns of qms_index.csv, the same way every
time, and records how it did so. It never connects to an eQMS, needs no password and changes no value it cannot
read with certainty: an unclear date, an unknown status word or a duplicate ID stops the conversion with a list of
the rows to fix, so no partial index is ever written.

The mapping is kept in a small JSON file (a "mapping profile"). Re-using the same profile on next month's export
gives the same result, and its sha256 is written into the metadata file, so the site can validate the export
interface once (export report + this tool version + this profile) and cite that validation report as
export_interface_ref (R13-10a).

Used by `lusmid qms-import` and by the browser checker (worker.js). Pure Python apart from openpyxl for Excel.
"""
from __future__ import annotations

import csv
import datetime as _dt
import hashlib
import io
import json
import re
import unicodedata

from . import __version__

PROFILE_FORMAT = "lusmid-qms-mapping/0.1"
INDEX_COLUMNS = ("ref_id", "system", "document_id", "version", "status", "effective_from", "effective_to",
                 "approved_at", "sha256", "bound_sha256")  # R13-10, same order as checks.p2_gmp_l1.QMS_COLUMNS
EXTRA_COLUMNS = ("title", "source_status")  # further columns are allowed (R13-10); kept for the reader
OUT_COLUMNS = INDEX_COLUMNS + EXTRA_COLUMNS

# Fields a column of the export can be mapped to. version_major/version_minor are joined as "major.minor"
# (systems that keep them apart, such as Veeva Vault) when no single version column is mapped.
FIELDS = ("ref_id", "document_id", "title", "version", "version_major", "version_minor", "status",
          "effective_from", "effective_to", "approved_at", "sha256", "bound_sha256")
REQUIRED = ("document_id", "status")  # plus a version (version, or version_major)

FIELD_LABEL = {
    "ref_id": "Pointer ID (ref_id)", "document_id": "Document number", "title": "Title",
    "version": "Version or revision", "version_major": "Major version", "version_minor": "Minor version",
    "status": "Status", "effective_from": "Effective date", "effective_to": "End date (superseded, obsolete)",
    "approved_at": "Approval date", "sha256": "File checksum (SHA-256)",
    "bound_sha256": "Package checksums cited (bound_sha256)",
}

# Header synonyms, compared after normalising (lower case, accents and punctuation removed). Most common first.
SYNONYMS = {
    "ref_id": ["ref id", "ref_id", "pointer id", "lusmid ref id", "reference id"],
    "document_id": ["document number", "document no", "doc number", "doc no", "document id", "doc id", "document #",
                    "doc #", "document_number__v", "external_id__v", "external id", "infocard number", "number", "sop number", "sop no", "document code",
                    "doc code", "reference number", "reference", "control number", "record id", "id"],
    "title": ["title", "document title", "document name", "title__v", "name__v", "name", "description", "subject"],
    "version": ["version", "published revision", "current revision", "revision", "rev", "version number", "revision number", "rev no", "rev.", "version no",
                "issue", "issue number", "edition", "document version", "version label", "version__v"],
    "version_major": ["major version", "major version number", "major_version_number__v", "major"],
    "version_minor": ["minor version", "minor version number", "minor_version_number__v", "minor"],
    "status": ["status", "document status", "lifecycle state", "state", "status__v", "lifecycle status",
               "approval status", "workflow status", "stage", "phase", "current status"],
    "effective_from": ["effective date", "effective from", "date effective", "effective", "release date",
                       "released date", "issue date", "issued date", "date issued", "go live date",
                       "effective_date__v", "effectivedate", "released on", "revision date", "publication date", "active date", "approved effective date", "start date",
                       "valid from", "in force from"],
    "effective_to": ["superseded date", "obsolete date", "expiry date", "expiration date", "expires",
                     "retired date", "withdrawn date", "effective to", "end date", "valid to", "valid until",
                     "inactive date", "effective until", "obsolete_date__v", "superseded_date__v", "archive date", "archived date"],
    "approved_at": ["approval date", "approved date", "date approved", "approved on", "approved at",
                    "final approval date", "approvaldate", "approved_date__v", "completion date", "signed date",
                    "signature date", "sign off date", "authorised date", "authorized date", "approved"],
    "sha256": ["sha256", "sha 256", "sha256 checksum", "file sha256", "sha256 hash"],  # never a plain "Checksum":
    # Veeva Vault's checksum is MD5 (md5checksum__v); no eQMS researched exports SHA-256 (23 Dec 2026)
    "bound_sha256": ["bound sha256", "bound_sha256", "cited sha256", "package sha256", "package fingerprint"],
}

# QMS status words -> index status. Only effective/approved/current/active count as "in force" in LUSMID
# (level2.ACTIVE); every other value, and every unknown word, is treated as not in force.
STATUS_WORDS = {
    "effective": "effective", "current": "effective", "released": "effective", "active": "effective",
    "issued": "effective", "in force": "effective", "in use": "effective", "live": "effective",
    "published": "effective", "valid": "effective", "current effective": "effective", "effective current": "effective",
    "steady": "effective", "pre expire": "effective", "for retirement": "effective",
    "approved": "approved", "approved effective": "effective",
    "superseded": "superseded", "replaced": "superseded", "previous version": "superseded", "historical": "superseded",
    "obsolete": "obsolete", "obsoleted": "obsolete", "retired": "obsolete", "withdrawn": "obsolete",
    "inactive": "obsolete", "archived": "obsolete", "expired": "obsolete", "discontinued": "obsolete",
    "cancelled": "cancelled", "canceled": "cancelled", "rejected": "draft", "voided": "cancelled",
    "void": "cancelled", "deleted": "cancelled",
    "inwork": "draft", "wip": "draft", "underreview": "in_review",
    "denied": "draft", "rejected by approver": "draft", "approval declined": "draft", "in work": "draft",
    "work in progress": "draft", "initial": "draft",
    "draft": "draft", "new": "draft", "in draft": "draft", "draft in progress": "draft", "in progress": "draft",
    "in revision": "draft", "under revision": "draft", "revision": "draft", "checked out": "draft",
    "in review": "in_review", "under review": "in_review", "review": "in_review", "in approval": "in_review",
    "pending approval": "in_review", "awaiting approval": "in_review", "for approval": "in_review",
    "routing": "in_review", "in workflow": "in_review", "submitted": "in_review", "for review": "in_review",
    "pending": "in_review", "collaboration": "in_review",
    "pending effective": "pending_effective", "approved pending effective": "pending_effective",
    "approved not effective": "pending_effective", "awaiting effective": "pending_effective",
    "scheduled": "pending_effective", "pending release": "pending_effective", "awaiting training": "pending_effective",
    "pending training": "pending_effective", "training": "pending_effective", "awaiting release": "pending_effective",
    "pre release": "pending_effective", "prerelease": "pending_effective",
}
INDEX_STATUSES = ("effective", "approved", "superseded", "obsolete", "cancelled", "draft", "in_review",
                  "pending_effective")

MONTHS = {m: i + 1 for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct",
                                          "nov", "dec"))}
MONTHS.update({"sept": 9, "june": 6, "july": 7, "march": 3, "april": 4, "january": 1, "february": 2,
               "august": 8, "september": 9, "october": 10, "november": 11, "december": 12})


class ImportProblem(ValueError):
    """The export cannot be read or converted; the message says why in plain words."""


# ---- reading the export -------------------------------------------------------------------------------------

def norm_header(h) -> str:
    s = unicodedata.normalize("NFKD", str(h if h is not None else "")).encode("ascii", "ignore").decode().strip()
    if not s.lower().endswith("__v"):  # camelCase names (currentStage, CreationDate) become words
        s = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", s)
    s = s.lower()
    if s.endswith("__v"):  # Veeva Vault API field names are kept as written
        return s
    s = re.sub(r"[^a-z0-9# ]+", " ", s.replace("_", " "))
    return re.sub(r"\s+", " ", s).strip()


def _cell(v):
    """Text of one cell. Excel numbers and dates are kept as Python objects (dates are unambiguous there)."""
    if v is None:
        return ""
    if isinstance(v, (_dt.datetime, _dt.date)):
        return v
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        return v  # kept as a number: a version such as 2.10 may have lost a zero; see convert()
    return str(v).strip()


def read_export(data: bytes, filename: str = "", sheet: str | None = None) -> dict:
    """Read a CSV or Excel export. Returns {"rows": [[cells]], "sheets": [...], "sheet": name, "encoding": ...,
    "delimiter": ..., "notes": [...]}. Raises ImportProblem for an unreadable file."""
    name = (filename or "").lower()
    notes = []
    if name.endswith((".xlsx", ".xlsm")) or data[:4] == b"PK\x03\x04":
        try:
            from openpyxl import load_workbook
        except ImportError as e:  # pragma: no cover - openpyxl ships with the browser checker
            raise ImportProblem("Reading Excel files needs the openpyxl package (pip install openpyxl), or save "
                                "the export as CSV.") from e
        try:
            wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        except Exception as e:
            raise ImportProblem("This Excel file could not be opened. It may be password-protected or damaged. "
                                "Open it in Excel and save it again as .xlsx or as CSV. (" + type(e).__name__ + ")") from e
        sheets = list(wb.sheetnames)
        use = sheet if sheet in sheets else None
        if sheet and not use:
            raise ImportProblem(f"There is no sheet named {sheet!r}. Sheets: {', '.join(sheets)}")
        if use is None:  # first sheet that has at least two filled rows
            for s in sheets:
                n = 0
                for row in wb[s].iter_rows(values_only=True):
                    if any(c not in (None, "") for c in row):
                        n += 1
                        if n >= 2:
                            break
                if n >= 2:
                    use = s
                    break
            use = use or sheets[0]
        rows = [[_cell(c) for c in row] for row in wb[use].iter_rows(values_only=True)]
        wb.close()
        return {"rows": _trim(rows), "sheets": sheets, "sheet": use, "encoding": None, "delimiter": None,
                "notes": notes}
    if name.endswith(".xls"):
        raise ImportProblem("Old .xls files cannot be read. In Excel use File, Save As, and choose Excel Workbook "
                            "(.xlsx) or CSV.")
    text = None
    for enc in ("utf-8-sig", "utf-16"):
        try:
            text = data.decode(enc)
            if enc == "utf-16" and not data[:2] in (b"\xff\xfe", b"\xfe\xff"):
                text = None
                continue
            encoding = enc
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        text, encoding = data.decode("cp1252", errors="replace"), "cp1252"
        notes.append("The file is not UTF-8; it was read as Windows-1252 (Western European). Check accented "
                     "letters in titles. Export as UTF-8 CSV if your eQMS offers it.")
    if "\x00" in text:
        raise ImportProblem("This does not look like a CSV or Excel export (it holds binary data).")
    sample = text[:8192]
    try:
        delim = csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
    except csv.Error:
        delim = max(",;\t|", key=lambda d: sample.count(d))
    try:
        rows = [[c.strip() for c in r] for r in csv.reader(io.StringIO(text), delimiter=delim)]
    except csv.Error as e:
        raise ImportProblem(f"The CSV file could not be read: {e}") from e
    return {"rows": _trim(rows), "sheets": [], "sheet": None, "encoding": encoding, "delimiter": delim,
            "notes": notes}


def _trim(rows):
    out = [r for r in rows]
    while out and not any(c not in ("", None) for c in out[-1]):
        out.pop()
    return out


def find_header(rows, limit: int = 25) -> int:
    """Index of the header row: reports often start with a title, a date and blank lines. The header is the first
    row (in the first `limit`) whose cells match the most known column names; ties go to the earliest row."""
    best, best_i = -1, None
    known = {norm_header(s) for syn in SYNONYMS.values() for s in syn}
    for i, r in enumerate(rows[:limit]):
        cells = [norm_header(c) for c in r if isinstance(c, str) and c.strip()]
        if len(cells) < 2:
            continue
        score = sum(1 for c in cells if c in known)
        if score > best:
            best, best_i = score, i
    if best_i is None or best <= 0:
        for i, r in enumerate(rows):
            if sum(1 for c in r if c not in ("", None)) >= 2:
                return i
        raise ImportProblem("No header row was found: the file needs a row of column names.")
    return best_i


def headers(rows, header_row):
    hs, seen = [], {}
    for j, h in enumerate(rows[header_row]):
        h = str(h).strip() if h not in (None, "") else f"Column {j + 1}"
        if h in seen:
            seen[h] += 1
            h = f"{h} ({seen[h]})"
        else:
            seen[h] = 1
        hs.append(h)
    return hs


def suggest(cols) -> dict:
    """Suggest a mapping {field: column name} from the column names. Exact synonym matches win over partial ones;
    each column is used once."""
    normed = {c: norm_header(c) for c in cols}
    used, out = set(), {}
    dateish = {c for c in cols if re.search(r"\b(date|time|on|at)\b", normed[c])}
    for exact in (True, False):
        for f in FIELDS:
            if f in out:
                continue
            for syn in SYNONYMS.get(f, []):
                s = norm_header(syn)
                hit = [c for c in cols if c not in used
                       and not (not exact and c in dateish and f in ("document_id", "version", "version_major", "version_minor", "status", "title"))
                       and (normed[c] == s if exact else
                                                             (len(s) > 3 and re.search(r"\b" + re.escape(s) + r"\b", normed[c])))]
                if hit:
                    out[f] = hit[0]
                    used.add(hit[0])
                    break
    if "version" in out and ("version_major" in out or "version_minor" in out):
        out.pop("version_major", None)
        out.pop("version_minor", None)
    return out


# ---- values -------------------------------------------------------------------------------------------------

_OFFSET = re.compile(r"^(Z|[+-]\d{2}:\d{2})$")


def parse_date(v, order: str | None):
    """Return (date or datetime, problem). `order` is 'dmy', 'mdy' or 'ymd' for numeric dates such as 03/04/2026;
    None means the date must not be ambiguous. Times are kept; a time zone written in the cell is kept."""
    if isinstance(v, _dt.datetime):
        return (v if (v.hour, v.minute, v.second) != (0, 0, 0) else v.date()), None
    if isinstance(v, _dt.date):
        return v, None
    if isinstance(v, str) and re.fullmatch(r"\d{5}(\.\d+)?", v.strip()):
        v = float(v)
    if isinstance(v, float) and 20000 <= v < 80000:  # an Excel date stored as a plain number (1900 date system)
        d = _dt.datetime(1899, 12, 30) + _dt.timedelta(days=v)
        return (d if v % 1 else d.date()), None
    if isinstance(v, float):
        return None, f"{v!r} is a number, not a date"
    s = str(v).strip()
    if not s:
        return None, None
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2})(?:\.\d+)?)?\s*(Z|[+-]\d{2}:?\d{2})?)?$", s)
    if m:
        y, mo, d = int(m[1]), int(m[2]), int(m[3])
        return _mk(y, mo, d, m[4], m[5], m[6], m[7], s)
    t = None
    tm = re.search(r"[ T](\d{1,2}):(\d{2})(?::(\d{2}))?\s*(am|pm|AM|PM)?\s*(Z|UTC|GMT|[+-]\d{2}:?\d{2})?$", s)
    if tm:
        h = int(tm[1]) % 12 + (12 if (tm[4] or "").lower() == "pm" else 0) if tm[4] else int(tm[1])
        tz = tm[5]
        tz = "Z" if tz in ("UTC", "GMT") else tz
        t = (str(h), tm[2], tm[3], tz)
        s = s[:tm.start()].strip().rstrip(",")
    m = re.match(r"^(\d{1,2})[ \-./]([A-Za-z]{3,9})\.?[ \-./,]+(\d{2,4})$", s)  # 03-Apr-2026, 3 April 2026
    if m and m[2].lower() in MONTHS:
        return _mk(_year(m[3]), MONTHS[m[2].lower()], int(m[1]), *(t or (None,) * 4), raw=str(v))
    m = re.match(r"^([A-Za-z]{3,9})\.?[ \-./]+(\d{1,2})(?:st|nd|rd|th)?,?[ \-./]+(\d{2,4})$", s)  # Apr 3, 2026
    if m and m[1].lower() in MONTHS:
        return _mk(_year(m[3]), MONTHS[m[1].lower()], int(m[2]), *(t or (None,) * 4), raw=str(v))
    m = re.match(r"^(\d{4})[./](\d{1,2})[./](\d{1,2})$", s)  # 2026/04/03
    if m:
        return _mk(int(m[1]), int(m[2]), int(m[3]), *(t or (None,) * 4), raw=str(v))
    m = re.match(r"^(\d{1,2})[./\-](\d{1,2})[./\-](\d{2,4})$", s)  # 03/04/2026
    if m:
        a, b, y = int(m[1]), int(m[2]), _year(m[3])
        if order == "dmy" or (order is None and a > 12 >= b):
            d, mo = a, b
        elif order == "mdy" or (order is None and b > 12 >= a):
            mo, d = a, b
        elif order is None and a == b:
            d = mo = a
        elif order is None:
            return None, f"{v!r} could be day/month or month/day: choose the date order"
        else:
            return None, f"{v!r} does not match the date order {order}"
        return _mk(y, mo, d, *(t or (None,) * 4), raw=str(v))
    return None, f"{v!r} is not a date this tool can read"


def _year(s):
    y = int(s)
    return y + 2000 if y < 100 else y


def _mk(y, mo, d, h=None, mi=None, sec=None, tz=None, raw=None):
    try:
        day = _dt.date(y, mo, d)
    except ValueError:
        return None, f"{raw!r} is not a real date"
    if h is None:
        return day, None
    try:
        dt = _dt.datetime(y, mo, d, int(h), int(mi), int(sec or 0))
    except ValueError:
        return None, f"{raw!r} has an impossible time"
    if tz:
        tz = tz if tz == "Z" or ":" in tz else tz[:3] + ":" + tz[3:]
        return (dt, tz), None
    return dt, None


def fmt_date(v, offset: str | None, kind: str):
    """ISO text for the index. Dates stay dates. A date-time needs a time zone (RFC 3339): one written in the cell
    is kept; else the profile's utc_offset is added; without either the time is dropped (a note says so)."""
    if v is None:
        return "", None
    if isinstance(v, tuple):  # (datetime, tz from the cell)
        dt, tz = v
        return dt.strftime("%Y-%m-%dT%H:%M:%S") + ("+00:00" if tz == "Z" else tz), None
    if isinstance(v, _dt.datetime):
        if offset:
            return v.strftime("%Y-%m-%dT%H:%M:%S") + ("+00:00" if offset == "Z" else offset), None
        return v.date().isoformat(), f"{kind}: times without a time zone were cut to the date; give the site's UTC offset to keep them"
    return v.isoformat(), None


def fmt_version(v):
    """Version text. A version that Excel stored as a number may have lost a trailing zero (2.10 -> 2.1)."""
    if isinstance(v, float):
        return repr(v), "a version was stored as a number in Excel; a trailing zero may be lost (2.10 shows as 2.1). " \
                  "Set the version column to Text in the eQMS report, or export as CSV"
    return str(v).strip(), None


def _whole(v):
    """Major or minor version number: Excel stores 1 as 1.0."""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v if v is not None else "").strip()


def norm_status(word, extra: dict | None = None):
    """(index status, known?) for a QMS status word. Unknown words are kept (lower case) and never count as in force."""
    raw = str(word if word is not None else "").strip()
    key = re.sub(r"[^a-z0-9 ]+", " ", raw.lower())  # digits kept: some systems use numeric status codes (ISO 6060)
    key = re.sub(r"\s+", " ", key).strip()
    extra = {re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]+", " ", str(k).lower())).strip(): v for k, v in (extra or {}).items()}
    if key in extra:
        return extra[key], True
    if key in STATUS_WORDS:
        return STATUS_WORDS[key], True
    return key.replace(" ", "_"), False


# ---- the conversion -----------------------------------------------------------------------------------------

def default_profile(system: str = "", columns: dict | None = None) -> dict:
    return {"format": PROFILE_FORMAT, "system": system, "columns": dict(columns or {}), "header_row": None,
            "sheet": None, "date_order": None, "utc_offset": None, "ref_id_template": "{document_id}@{version}",
            "status_words": {}, "skip_statuses": [], "patterns": {}}


def check_profile(p: dict) -> list:
    errs = []
    if not isinstance(p, dict) or p.get("format") != PROFILE_FORMAT:
        return [f"not a LUSMID QMS mapping file (format must be {PROFILE_FORMAT!r})"]
    if not re.match(r"^[a-z0-9_-]+:\S+$", str(p.get("system") or "")):
        errs.append("system must look like scheme:id, for example eqms:QMS-01 (R13-10a source_system)")
    cols = p.get("columns") or {}
    bad = [k for k in cols if k not in FIELDS]
    if bad:
        errs.append(f"unknown fields in columns: {bad}")
    for f in REQUIRED:
        if not cols.get(f):
            errs.append(f"no column chosen for {FIELD_LABEL[f]}")
    if not (cols.get("version") or cols.get("version_major")):
        errs.append("no column chosen for the version")
    if p.get("date_order") not in (None, "", "dmy", "mdy", "ymd"):
        errs.append("date_order must be dmy, mdy or ymd")
    off = p.get("utc_offset")
    if off not in (None, "") and not _OFFSET.match(str(off)):
        errs.append("utc_offset must look like +01:00, -05:00 or Z")
    t = str(p.get("ref_id_template") or "")
    if "{document_id}" not in t and not cols.get("ref_id"):
        errs.append("ref_id_template must contain {document_id}")
    for f, rx in (p.get("patterns") or {}).items():
        if f not in ("document_id", "version"):
            errs.append(f"patterns may be given only for document_id and version, not {f!r}")
            continue
        try:
            if re.compile(rx).groups != 1:
                errs.append(f"the pattern for {f} must have exactly one group in brackets, for example ^(\\S+)")
        except re.error as e:
            errs.append(f"the pattern for {f} is not a valid regular expression: {e}")
    bad_st = [v for v in (p.get("status_words") or {}).values() if v not in INDEX_STATUSES]
    if bad_st:
        errs.append(f"status_words may map only to {list(INDEX_STATUSES)}; got {sorted(set(bad_st))}")
    return errs


def profile_sha256(p: dict) -> str:
    return hashlib.sha256(json.dumps(p, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def convert(export: dict, profile: dict, source_name: str = "", source_sha256: str = "") -> dict:
    """Convert a read export with a mapping profile. Returns {"ok", "rows", "csv", "errors", "warnings", "notes",
    "stats"}. When there is any error, ok is False and csv is empty: no partial index is written."""
    errs, warns, notes = [], [], list(export.get("notes") or [])
    orig_sha = profile_sha256(profile) if isinstance(profile, dict) else ""
    perr = check_profile(profile)
    if perr:
        return {"ok": False, "rows": [], "csv": "", "errors": perr, "warnings": [], "notes": notes, "stats": {}}
    rows = export["rows"]
    hr = profile.get("header_row")
    hr = find_header(rows) if hr in (None, "") else int(hr)
    if hr >= len(rows):
        return {"ok": False, "rows": [], "csv": "", "errors": ["the header row is past the end of the file"],
                "warnings": [], "notes": notes, "stats": {}}
    cols = headers(rows, hr)
    want = profile["columns"]
    missing = [f"{FIELD_LABEL.get(f, f)} -> {c!r}" for f, c in want.items() if c and c not in cols]
    if missing:
        return {"ok": False, "rows": [], "csv": "", "errors": ["these columns are not in the export: " + "; ".join(missing)
                + ". Columns found: " + ", ".join(cols)], "warnings": [], "notes": notes, "stats": {}}
    at = {f: cols.index(c) for f, c in want.items() if c}
    order, offset = profile.get("date_order") or None, profile.get("utc_offset") or None
    words = dict(profile.get("status_words") or {})
    approved_note = None
    if "status" in at and not any(re.sub(r"[^a-z]", "", str(k).lower()) == "approved" for k in words):
        found = {norm_status(r[at["status"]])[0] for r in rows[hr + 1:] if at["status"] < len(r) and
                 str(r[at["status"]]).strip().lower() != "approved"}
        has_approved = any(at["status"] < len(r) and str(r[at["status"]]).strip().lower() == "approved" for r in rows[hr + 1:])
        if has_approved and "effective" in found:
            words["approved"] = "pending_effective"
            approved_note = ("this export has both 'Approved' and effective rows, so 'Approved' was read as approved but "
                             "not yet effective (pending_effective, not in force). If your eQMS uses 'Approved' for "
                             "documents in force, set Approved to effective (status words table, or --status Approved=effective)")
    profile = dict(profile, status_words=words)
    skip = {norm_status(s, profile.get("status_words"))[0] for s in profile.get("skip_statuses") or []}
    out, seen, unknown, skipped, blank = [], {}, {}, 0, 0
    time_notes, version_note, serial_rows = set(), None, []
    for i, r in enumerate(rows[hr + 1:], start=hr + 2):
        get = lambda f: (r[at[f]] if f in at and at[f] < len(r) else "")  # noqa: E731
        if not any(c not in ("", None) for c in r):
            blank += 1
            continue
        line = f"row {i}"
        doc = get("document_id")
        doc = str(int(doc)) if isinstance(doc, float) and doc.is_integer() else str(doc if not isinstance(doc, (_dt.date,)) else doc.isoformat()).strip()
        if "version" in at:
            ver, vn = fmt_version(get("version"))
        else:
            ma = _whole(get("version_major"))
            mi = _whole(get("version_minor")) if "version_minor" in at else ""
            ver, vn = (f"{ma}.{mi}" if ma and mi != "" else ma), None
        if vn:
            version_note = vn
        st_raw = get("status")
        st, known = norm_status(st_raw, profile.get("status_words"))
        problems = []
        for f, rx in (profile.get("patterns") or {}).items():  # a number or version inside a combined field
            val = doc if f == "document_id" else ver
            if not val:
                continue
            m = re.search(rx, val)
            if not m or not m.group(1):
                problems.append(f"the {f.replace('_', ' ')} pattern found nothing in {val!r}")
            elif f == "document_id":
                doc = m.group(1).strip()
            else:
                ver = m.group(1).strip()
        if not doc:
            problems.append("no document number")
        if not ver:
            problems.append("no version")
        if not str(st_raw).strip():
            problems.append("no status")
        if problems:
            errs.append(f"{line}: " + ", ".join(problems))
            continue
        if st in skip:
            skipped += 1
            continue
        if not known:
            unknown.setdefault(str(st_raw).strip(), []).append(i)
        dates = {}
        for f in ("effective_from", "effective_to", "approved_at"):
            if f not in at:
                dates[f] = ""
                continue
            raw = get(f)
            if isinstance(raw, float) or re.fullmatch(r"\d{5}(\.\d+)?", str(raw).strip()):
                serial_rows.append(i)
            v, prob = parse_date(raw, order)
            if prob:
                errs.append(f"{line}: {FIELD_LABEL[f].lower()}: {prob}")
                continue
            if f in ("effective_from", "effective_to"):
                if isinstance(v, tuple):
                    v = v[0]
                if isinstance(v, _dt.datetime):
                    v = v.date()
                dates[f], tn = (v.isoformat() if v else ""), None
            else:
                dates[f], tn = fmt_date(v, offset, "approval date")
            if tn:
                time_notes.add(tn)
        if dates.get("effective_from") and dates.get("effective_to") and dates["effective_to"] < dates["effective_from"]:
            errs.append(f"{line}: the end date {dates['effective_to']} is before the effective date {dates['effective_from']}")
        sha = str(get("sha256") or "").strip().lower()
        if sha.startswith("sha256:"):
            sha = sha[7:]
        if sha and not re.fullmatch(r"[0-9a-f]{64}", sha):
            errs.append(f"{line}: the checksum is not a SHA-256 (64 letters and numbers 0-9, a-f); MD5 or SHA-1 "
                        "values cannot be used")
            sha = ""
        bound = ";".join(b.strip().lower().removeprefix("sha256:") for b in re.split(r"[;,\s]+", str(get("bound_sha256") or ""))
                         if b.strip())
        if bound and not all(re.fullmatch(r"[0-9a-f]{64}", b) for b in bound.split(";")):
            errs.append(f"{line}: bound_sha256 must be SHA-256 values joined by ;")
        title = get("title")
        title = title.isoformat() if isinstance(title, _dt.date) else str(title if not isinstance(title, float) else repr(title)).strip()
        if "ref_id" in at and str(get("ref_id")).strip():
            rid = str(get("ref_id")).strip()
        else:
            try:
                rid = profile["ref_id_template"].format(document_id=doc, version=ver, system=profile["system"])
            except (KeyError, IndexError, ValueError):
                return {"ok": False, "rows": [], "csv": "", "errors": ["ref_id_template may use only {document_id}, "
                        "{version} and {system}"], "warnings": warns, "notes": notes, "stats": {}}
        if rid in seen:
            errs.append(f"{line}: pointer ID {rid!r} is already used in row {seen[rid]} (the same document and version "
                        "twice, or a ref_id template that leaves out {version})")
            continue
        seen[rid] = i
        out.append({"ref_id": rid, "system": profile["system"], "document_id": doc, "version": ver, "status": st,
                    "effective_from": dates.get("effective_from", ""), "effective_to": dates.get("effective_to", ""),
                    "approved_at": dates.get("approved_at", ""), "sha256": sha, "bound_sha256": bound,
                    "title": title, "source_status": str(st_raw).strip()})
    for word, lines in sorted(unknown.items()):
        warns.append(f"status {word!r} is not a known status word (rows {_rows(lines)}); it was kept as "
                     f"{norm_status(word)[0]!r} and does NOT count as in force. If it means effective, superseded or another "
                     f"status, set its meaning (status words table, or --status \"{word}=STATUS\")")
    if version_note:
        warns.append(version_note)
    if approved_note:
        warns.append(approved_note)
    if serial_rows:
        warns.append(f"dates stored as plain numbers (Excel date serials) were converted (rows {_rows(sorted(set(serial_rows)))}); "
                     "check one of them against the eQMS")
    warns.extend(sorted(time_notes))
    if "sha256" not in at:
        notes.append("The export has no file checksum (SHA-256) column. Pointers are matched on system, document "
                     "number and version; a pointer that gives a sha256 cannot be matched to this index.")
    if not out and not errs:
        errs.append("the export has no document rows under the header")
    stats = {"header_row": hr + 1, "columns": cols, "rows_read": len(rows) - hr - 1 - blank, "rows_written": len(out),
             "rows_skipped_by_status": skipped, "blank_rows": blank,
             "by_status": {s: sum(1 for x in out if x["status"] == s) for s in sorted({x["status"] for x in out})},
             "source_file": source_name, "source_sha256": source_sha256, "profile_sha256": orig_sha}
    if errs:
        return {"ok": False, "rows": [], "csv": "", "errors": errs, "warnings": warns, "notes": notes, "stats": stats}
    buf = io.StringIO(newline="")
    w = csv.DictWriter(buf, fieldnames=list(OUT_COLUMNS), lineterminator="\r\n")
    w.writeheader()
    for x in sorted(out, key=lambda x: (x["document_id"], x["version"], x["ref_id"])):
        w.writerow({k: (_safe(v) if k in EXTRA_COLUMNS else v) for k, v in x.items()})
    return {"ok": True, "rows": out, "csv": buf.getvalue(), "errors": [], "warnings": warns, "notes": notes,
            "stats": stats}


def _safe(v):
    """A value that cannot run as a spreadsheet formula when the index is opened in Excel. Only free text (title,
    source_status) can start with these characters; IDs and dates are left exactly as they are."""
    s = str(v)
    return "'" + s if s[:1] in ("=", "+", "@") or (s[:1] == "-" and not re.match(r"^-?[\d.]+$", s)) else s


def _rows(lines):
    return ", ".join(str(x) for x in lines[:8]) + (f" and {len(lines) - 8} more" if len(lines) > 8 else "")


def make_meta(profile: dict, stats: dict, exported_at: str, exported_by: str, interface_doc: str = "",
              interface_version: str = "", interface_system: str = "", rows: list | None = None) -> tuple[dict, list]:
    """qms_index.meta.json (R13-10a) plus a `conversion` record of this tool (further properties are allowed).
    Returns (meta, problems): problems lists what is still missing for Level 2 and above."""
    probs = []
    if not re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?(\.\d+)?(Z|[+-]\d{2}:\d{2})$", exported_at or ""):
        probs.append("exported_at must be the date and time the eQMS report was run, with its UTC offset "
                     "(for example 2026-12-23T09:30:00+00:00)")
    elif re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(Z|[+-])", exported_at):
        exported_at = exported_at[:16] + ":00" + exported_at[16:]
    if not (exported_by or "").strip():
        probs.append("exported_by must be the ID of the person who ran the export (an individual ID, 5.5)")
    meta = {"$schema": "https://w3id.org/lusmid/schemas/0.1/qms_index_meta.schema.json",
            "source_system": profile.get("system", ""), "exported_at": exported_at, "exported_by": (exported_by or "").strip()}
    interface_doc, interface_version = (interface_doc or "").strip(), (interface_version or "").strip()
    if interface_doc and interface_version:
        # the pointer must resolve against this same index (R13-10a): take the row's own ID, system and version
        same = [r for r in (rows or []) if r["document_id"] == interface_doc]
        hit = [r for r in same if r["version"] == interface_version]
        if hit:
            r = hit[0]
            meta["export_interface_ref"] = {"ref_id": r["ref_id"], "kind": "validation_report", "system": r["system"],
                                            "document_id": r["document_id"], "version": r["version"],
                                            "retrieved_at": exported_at, "attested_by": (exported_by or "").strip()}
        elif same:
            probs.append(f"the validation report {interface_doc} is in the export, but with version "
                         f"{', '.join(sorted(x['version'] for x in same))}, not {interface_version}; give the version "
                         "exactly as the index shows it")
        else:
            probs.append(f"the validation report {interface_doc} is not in this export; it must be listed in the same "
                         "QMS index so the pointer can be resolved (R13-10a)")
    else:
        probs.append("export_interface_ref is missing: give the document number and version of the validation report "
                     "that covers this export (eQMS report + this tool version + this mapping file). Without it the "
                     "confirmed level stays at 1 for GMP records (R13-10a, R15-10a)")
    meta["conversion"] = {"tool": f"lusmid qms-import {__version__}", "source_file": stats.get("source_file", ""),
                          "source_sha256": stats.get("source_sha256", ""), "mapping_sha256": stats.get("profile_sha256", ""),
                          "rows_written": stats.get("rows_written", 0),
                          "converted_at": _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat()}
    return meta, probs


def detect(data: bytes, filename: str = "", sheet: str | None = None, header_row: int | None = None) -> dict:
    """First look at an export: sheets, header row, columns, five sample rows and a suggested mapping."""
    ex = read_export(data, filename, sheet)
    if not ex["rows"]:
        raise ImportProblem("The file is empty.")
    hr = find_header(ex["rows"]) if header_row in (None, "") else int(header_row)
    cols = headers(ex["rows"], hr)
    sample = [[(c.isoformat() if isinstance(c, (_dt.date, _dt.datetime)) else ("" if c is None else str(c)))
               for c in r] for r in ex["rows"][hr + 1:hr + 6]]
    words = {}
    sug = suggest(cols)
    if "status" in sug:
        j = cols.index(sug["status"])
        for r in ex["rows"][hr + 1:]:
            if j < len(r) and str(r[j]).strip():
                w = str(r[j]).strip()
                words[w] = words.get(w, 0) + 1
    if any(w.lower() == "approved" for w in words) and any(norm_status(w)[0] == "effective" for w in words):
        shown_approved = "pending_effective"  # the same rule as convert(): Approved beside effective rows
    else:
        shown_approved = None
    order_hint = None
    for f in ("effective_from", "effective_to", "approved_at"):
        if f in sug and order_hint is None:
            j = cols.index(sug[f])
            for r in ex["rows"][hr + 1:hr + 400]:
                v = r[j] if j < len(r) else ""
                m = re.match(r"^(\d{1,2})[./\-](\d{1,2})[./\-]\d{2,4}", str(v)) if isinstance(v, str) else None
                if m:
                    a, b = int(m[1]), int(m[2])
                    if a > 12 >= b:
                        order_hint = "dmy"
                        break
                    if b > 12 >= a:
                        order_hint = "mdy"
                        break
    needs_order = False
    if order_hint is None:
        for f in ("effective_from", "effective_to", "approved_at"):
            if f not in sug:
                continue
            j = cols.index(sug[f])
            if any(j < len(r) and isinstance(r[j], str) and re.match(r"^\d{1,2}[./\-]\d{1,2}[./\-]\d{2,4}", r[j])
                   for r in ex["rows"][hr + 1:hr + 400]):
                needs_order = True
    return {"sheets": ex["sheets"], "sheet": ex["sheet"], "encoding": ex["encoding"], "delimiter": ex["delimiter"],
            "header_row": hr + 1, "columns": cols, "sample": sample, "suggested": sug, "notes": ex["notes"],
            "status_words": [{"word": w, "count": n, "known": norm_status(w)[1],
                              "maps_to": shown_approved if (shown_approved and w.lower() == "approved") else norm_status(w)[0]}
                             for w, n in sorted(words.items(), key=lambda x: -x[1])],
            "date_order_hint": order_hint, "needs_date_order": needs_order, "fields": list(FIELDS),
            "field_labels": FIELD_LABEL, "index_statuses": list(INDEX_STATUSES)}


def run(data: bytes, filename: str, profile: dict, exported_at: str = "", exported_by: str = "",
        interface_doc: str = "", interface_version: str = "", interface_system: str = "") -> dict:
    """detect + convert + meta in one call (CLI and browser)."""
    ex = read_export(data, filename, profile.get("sheet"))
    src = hashlib.sha256(data).hexdigest()
    res = convert(ex, profile, filename.replace("\\", "/").split("/")[-1], src)
    if res["ok"]:
        meta, mprobs = make_meta(profile, res["stats"], exported_at, exported_by, interface_doc, interface_version,
                                 interface_system, res["rows"])
        res["meta"] = meta
        res["meta_json"] = json.dumps(meta, indent=2, ensure_ascii=False) + "\n"
        res["meta_problems"] = mprobs
    res.pop("rows", None)
    return res
