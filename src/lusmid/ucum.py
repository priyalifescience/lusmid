"""Reads a UCUM unit code (case-sensitive form) against the UCUM essence file shipped in data/vocab (P1-UNIT-01).

Added after the independent test of 17 December 2026 showed that any text without spaces passed as a unit."""
import functools
import html
import os
import re

from . import rules

ATOM = re.compile(r"(?:\[[^\[\]\s]+\]|[^\[\]./(){}\s])+")
EXPONENT = re.compile(r"^(.+?)([+-]?\d+)$")
ANNOTATION = re.compile(r"\{[!-z|~]*\}")  # printable ASCII without braces or spaces
MAX_LEN = 200

# what people often write -> the UCUM code. Only for the message; never applied to the data
HINTS = {"°c": "Cel", "degc": "Cel", "celsius": "Cel", "°f": "[degF]", "degf": "[degF]", "ppm": "[ppm]", "ppb": "[ppb]",
         "iu": "[IU]", "sec": "s", "secs": "s", "hr": "h", "hrs": "h", "hour": "h", "hours": "h", "mins": "min",
         "minutes": "min", "days": "d", "day": "d", "rpm": "/min", "cfu": "[CFU]", "percent": "%", "pct": "%",
         "count": "{count}", "tablets": "{tablet}", "tablet": "{tablet}", "units": "{count}", "micron": "um", "microns": "um",
         "mcg": "ug", "kgs": "kg", "grams": "g", "litre": "L", "liter": "L", "psi": "[psi]", "none": "1", "n/a": "1"}


@functools.lru_cache(maxsize=None)
def _tables():
    """(prefixes, metric atoms, other atoms) of the essence file."""
    with open(os.path.join(rules.DATA, "vocab", "ucum-essence.xml"), encoding="utf-8") as fh:
        t = fh.read()
    code = re.compile(r'\bCode="([^"]*)"')
    get = lambda tag: [(html.unescape(code.search(m).group(1)), m) for m in re.findall(rf"<{tag} [^>]*>", t)]
    units = get("unit")
    metric = {c for c, _ in get("base-unit")} | {c for c, m in units if 'isMetric="yes"' in m}
    return frozenset(c for c, _ in get("prefix")), frozenset(metric), frozenset(c for c, _ in units) - metric


def _known(atom):
    prefixes, metric, other = _tables()
    return atom in metric or atom in other or any(atom.startswith(p) and atom[len(p):] in metric for p in prefixes)


def _component(s, i):
    """Index after one component of a unit that starts at i, or -1."""
    if i < len(s) and s[i] == "(":
        j = _term(s, i + 1)
        return j + 1 if 0 <= j < len(s) and s[j] == ")" else -1
    m = ATOM.match(s, i)
    if m:
        a = m.group()
        x = EXPONENT.match(a)
        if not (re.fullmatch(r"\d+", a) and int(a) > 0 or _known(a) or x and _known(x.group(1))):
            return -1
        i = m.end()
    n = ANNOTATION.match(s, i)
    return n.end() if n else i if m else -1


def _term(s, i):
    if i < len(s) and s[i] == "/":  # UCUM allows a leading slash: /min
        i += 1
    i = _component(s, i)
    while 0 <= i < len(s) and s[i] in "./":
        i = _component(s, i + 1)
    return i


@functools.lru_cache(maxsize=4096)
def valid(unit):
    """True when unit is a UCUM code. Text inside {} has no meaning in UCUM, so it is not judged."""
    if not unit or len(unit) > MAX_LEN or unit.count("(") > 20:
        return False
    return _term(unit, 0) == len(unit)


def hint(unit):
    h = HINTS.get(unit.strip().casefold()) if isinstance(unit, str) else None
    return f"; did you mean '{h}'?" if h else ""
