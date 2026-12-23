"""Audit trail review aid: flags audit trail entries that need a closer look and makes a review worksheet.

Background (drafts, cited as drafts): the July 2025 draft revision of EU GMP Annex 11, section 12. 12.2 lists what an
audit trail entry holds (who, what, when, why, old and new value, time zone); 12.4 and 12.5 encourage exporting the
audit trail to a tool for review; 12.6 asks for an independent, procedure-based review; 12.7 for a risk-based one.
This tool only sorts entries by keyword and time patterns. It does not replace the review a procedure requires.
Standard library only (the browser checker runs it in Pyodide).
"""
from __future__ import annotations

import datetime as _dt
import re

from ..qms_import import norm_header, parse_date
from ..tabular import TableProblem, column_index
from .base import Report, ToolProblem, suggest_column, table_of

COMMAND = "audit-review"
TITLE = "Audit trail review aid"
SUMMARY = ("Flags audit trail entries that need a closer look and makes a review worksheet with a sign-off box. "
           "It is a review aid: it does not replace the review your procedure requires.")
HELP = """Export the audit trail from your system (LIMS, CDS, MES, eQMS) as CSV, Excel or Parquet, one entry per row.
Choose the columns: date and time, user, and if you have them action, record, field, old value, new value and reason.
The more columns you give, the more checks can run. A check that needs a column you did not give is shown as "not checked".

The tool flags entries that match simple patterns:
F1 missing user, time or action. F2 changes or deletions with no reason. F3 deletions. F4 results changed after they
were first entered. F5 repeated processing (reprocessing, reintegration, reruns, reinjections) and records with more
than one entry for the same result field. F6 changes to a record after it was reviewed or approved. F7 changes made by
admin, system, shared or generic accounts. F8 audit trail, clock or configuration changes. F9 time problems (unreadable
times, entries out of time order, times in the future, times with no time zone). F10 entries outside working hours.

User list (optional): a file with a user ID column (also found as "User", "User name", "Login", "Account") and a role
column ("Role", "Group", "Profile", "Access level"). Accounts whose role contains admin, system or service count as
admin accounts for F7. A name column ("Full name", "Display name") is matched too.

Row numbers are the row in the export file, counting the column-name row (the same as the spreadsheet row when the
file has no blank rows). Reasons such as "-", "n/a" or "none" count as no reason.

Limits: the checks look for words and time patterns. They can miss problems and they flag entries that are fine.
Wording differs between systems, so check the flagged list and also read the trail as your procedure says.
Background: the July 2025 draft of EU GMP Annex 11, section 12 (12.2, 12.4 to 12.7). The draft can still change."""

_ACCEPT = ".csv,.tsv,.txt,.xlsx,.xlsm,.parquet"
INPUTS = [
    {"id": "trail", "label": "Audit trail export", "accept": _ACCEPT, "required": True, "multiple": False,
     "help": "The audit trail export from your system, one entry per row (CSV, Excel or Parquet)."},
    {"id": "users", "label": "User list (optional)", "accept": _ACCEPT, "required": False, "multiple": False,
     "help": "A list of user IDs with their roles, so admin, system and service accounts are recognised."},
]


def _col(id_, label, help_, synonyms, required=False):
    return {"id": id_, "label": label, "help": help_, "type": "columns", "input": "trail", "multiple": False,
            "required": required, "synonyms": synonyms}


OPTIONS = [
    _col("when", "Date and time", "The column with the date and time of each entry.",
         ["date/time", "timestamp", "date time", "datetime", "date and time", "time stamp", "event time",
          "event date", "changed on", "modified on", "creationdate", "creation date", "date changed", "time", "date"],
         required=True),
    _col("who", "User", "The column with the user who made each entry.",
         ["user", "user name", "username", "user id", "userid", "changed by", "modified by", "performed by",
          "operator", "login", "signed by", "who changed", "userids", "user ids", "changed by user"], required=True),
    _col("action", "Action", "The column that says what was done (for example Modified, Deleted, Approved).",
         ["action", "event", "activity", "operation", "change type", "audit action", "action type", "event type",
          "operations", "type", "description", "message"]),
    _col("record", "Record", "The column with the record, sample, batch or document the entry belongs to.",
         ["record", "record id", "object", "object id", "sample", "sample id", "batch", "batch id", "lot",
          "document", "entity", "item", "record number", "id", "identity path"]),
    _col("field", "Field", "The column with the name of the field or value that was changed.",
         ["field", "field name", "attribute", "property", "item changed", "parameter", "column", "variable",
          "data item"]),
    _col("old", "Old value", "The column with the value before the change.",
         ["old value", "previous value", "original value", "from", "before", "old"]),
    _col("new", "New value", "The column with the value after the change.",
         ["new value", "current value", "changed to", "to", "after", "new"]),
    _col("reason", "Reason", "The column with the reason or comment given for the change.",
         ["reason", "reason for change", "change reason", "reason code", "comment", "comments", "justification",
          "remarks"]),
    {"id": "date_order", "label": "Date order", "type": "select", "default": "",
     "choices": [("", "Found from the data"), ("dmy", "Day/month/year"), ("mdy", "Month/day/year")],
     "help": "How dates such as 03/04/2026 are written. Found from the data when a day above 12 shows the order."},
    {"id": "admin_users", "label": "Admin, system or shared accounts", "type": "text", "default": "",
     "help": "Comma list of account names to treat as admin, system or shared accounts, added to built-in names "
             "such as admin, system, service, test and guest."},
    {"id": "result_fields", "label": "Result fields", "type": "text", "default": "",
     "help": "Comma list of field names that hold GMP results, for example: Result, Area, Concentration, Assay."},
    {"id": "review_words", "label": "Review and approval words", "type": "text",
     "default": "review,approve,approval,sign,signature,verify",
     "help": "Comma list of words in the action that mean a review or approval. A word also finds longer forms "
             "(approve finds approved)."},
    {"id": "work_hours", "label": "Working hours", "type": "text", "default": "",
     "help": "Optional, for example 07:00-19:00. Entries outside these hours are flagged (F10)."},
]

FLAGS = (
    ("F1", "Missing who, when or what",
     "Entries with an empty user, an empty or unreadable time, or an empty action."),
    ("F2", "Changes without a reason",
     "Changes or deletions (by the action words, or an old value replaced by a different new value) with no reason."),
    ("F3", "Deletions", "Entries whose action says delete, remove, void, purge, discard or cancel."),
    ("F4", "Results changed after entry",
     "A result field (or an action that mentions a result) whose old value was replaced by a different value."),
    ("F5", "Repeated processing",
     "Reprocessing, reintegration, manual integration, reruns, reinjections, recalculation or reanalysis, and "
     "records with more than one entry for the same result field."),
    ("F6", "Changes after review or approval",
     "Changes to a record later in time than its first review or approval entry."),
    ("F7", "Admin, system or shared accounts making changes",
     "Data changes made by admin, system, service, shared, test or generic accounts."),
    ("F8", "Audit trail, clock or configuration changes",
     "Audit trail switched off or paused, clock, date or time zone changes, and configuration, method, role, "
     "permission or user account changes."),
    ("F9", "Time problems",
     "Unreadable times, dates without a time, entries out of time order, and times in the future."),
    ("F10", "Outside working hours", "Entries with a time outside the working hours you gave."),
)
FLAG_TITLE = {c: t for c, t, _ in FLAGS}

SECTION_LIMIT = 1000   # rows shown per flag section (the count is kept)
ALL_LIMIT = 50000      # rows shown in All flagged entries

FIELD_LABELS = (("when", "When"), ("who", "Who"), ("action", "Action"), ("record", "Record"), ("field", "Field"),
                ("old", "Old value"), ("new", "New value"), ("reason", "Reason"))

# ---- word patterns (lower-case text of action and field) ---------------------------------------------------

_CHANGE = re.compile(r"modif|chang|updat|edit|amend|correct|overwr|replac|delet|remov|\bvoid|purg|"
                     r"discard|cancel")
_DELETE = re.compile(r"delet|remov|\bvoid|purg|discard|cancel")
_CREATE = re.compile(r"creat|\badd|insert|enter|\bnew\b|regist|import|upload|\bsav|assign|grant|revok|enabl|disabl|"
                     r"\bset\b|\breset|lock|activat|acquir|calculat|integrat|process|inject|\brun\b")
_REPROC = re.compile(r"\bre[- ]?(?:process|integrat|run|inject|calculat|analy|acquir|test)|manual(?:ly)?[- ]?integrat")
_AUDIT_OFF = re.compile(r"audit\w*(?:[- ](?:trail|log))?.{0,40}?\b(?:off\b|disabl|paus|deactivat|stop|suspend|inactiv)|"
                        r"\b(?:disabl|paus|deactivat|stop|suspend|inactivat|turn\w*[- ]off|switch\w*[- ]off).{0,40}?audit")
_CLOCK = re.compile(r"clock|system[- ]?(?:time|date)|server[- ]?time|time[- ]?zone|timezone|time[- ]?setting|"
                    r"date[- /]*time[- ]?setting|\bntp\b|time[- ]?sync|daylight")
_CONFIG = re.compile(r"configur|setting|\bparameter|\bmethod|privileg|\broles?\b|permission|user[- ]?rights?|"
                     r"access[- ]?rights?|access[- ]?level|password[- ]?polic|security|user[- ]?account|"
                     r"user[- ]?group|\baccount\b")
_CFG_VERB = re.compile(r"modif|chang|updat|edit|amend|creat|\badd|delet|remov|assign|grant|revok|enabl|disabl|"
                       r"\bset\b|reset|activat|lock|import|overwr|replac")
_ADMIN_NAME = re.compile(r"(?:admin\d*|administrator|root|system|sysadmin|service|svc_.*|svc-.*|sa|test\d*|guest|"
                         r"shared|generic|lab\d*|user\d*|qc\d*|batch[_\-]?\d*|batchuser.*|scheduler|interface|"
                         r"integration|job[_\-]?\d*)")
_ADMIN_ROLE = re.compile(r"admin|system|service|super[- ]?user")
_EMPTY_REASON = {"", "-", "--", "---", ".", "n/a", "na", "n.a.", "none", "null", "nil", "no reason", "(none)",
                 "(blank)", "<none>", "not applicable"}
_PLACEHOLDER_USER = _EMPTY_REASON | {"unknown", "anonymous", "?", "n.a", "unassigned"}
_NUMERIC_DATE = re.compile(r"^\s*(\d{1,2})[./\-](\d{1,2})[./\-](\d{2,4})\b")
_ISO_START = re.compile(r"^\d{4}-\d{2}-\d{2}")
_NUMERIC_TIME = re.compile(r"^(\d{1,2})[./\-](\d{1,2})[./\-](\d{2}|\d{4})[ T](\d{1,2}):(\d{2})(?::(\d{2}))?$")
_TZ_WORD = re.compile(r"\s+\(?([A-Z]{2,5})\)?$")
_FRACTION = re.compile(r"(:\d{2})[.,]\d+")
_HOURS = re.compile(r"^\s*(\d{1,2})[:.h]?(\d{2})\s*(?:-|–|to)\s*(\d{1,2})[:.h]?(\d{2})\s*$", re.I)

USERS_ID = ["user id", "userid", "user name", "username", "login", "login name", "login id", "account",
            "account name", "user"]
USERS_NAME = ["full name", "display name", "name"]
USERS_ROLE = ["role", "roles", "security role", "user role", "group", "user group", "groups", "profile",
              "access level", "privilege", "privileges", "user type", "account type"]


def _words(text: str) -> list:
    return [w.strip() for w in (text or "").split(",") if w.strip()]


def _review_pattern(text: str):
    stems = []
    for w in _words(text):
        w = w.lower()
        if len(w) > 4 and w[-1] in "ey":
            w = w[:-1]
        stems.append(re.escape(w))
    return re.compile(r"\b(?:" + "|".join(stems) + ")") if stems else None


_PENDING_BEFORE = re.compile(r"\b(?:awaiting|pending|waiting(?: for)?|request(?:ed)?(?: for)?|needs?|sent for|"
                             r"submit(?:ted)? for|ready for|for|to)\s*$")


def _is_review(review_re, a: str) -> bool:
    """A review or approval was done, not merely asked for: 'Awaiting Approval' or 'Sent for review' is not one."""
    if not review_re:
        return False
    for m in review_re.finditer(a):
        if not _PENDING_BEFORE.search(a[:m.start()]) and not re.match(r"\w*\s+(?:requested|pending|due)\b", a[m.start():]):
            return True
    return False


def _account(name: str) -> str:
    """Account name for matching: lower case, no DOMAIN\\ prefix, no @domain, no '(...)' after it."""
    s = name.strip().lower()
    if "\\" in s:
        s = s.rsplit("\\", 1)[1]
    s = s.split("@", 1)[0].split(" (", 1)[0].strip()
    return s


def _differs(a: str, b: str) -> bool:
    if a == b:
        return False
    try:
        return float(a.replace(",", ".")) != float(b.replace(",", "."))
    except ValueError:
        return True


def _work_hours(text: str):
    if not text:
        return None
    m = _HOURS.match(text)
    if not m:
        raise ToolProblem(f"Working hours: write them like 07:00-19:00 (not {text!r}).")
    h1, m1, h2, m2 = (int(x) for x in m.groups())
    if h1 > 24 or h2 > 24 or m1 > 59 or m2 > 59:
        raise ToolProblem(f"Working hours: {text!r} is not a real time range.")
    start, end = h1 * 60 + m1, h2 * 60 + m2
    if start == end:
        raise ToolProblem("Working hours: the start and end are the same.")
    return start, end


# ---- times ---------------------------------------------------------------------------------------------------

def _date_order(values, chosen: str) -> str | None:
    if chosen:
        return chosen
    dmy = mdy = ambiguous = 0
    for v in values:
        m = _NUMERIC_DATE.match(v)
        if not m:
            continue
        a, b = int(m[1]), int(m[2])
        if a > 12 >= b:
            dmy += 1
        elif b > 12 >= a:
            mdy += 1
        elif a != b:
            ambiguous += 1
    if dmy and mdy:
        raise ToolProblem(f"The times are written both day-first ({dmy} entries) and month-first ({mdy} entries). "
                          "Choose the date order, or check the export.")
    if dmy:
        return "dmy"
    if mdy:
        return "mdy"
    if ambiguous:
        raise ToolProblem("Times such as 03/04/2026 could be day/month or month/day, and no entry shows which. "
                          "Choose the date order.")
    return None


def _parse_time(text: str, order):
    """(key, wall, kind, zone, problem). key: naive datetime for comparing (UTC when a zone was given); wall: the
    time as written; kind: 'dt', 'date' or None; zone: 0 none, 1 a named zone (compared as written), 2 an offset
    (key is UTC)."""
    s = text.strip()
    if not s:
        return None, None, None, 0, "empty"
    m = _NUMERIC_TIME.match(s)
    if m and order:  # fast path for the most common export form, 13/03/2026 10:00(:00)
        a, b, y = int(m[1]), int(m[2]), int(m[3])
        d, mo = (a, b) if order == "dmy" else (b, a)
        try:
            v = _dt.datetime(y + 2000 if y < 100 else y, mo, d, int(m[4]), int(m[5]), int(m[6] or 0))
            return v, v, "dt", 0, None
        except ValueError:
            pass  # parse_date gives the message
    if _ISO_START.match(s):
        try:
            v = _dt.datetime.fromisoformat(s.replace(" UTC", "Z").replace(" GMT", "Z"))
            if len(s) == 10:
                return v, v, "date", 0, None
            if v.tzinfo is not None:
                return (v.astimezone(_dt.timezone.utc).replace(tzinfo=None), v.replace(tzinfo=None), "dt", 2, None)
            return v, v, "dt", 0, None
        except ValueError:
            pass
    zone = 0
    s2 = _FRACTION.sub(r"\1", s)
    m = _TZ_WORD.search(s2)
    if m and m[1] not in ("AM", "PM"):
        if m[1] in ("UTC", "GMT", "Z"):
            s2 = s2[:m.start()] + " Z"
        else:  # a named zone such as CET: kept as written, compared as written
            s2 = s2[:m.start()]
            zone = 1
    v, problem = parse_date(s2, order)
    if v is None:
        return None, None, None, 0, problem or "unreadable"
    if isinstance(v, tuple):
        dt, tz = v
        off = _dt.timedelta(0) if tz == "Z" else (-1 if tz[0] == "-" else 1) * _dt.timedelta(
            hours=int(tz[1:3]), minutes=int(tz[4:6]))
        return dt - off, dt, "dt", 2, None
    if isinstance(v, _dt.datetime):
        return v, v, "dt", zone, None
    d = _dt.datetime(v.year, v.month, v.day)
    return d, d, "date", zone, None


# ---- the tool ------------------------------------------------------------------------------------------------

def _users_roles(rep: Report, item) -> dict:
    t = table_of(rep, "users", item)
    cols = t["columns"]
    idc = suggest_column(cols, USERS_ID)
    if idc is None:
        raise ToolProblem(f"{item[0]}: no user ID column was found (looked for User ID, User, User name, Login, "
                          f"Account). Columns: {', '.join(cols)}")
    rolec = suggest_column(cols, USERS_ROLE, {idc})
    namec = suggest_column(cols, USERS_NAME, {idc, rolec})
    if rolec is None:
        rep.note(f"{item[0]}: no role column was found (looked for Role, Group, Profile, Access level), so the "
                 "user list was not used.")
        return {}
    ii, ri = cols.index(idc), cols.index(rolec)
    ni = cols.index(namec) if namec else None
    out = {}
    for r in t["rows"]:
        role = r[ri]
        for k in (r[ii], r[ni] if ni is not None else ""):
            if k.strip():
                out[_account(k)] = role
    used = f"user ID {idc!r}, role {rolec!r}" + (f", name {namec!r}" if namec else "")
    rep.note(f"{item[0]}: {len(t['rows'])} users read ({used}).")
    return out


def run(inputs: dict, options: dict) -> Report:
    rep = Report(COMMAND, TITLE)
    rep.options(options)
    t = table_of(rep, "trail", inputs["trail"][0])
    rows = t["rows"]
    if not rows:
        raise ToolProblem("The audit trail has no entries under the column names.")
    idx = {}
    for key, _ in FIELD_LABELS:
        try:
            idx[key] = column_index(t, options.get(key))
        except TableProblem as e:
            raise ToolProblem(str(e)) from e
    if idx["when"] is None or idx["who"] is None:
        raise ToolProblem("Choose the date and time column and the user column.")
    mapped = [(k, lab) for k, lab in FIELD_LABELS if idx[k] is not None]
    rep.note("Columns used: " + "; ".join(f"{lab} = {options[k]!r}" for k, lab in mapped) + ".")

    review_re = _review_pattern(options.get("review_words") or "")
    result_fields = {norm_header(w) for w in _words(options.get("result_fields") or "")}
    admin_extra = {_account(w) for w in _words(options.get("admin_users") or "")}
    hours = _work_hours(options.get("work_hours") or "")
    roles = _users_roles(rep, inputs["users"][0]) if inputs.get("users") else {}

    wi, ui = idx["when"], idx["who"]
    ai, ri, fi, oi, ni, qi = (idx[k] for k in ("action", "record", "field", "old", "new", "reason"))
    order = _date_order((r[wi] for r in rows), options.get("date_order") or "")
    if order and not options.get("date_order"):
        rep.note(f"Date order found from the data: {'day/month/year' if order == 'dmy' else 'month/day/year'}.")
    first_row = t["header_row"] + 1

    n = len(rows)
    flags = {c: [] for c, _, _ in FLAGS}  # code -> [(entry index, why)]
    times = [None] * n   # comparison key (datetime) for entries with a full date and time
    walls = [None] * n
    is_change = [False] * n
    is_delete = [False] * n
    is_review = [False] * n
    zones = [0, 0]  # entries with a time zone, without
    word_cache = {}
    time_cache = {}
    admin_cache = {}
    now_local = _dt.datetime.now() + _dt.timedelta(hours=14)  # times without a zone may be up to UTC+14
    now_utc = _dt.datetime.now(_dt.timezone.utc).replace(tzinfo=None) + _dt.timedelta(minutes=5)
    can_tell_change = ai is not None or (oi is not None and ni is not None)
    norm_cache = {}

    def _norm(v):
        h = norm_cache.get(v)
        if h is None:
            h = norm_cache[v] = norm_header(v)
        return h

    def is_admin(who: str):
        hit = admin_cache.get(who)
        if hit is None:
            a = _account(who)
            if a in admin_extra:
                hit = "named in the admin accounts option"
            elif a and _ADMIN_NAME.fullmatch(a):
                hit = "generic or system account name"
            elif a in roles and _ADMIN_ROLE.search(roles[a].lower()):
                hit = f"role {roles[a]!r} in the user list"
            else:
                hit = ""
            admin_cache[who] = hit
        return hit

    for i, r in enumerate(rows):
        when, who = r[wi], r[ui]
        action = r[ai] if ai is not None else ""
        field = r[fi] if fi is not None else ""
        old = r[oi].strip() if oi is not None else ""
        new = r[ni].strip() if ni is not None else ""
        reason = r[qi] if qi is not None else ""

        # words in the action (and field), cached: exports repeat the same actions
        wk = (action, field)
        w = word_cache.get(wk)
        if w is None:
            a = action.lower()
            af = a + " | " + field.lower()
            w = {"change": bool(_CHANGE.search(a)), "delete": bool(_DELETE.search(a)), "create": bool(_CREATE.search(a)),
                 "reproc": _REPROC.search(af), "result": "result" in a,
                 "review": _is_review(review_re, a),
                 "result_field": bool(result_fields) and _norm(field) in result_fields}
            why8 = []
            if _AUDIT_OFF.search(af):
                why8.append("audit trail switched off or paused")
            if _CLOCK.search(af):
                why8.append("clock, date or time zone")
            if _CONFIG.search(af) and _CFG_VERB.search(af):
                why8.append("configuration, method, role or account change")
            w["f8"] = "; ".join(why8)
            word_cache[wk] = w
        replaced = bool(old) and _differs(old, new)
        change = w["change"] or w["delete"] or replaced or (not can_tell_change)
        if not change and ai is not None and (w["create"] or w["reproc"]) and not w["review"]:
            change = True
        if not change and oi is not None and ni is not None and new and old != new:
            change = True
        is_change[i], is_delete[i], is_review[i] = change, w["delete"], w["review"]

        # time
        tc = time_cache.get(when)
        if tc is None:
            tc = time_cache[when] = _parse_time(when, order)
        key, wall, kind, zone, problem = tc

        # F1 missing who, when or what
        miss = []
        if not who.strip():
            miss.append("no user")
        elif who.strip().lower() in _PLACEHOLDER_USER:
            miss.append(f"no named user ({who.strip()!r})")
        if kind is None:
            miss.append("no time" if problem == "empty" else "time cannot be read")
        if ai is not None and not action.strip():
            miss.append("no action")
        if miss:
            flags["F1"].append((i, ", ".join(miss)))

        # F2 changes without a reason
        if qi is not None and (w["change"] or w["delete"] or replaced) and reason.strip().lower() in _EMPTY_REASON:
            flags["F2"].append((i, "deletion with no reason" if w["delete"] else
                                "old value replaced with no reason" if replaced and not w["change"] else
                                "change with no reason"))
        # F3 deletions
        if w["delete"]:
            flags["F3"].append((i, "action says the data was deleted, removed, voided or cancelled"))
        # F4 result changed after entry
        if (w["result_field"] or w["result"]) and replaced:
            flags["F4"].append((i, f"result changed from {old!r} to {new!r}"))
        # F5 repeated processing (words)
        if w["reproc"]:
            flags["F5"].append((i, f"action mentions {w['reproc'].group(0)!r}"))
        # F7 admin or shared accounts making changes
        if change and who.strip():
            why = is_admin(who)
            if why:
                flags["F7"].append((i, f"data change by {who.strip()!r} ({why})"))
        # F8 audit trail, clock, configuration
        if w["f8"]:
            flags["F8"].append((i, w["f8"]))
        # F9 (per entry) and F10
        if kind is None:
            if problem != "empty":
                flags["F9"].append((i, f"time cannot be read: {problem}"))
            continue
        zones[0 if zone else 1] += 1
        if kind == "date":
            flags["F9"].append((i, "has a date but no time of day"))
            if key.date() > now_local.date():
                flags["F9"].append((i, "date is in the future"))
            continue
        times[i], walls[i] = key, wall
        if key > (now_utc if zone == 2 else now_local):
            flags["F9"].append((i, "time is in the future"))
        if hours:
            mins = wall.hour * 60 + wall.minute
            s, e = hours
            inside = (s <= mins < e) if s < e else (mins >= s or mins < e)
            if not inside:
                flags["F10"].append((i, f"{wall.strftime('%H:%M')} is outside {options['work_hours']}"))

    # F9 time order (export order). The export may be sorted oldest first or newest first. With a record column the
    # order is checked within each record, because many exports are sorted by record, not by time.
    seq = [i for i in range(n) if times[i] is not None]
    pairs = list(zip(seq, seq[1:]))
    if ri is not None:
        last, pairs = {}, []
        for i in seq:
            k = rows[i][ri].strip() if ri < len(rows[i]) else ""
            if k in last:
                pairs.append((last[k], i))
            last[k] = i
        ups_g = sum(1 for p, c in zip(seq, seq[1:]) if times[c] > times[p])
        downs_g = sum(1 for p, c in zip(seq, seq[1:]) if times[c] < times[p])
        if downs_g > 0.1 * max(1, ups_g):
            rep.note("The export is not in time order overall (it looks sorted by record), so time order was checked "
                     "within each record (F9).")
    ups = downs = 0
    for p, c in pairs:
        if times[c] > times[p]:
            ups += 1
        elif times[c] < times[p]:
            downs += 1
    descending = downs > ups and downs >= 2  # two entries alone cannot show the export is newest first
    gap = _dt.timedelta(minutes=1)
    for p, c in pairs:
        d = (times[p] - times[c]) if not descending else (times[c] - times[p])
        if d > gap:
            word = "earlier" if not descending else "later"
            flags["F9"].append((c, f"{word} than the entry above (row {first_row + p}) by {_span(d)}"))
    if descending:
        rep.note("The export is sorted newest first. Time order was checked in that direction (F9).")
    if hours and zones[0]:
        rep.note(f"{zones[0]} entries carry a time zone (for example UTC, written Z) and were compared with the working "
                 "hours in that zone. Give the working hours in the same zone, or expect extra F10 flags.")
    zone_note = None
    if zones[0] and zones[1]:
        zone_note = (f"{zones[0]} entries have a time zone and {zones[1]} do not. Times without a zone were compared "
                     "as written, so time order checks may be off.")
    elif zones[1] and not re.search(r"utc|gmt|zone|\btz\b|[+-]\d{2}", norm_header(options["when"]) + " "
                                    + options["when"].lower()):
        zone_note = ("The times have no time zone. The draft Annex 11 (12.2) lists the time zone as part of an audit "
                     "trail entry. Check that the export or the system states it.")
    if zone_note:
        rep.note(zone_note)

    # F5 more than one entry for the same result field of a record; F6 changes after review or approval
    if ri is not None:
        if result_fields and fi is not None:
            groups = {}
            for i, r in enumerate(rows):
                nf = _norm(r[fi])
                if nf in result_fields and r[ri].strip():
                    groups.setdefault((r[ri].strip(), nf), []).append(i)
            for (rec, _), members in groups.items():
                if len(members) > 1:
                    for i in members:
                        flags["F5"].append((i, f"record {rec!r} has {len(members)} entries for result field "
                                               f"{rows[i][fi].strip()!r}"))
        if review_re:
            first_review = {}
            for i, r in enumerate(rows):
                if is_review[i] and times[i] is not None and r[ri].strip():
                    rec = r[ri].strip()
                    if rec not in first_review or times[i] < times[first_review[rec]]:
                        first_review[rec] = i
            if first_review:
                for i, r in enumerate(rows):
                    rec = r[ri].strip()
                    j = first_review.get(rec)
                    if j is None or times[i] is None or is_review[i] or not is_change[i]:
                        continue
                    if times[i] > times[j]:
                        act = rows[j][ai].strip() if ai is not None else "review"
                        flags["F6"].append((i, f"after {act!r} at {rows[j][wi].strip()} (row {first_row + j})"))

    # which checks could run
    skipped = {}
    if ai is None:
        for c in ("F3",):
            skipped[c] = "needs the Action column"
    if qi is None:
        skipped["F2"] = "needs the Reason column"
    if oi is None or ni is None:
        skipped["F4"] = "needs the Old value and New value columns"
    if ai is None and fi is None:
        skipped["F5"] = "needs the Action or Field column"
        skipped["F8"] = "needs the Action or Field column"
    if ri is None:
        skipped["F6"] = "needs the Record column"
    elif ai is None:
        skipped["F6"] = "needs the Action column (to find reviews)"
    elif not review_re:
        skipped["F6"] = "needs review words"
    if not hours:
        skipped["F10"] = "needs working hours"
    if not can_tell_change:
        rep.note("Without an Action column or Old and New value columns every entry is treated as a data change "
                 "(F6, F7).")

    _report(rep, rows, idx, mapped, flags, skipped, first_row, is_change, is_delete, zone_note, descending)
    return rep


def _span(d: _dt.timedelta) -> str:
    s = int(d.total_seconds())
    if s >= 86400:
        return f"{s // 86400} d {s % 86400 // 3600} h"
    if s >= 3600:
        return f"{s // 3600} h {s % 3600 // 60} min"
    return f"{s // 60} min"


def _report(rep, rows, idx, mapped, flags, skipped, first_row, is_change, is_delete, zone_note, descending):
    n = len(rows)
    vals = [idx[k] for k, _ in mapped]
    labels = [lab for _, lab in mapped]

    def cells(i):
        r = rows[i]
        return [r[j] for j in vals]

    per_entry = {}
    for code, hits in flags.items():
        for i, why in hits:
            per_entry.setdefault(i, []).append((code, why))
    flagged = len(per_entry)

    users = {}
    for i, r in enumerate(rows):
        u = r[idx["who"]].strip() or "(empty)"
        s = users.setdefault(u, [0, 0, 0, 0])
        s[0] += 1
        s[1] += is_change[i]
        s[2] += is_delete[i]
        s[3] += i in per_entry
    ri = idx["record"]
    records = len({r[ri].strip() for r in rows if r[ri].strip()}) if ri is not None else None

    rep.tile("Entries", n)
    rep.tile("Users", len(users))
    rep.tile("Records", records if records is not None else "not mapped",
             note=None if records is not None else "choose the Record column")
    rep.tile("Entries flagged", flagged, "warn" if flagged else "pass")
    for code, title, _ in FLAGS:
        if code in skipped:
            rep.tile(f"{code} {title}", "not checked", "info", skipped[code])
        else:
            k = len({i for i, _ in flags[code]})
            rep.tile(f"{code} {title}", k, "warn" if k else "pass")

    ws = []
    for code, title, what in FLAGS:
        k = len({i for i, _ in flags[code]})
        ws.append([code, title, what, f"not checked ({skipped[code]})" if code in skipped else str(k), ""])
    rep.section("Review worksheet", "Each check, the entries it flagged, and a column for the reviewer's comment. "
                "Look at every flagged entry and record your conclusion. Also review the trail as your procedure says: "
                "this aid can miss problems.",
                columns=["Flag", "Check", "What it looks for", "Entries", "Reviewer comment"], rows=ws,
                status="warn" if flagged else "pass", key="worksheet")

    for code, title, what in FLAGS:
        if code in skipped:
            rep.section(f"{code} {title}", f"Not checked: {skipped[code]}. {what}", status="info",
                        key=code.lower())
            continue
        hits = sorted(flags[code])
        text = what
        if code == "F9":
            extra = []
            if descending:
                extra.append("The export is sorted newest first; time order was checked in that direction.")
            if zone_note:
                extra.append(zone_note)
            text = " ".join([what] + extra)
        tbl = [[str(first_row + i), why] + cells(i) for i, why in hits[:SECTION_LIMIT]]
        if not tbl:
            text += " Nothing was flagged."
        sec = rep.section(f"{code} {title}", text, columns=["Row", "Why flagged"] + labels, rows=tbl,
                          status="warn" if tbl else "pass", key=code.lower(), limit=SECTION_LIMIT)
        sec["rows_total"] = len(hits)

    allrows = []
    for i in sorted(per_entry)[:ALL_LIMIT]:
        codes = []
        for c, _ in per_entry[i]:
            if c not in codes:
                codes.append(c)
        allrows.append([str(first_row + i), ", ".join(codes)] + cells(i)
                       + ["; ".join(f"{c}: {why}" for c, why in per_entry[i]), ""])
    rep.section("All flagged entries", "Every flagged entry once, with all its flags. Export this table as the "
                "worksheet and fill in the reviewer comment for each entry.",
                columns=["Row", "Flags"] + labels + ["Details", "Reviewer comment"], rows=allrows,
                status="warn" if allrows else "pass", limit=ALL_LIMIT, key="flagged")["rows_total"] = flagged
    if flagged > ALL_LIMIT:
        rep.note(f"{flagged} entries were flagged; the All flagged entries table shows the first {ALL_LIMIT}.")

    urows = [[u, str(s[0]), str(s[1]), str(s[2]), str(s[3])]
             for u, s in sorted(users.items(), key=lambda kv: (-kv[1][0], kv[0].lower()))]
    rep.section("Users and activity", "Entries per user. Changes and deletions are found from the action words and "
                "the old and new values.", columns=["User", "Entries", "Changes", "Deletions", "Flagged entries"],
                rows=urows, key="users")

    if flagged:
        rep.verdict("warn", f"{flagged} {'entry needs' if flagged == 1 else 'entries need'} a closer look.")
    else:
        rep.verdict("pass", "No flagged patterns found. This does not show the audit trail is complete or correct.")
    rep.note("This review aid looks for words and time patterns. It does not replace the independent, "
             "procedure-based review of audit trails (draft EU GMP Annex 11, July 2025, 12.6 and 12.7).")
