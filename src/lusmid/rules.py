"""Loaders for the versioned rule files in data/ (placeholders, lint terms, media types) and card front matter."""
import datetime as dt
import functools
import json
import os
import re
import unicodedata

import yaml

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")


@functools.lru_cache(maxsize=None)
def _load(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as f:
        return json.load(f)


def placeholders() -> list:
    return list(_load("placeholders.json")["values"])


def is_placeholder(value: str) -> bool:
    v = str(value).strip().casefold()
    if not v:  # only spaces: looks empty, but is not an empty cell
        return str(value) != ""
    return any(v == p.casefold() for p in placeholders())


def media_types() -> dict:
    return _load("media_types.json")


def media_class(path: str):
    """('table'|'structured'|'text'|'capture'|'document', mediatype) or (None, None) when not allowed."""
    m = media_types()
    base = path.rsplit("/", 1)[-1]
    if base in m["exact_names"]:
        e = m["exact_names"][base]
        return e["class"], e["mediatype"]
    ext = os.path.splitext(base)[1].lower()
    e = m["by_extension"].get(ext)
    return (e["class"], e["mediatype"]) if e else (None, None)


# ---- wording lint (R15-11, R15-12) ------------------------------------------------------

def _fold(s: str) -> str:
    return unicodedata.normalize("NFC", s).casefold()


def _term_regex(term: str):
    t = re.escape(_fold(term)).replace(r"\ ", r"\s+")
    # a letter or digit next to the term makes it part of a longer word; `_` and `-` are boundaries, so
    # Markdown emphasis (_certified_) and compounds (GMP-compliant) are still found
    return re.compile(r"(?<![^\W_])" + t + r"(?![^\W_])", re.UNICODE)


@functools.lru_cache(maxsize=None)
def lint_patterns():
    d = _load("lint_terms.json")
    terms = sorted({(lang, t) for lang, ts in d["terms"].items() for t in ts})
    allow = sorted({t for ts in d["allow"].values() if isinstance(ts, list) for t in ts})
    return [(lang, t, _term_regex(t)) for lang, t in terms], [(a, _term_regex(a)) for a in allow]


@functools.lru_cache(maxsize=None)
def _negated():
    """A 'not' (or no, nor, never, cannot ...) that reaches the term through the words of `negation.between` only."""
    n = _load("lint_terms.json")["negation"]
    alt = lambda ws: "|".join(re.escape(_fold(w)).replace(r"\ ", r"\s+") for w in sorted(ws, key=len, reverse=True))
    return re.compile(rf"(?<![^\W_])(?:{alt(n['words'])})(?:\s+(?:{alt(n['between'])}))*\s+$")


NEGATED = "negated wording"


def lint(text: str):
    """Return (hits, exemptions): hits = [(lang, term, matched text)], exemptions = [allow phrase] used.
    A match fully inside an allowed phrase is an exemption, not a hit; so is an English term that the text denies
    ("not certified or approved", R15-12)."""
    terms, allow = lint_patterns()
    folded = _fold(text)
    spans = [(phrase, m.span()) for phrase, rx in allow for m in rx.finditer(folded)]
    hits, used = [], []
    for lang, term, rx in terms:
        for m in rx.finditer(folded):
            s, e = m.span()
            cover = [phrase for phrase, (a, b) in spans if a <= s and e <= b]
            if cover:
                used.extend(cover)  # an allow phrase counts as an exemption only when it covers a term match
                continue
            if lang == "en" and _negated().search(re.sub(r"[*_]", " ", folded[max(0, s - 120):s])):
                used.append(NEGATED)
                continue
            hits.append((lang, term, folded[s:e]))
    return sorted(set(hits)), sorted(set(used))


# ---- card front matter ------------------------------------------------------------------

FRONT = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n?(.*)\Z", re.S)


def split_card(text: str):
    """(front matter dict or None, body, error)."""
    m = FRONT.match(text.lstrip("﻿"))
    if not m:
        return None, text, "README.md does not begin with YAML front matter between '---' lines"
    try:
        fm = yaml.safe_load(m.group(1)) or {}
    except yaml.YAMLError as e:
        return None, m.group(2), f"front matter is not valid YAML: {e}"
    except (ValueError, TypeError, OverflowError) as e:  # e.g. an impossible date such as 2026-02-30
        return None, m.group(2), f"front matter has a value that cannot be read: {e}"
    if not isinstance(fm, dict):
        return None, m.group(2), "front matter must be a YAML mapping"
    return _jsonable(fm), m.group(2), ""


def _jsonable(v):
    if isinstance(v, dict):
        return {str(k): _jsonable(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_jsonable(x) for x in v]
    if isinstance(v, (dt.date, dt.datetime)):
        return v.isoformat()
    return v
