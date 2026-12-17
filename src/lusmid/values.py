"""Cell parsing for Table Schema v2 types under the LUSMID value rules (Clause 7).

parse(field, raw) -> (ok, value, message). `raw` is a CSV string or a native Parquet/JSON value.
The value returned is only used for comparisons (constraints, keys); data are never rewritten.
"""
import datetime as dt
import decimal
import json
import re

# P53-A4: ASCII digits only ([0-9], not \d, which matches any Unicode decimal digit such as U+0669 or U+FF12, and
# int() / Decimal() accept those), and \Z, not $ (which also matches before a final line feed: "90\n" is no integer)
INT = re.compile(r"^-?[0-9]+\Z")  # R7-05: plain digits, optional leading minus, no grouping, no .0
NUM = re.compile(r"^-?[0-9]+(\.[0-9]+)?([eE][-+]?[0-9]+)?\Z")  # R7-05: '.' decimal mark, no grouping, no symbols
DATE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}\Z")
DATETIME = re.compile(r"^([0-9]{4}-[0-9]{2}-[0-9]{2})T([0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]+)?)(Z|[+-][0-9]{2}:[0-9]{2})?\Z")
TIME = re.compile(r"^[0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]+)?(Z|[+-][0-9]{2}:[0-9]{2})?\Z")
YEAR = re.compile(r"^-?[0-9]{4}\Z")
YEARMONTH = re.compile(r"^[0-9]{4}-(0[1-9]|1[0-2])\Z")
DURATION = re.compile(r"^P(?!\Z)([0-9]+Y)?([0-9]+M)?([0-9]+W)?([0-9]+D)?(T(?=[0-9])([0-9]+H)?([0-9]+M)?([0-9]+(\.[0-9]+)?S)?)?\Z")
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
UUID = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
LOCAL_DATETIME = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}[T ][0-9]{2}:[0-9]{2}(:[0-9]{2}(\.[0-9]+)?)?\Z")  # no offset


def has_offset(s: str) -> bool:
    m = DATETIME.match(s)
    return bool(m and m.group(3))


def _parse_datetime(s):
    m = DATETIME.match(s)
    if not m:
        return None
    try:
        return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None


def parse(field: dict, raw):
    t = field.get("type", "any")
    if isinstance(raw, str):
        return _parse_text(t, field, raw)
    return _parse_native(t, field, raw)


def _parse_text(t, field, s):
    if t in ("string", "any"):
        fmt = field.get("format", "default")
        if t == "string" and fmt == "email" and not EMAIL.match(s):
            return False, None, "not an e-mail address"
        if t == "string" and fmt == "uuid" and not UUID.match(s):
            return False, None, "not a UUID"
        if t == "string" and fmt == "uri" and not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:\S+$", s):
            return False, None, "not a URI"
        return True, s, ""
    if t == "integer":
        return (True, int(s), "") if INT.match(s) else (False, None, "not a plain integer (R7-05)")
    if t == "number":
        if NUM.match(s):
            return True, decimal.Decimal(s), ""
        return False, None, "not a plain decimal number with '.' (R7-05)"
    if t == "boolean":
        tv, fv = field.get("trueValues", ["true"]), field.get("falseValues", ["false"])
        if s in tv:
            return True, True, ""
        if s in fv:
            return True, False, ""
        return False, None, f"not one of {tv + fv}"
    if t == "date":
        if DATE.match(s):
            try:
                return True, dt.date.fromisoformat(s), ""
            except ValueError:
                pass
        return False, None, "not a valid YYYY-MM-DD date"
    if t == "datetime":
        v = _parse_datetime(s)
        return (True, v, "") if v else (False, None, "not an RFC 3339 date-time")
    if t == "time":
        return (True, s, "") if TIME.match(s) else (False, None, "not an RFC 3339 time")
    if t == "year":
        return (True, int(s), "") if YEAR.match(s) else (False, None, "not a 4-digit year")
    if t == "yearmonth":
        return (True, s, "") if YEARMONTH.match(s) else (False, None, "not YYYY-MM")
    if t == "duration":
        return (True, s, "") if DURATION.match(s) else (False, None, "not an ISO 8601 duration")
    if t in ("object", "array", "geojson"):
        try:
            v = json.loads(s)
        except ValueError:
            return False, None, "not valid JSON"
        want = list if t == "array" else dict
        return (True, v, "") if isinstance(v, want) else (False, None, f"JSON is not an {t}")
    if t == "geopoint":
        m = re.match(r"^\s*(-?[0-9]+(\.[0-9]+)?)\s*,\s*(-?[0-9]+(\.[0-9]+)?)\s*$", s)
        if m and -180 <= float(m.group(1)) <= 180 and -90 <= float(m.group(3)) <= 90:
            return True, s, ""
        return False, None, "not a 'lon, lat' geopoint"
    if t == "list":
        delim = field.get("delimiter", ",")
        items = s.split(delim)
        it = field.get("itemType")
        if it:
            for x in items:
                ok, _, msg = _parse_text(it, {"type": it}, x)
                if not ok:
                    return False, None, f"list item '{x}' {msg}"
        return True, items, ""
    return True, s, ""


def _parse_native(t, field, v):
    if t == "any":
        return True, v, ""
    checks = {
        "string": lambda x: isinstance(x, str),
        "integer": lambda x: isinstance(x, int) and not isinstance(x, bool),
        "number": lambda x: isinstance(x, (int, float, decimal.Decimal)) and not isinstance(x, bool),
        "boolean": lambda x: isinstance(x, bool),
        "date": lambda x: isinstance(x, dt.date) and not isinstance(x, dt.datetime),
        "datetime": lambda x: isinstance(x, dt.datetime),
        "time": lambda x: isinstance(x, dt.time),
        "year": lambda x: isinstance(x, int) and not isinstance(x, bool),
        "object": lambda x: isinstance(x, dict),
        "geojson": lambda x: isinstance(x, dict),
        "array": lambda x: isinstance(x, list),
        "list": lambda x: isinstance(x, list),
    }
    ok = checks.get(t, lambda x: True)(v)
    if not ok:
        return False, None, f"value of Python type {type(v).__name__} does not match field type {t}"
    if t == "number" and not isinstance(v, decimal.Decimal):
        v = decimal.Decimal(str(v))
    return True, v, ""


LEADING_ZERO = re.compile(r"^[+-]?0\d")


def text_parses_as(s: str) -> str:
    """For the DP-03 warning: which narrower type a string value would parse as, or ''."""
    if LEADING_ZERO.match(s):
        return ""  # 016395 is a code: as a number it would lose its first digit (R7-09)
    if INT.match(s):
        return "integer"
    if NUM.match(s):
        return "number"
    if DATE.match(s):
        return "date"
    if s in ("true", "false"):
        return "boolean"
    return ""
