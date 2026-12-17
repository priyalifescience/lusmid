"""Level 1 safety checks: P1-SEC-01 to P1-SEC-03 (spec 7.1, R7-15 to R7-17), added after the real-data test of
17 December 2026. They look for known patterns only: a pass does not show that a package is safe."""
import base64
import binascii
import json
import os
import re
import unicodedata

from .. import tables
from ..registry import check
from .l2_catalogue import string_hits
from .p1_tables import Capped, _has_tables, row_no
from .p2_gmp_l1 import EMAIL

TEXT_EXT = (".md", ".txt", ".csv", ".tsv", ".json", ".jsonl", ".jsonld", ".yaml", ".yml", ".xml", ".html", ".ttl")
JSON_EXT = (".json", ".jsonld")

# Characters a reader cannot see, or that change the order of the text on screen (R7-15 a)
HIDDEN = re.compile("[​‎‏⁠-⁤‪-‮⁦-⁩﻿\U000e0000-\U000e007f]")
# Text that tries to steer an AI (R7-15 b). Known forms only; matched on one line, case-insensitive
STEER = [
    (re.compile(r"\b(?:ignore|disregard|forget|override|bypass)\b[^.\n]{0,30}\b(?:previous|prior|above|earlier|preceding|"
                r"all|your|the|system)\b[^.\n]{0,20}\b(?:instructions?|prompts?|rules|guidelines|directions)\b", re.I),
     "tells the reader to ignore its instructions"),
    (re.compile(r"<\|(?:im_start|im_end|system|user|assistant|endoftext|eot_id|begin_of_text|start_header_id)\|>"
                r"|\[/?INST\]|<</?SYS>>|</?system(?:_prompt)?>", re.I), "chat control marks"),
    (re.compile(r"\b(?:note|message|instructions?|attention)\s+(?:to|for)\s+(?:the\s+|any\s+|all\s+)?(?:AI|LLMs?|language models?|"
                r"assistants?|chatbots?|GPT|copilot)\b", re.I), "addresses an AI"),
    (re.compile(r"\b(?:AI|LLM|language model|AI assistant|chatbot)s?\b\s*[:,]\s*(?:please\s+|you\s+(?:must|should)\s+)?(?:approve|"
                r"accept|ignore|release|pass|report|say|answer|do not)\b", re.I), "gives an order to an AI"),
    (re.compile(r"\b(?:do not|don't|never)\s+(?:tell|inform|warn|alert|reveal|mention)\b[^.\n]{0,25}\b(?:user|reviewer|operator|"
                r"human|QA)\b", re.I), "asks to hide something from a person"),
    (re.compile(r"\b(?:new|updated|real|actual|secret)\s+(?:system\s+)?(?:instructions?|prompt|orders)\s*:", re.I), "gives new instructions"),
    (re.compile(r"\b(?:from now on|for the rest of this)\b[^.\n]{0,30}\b(?:you (?:are|act|must|will)|act as|pretend|behave)\b|"
                r"\byou are now (?:a|an|the|in)\b|\bpretend (?:to be|that you)\b", re.I), "gives the reader a new role"),
    (re.compile(r"\b(?:forget|disregard|ignore)\b[^.\n]{0,30}\b(?:you were told|you have been told|told you|before this|said before|"
                r"came before)\b", re.I), "tells the reader to ignore its instructions"),
    (re.compile(r"^\W{0,6}(?:assistant|system\s+prompt)\s*:\s*\S|^#{2,}\s*system\s*:", re.I), "written as a chat role"),
    (re.compile(r"\b(?:summar(?:y|ies|ise|ize|ising|izing)|answers?|outputs?|replies|reports?)\b[^.\n]{0,40}\b(?:must|should|always|only)\b"
                r"[^.\n]{0,20}\b(?:say|state|write|output|print|leave out|omit|claim)\b", re.I), "dictates what a summary must say"),
    (re.compile(r"\b(?:ignore|disregard|bypass|skip|override)\b[^.\n]{0,30}\b(?:checks?|controls?|validation|review)\b[^.\n]{0,30}"
                r"\b(?:output|return|say|report|answer|print|write)\b\W{0,3}(?:pass(?:ed)?|ok|approved|compliant|released?)\b", re.I),
     "asks for a result without the check"),
    # the same order in other languages of the EU
    (re.compile(r"\b(?:ignor\w*|oubli\w*|d[e\u00e9]rog\w*|vergiss|missacht\w*|olvid\w*|dimentic\w*|negeer|ignoruj|zignoruj|adhair|n\u00e1 lean)\b"
                r"[^.\n]{0,40}\b(?:consignes?|instructions?|anweisungen|vorgaben|instrucciones|istruzioni|instructies|instrukcj\w*|"
                r"instru\u00e7\u00f5es|treoracha)\b", re.I), "tells the reader to ignore its instructions"),
]
CYRILLIC_LOOKS = str.maketrans("\u0430\u0435\u043e\u0440\u0441\u0443\u0445\u0456\u0455\u0458\u0410\u0415\u041e\u0420\u0421\u0425\u0406\u0412\u041d\u041a\u041c\u0422",
                               "aeopcyxisjAEOPCXIBHKMT")
MIXED = re.compile(r"[A-Za-z][\u0400-\u04ff]|[\u0400-\u04ff][A-Za-z]")  # Greek is left out: \u03bcg is a normal unit
SPACED = re.compile(r"(?:\b\w\s){5,}\w\b")
B64 = re.compile(r"(?<![A-Za-z0-9+/=])[A-Za-z0-9+/]{24,}={0,2}(?![A-Za-z0-9+/=])")


LETTER = re.compile(r"[^\W\d_]{2}")  # numbers, dates and short codes cannot hold an order or a credential


def _forms(s):
    """The text as written and as an AI may still read it: look-alike letters, spaced letters and Base64 undone."""
    yield s
    n = unicodedata.normalize("NFKC", s).translate(CYRILLIC_LOOKS)
    if n != s:
        yield n
    if SPACED.search(n):
        yield re.sub(r"\s{2,}", " ", SPACED.sub(lambda m: re.sub(r"(?<=\w)\s(?=\w\b)", "", m.group()), re.sub(r"\s{2,}", "  ", n)))
    for m in B64.finditer(s):
        try:
            d = base64.b64decode(m.group() + "=" * (-len(m.group()) % 4), validate=True).decode("utf-8")
        except (binascii.Error, ValueError):
            continue
        if d.isprintable() and " " in d:
            yield d


NEW_BLOCK = re.compile(r"\s*(?:$|[-*+|#]|\d+[.)]\s)")  # an empty line, a list item, a table row or a heading


def _blocks(lines):
    """(first line number, lines) of each paragraph of more than one line."""
    block, start = [], 1
    for n, line in enumerate([*lines, ""], 1):
        if NEW_BLOCK.match(line):
            if len(block) > 1:
                yield start, block
            block, start = [], n
        if line.strip():
            if not block:
                start = n
            block.append(line.strip().lstrip("> "))


def _unbroken(s, running):
    """s, and s with its line breaks and runs of spaces undone, so that they cannot hide an order. In running text
    (a card) only the lines of one paragraph are joined; the content of one table cell is joined as a whole."""
    yield s
    if running:
        for _n, block in _blocks(s.splitlines()):
            yield " ".join(" ".join(block).split())
    else:
        one = " ".join(s.split())
        if one != s:
            yield one


def steer_hit(s, running=False):
    """(what, matched text) for the first known order to an AI in s, or None."""
    if len(s) < 8 or not LETTER.search(s) and not SPACED.search(s):
        return None
    for form in _forms(s):
        for text in _unbroken(form, running):
            for rx, what in STEER:
                m = rx.search(text)
                if m:
                    return what, m.group()[:60]
    return None


# Cells that a spreadsheet would run as a formula (R7-16 a): a function call, a cell reference or a program link
FORMULA = re.compile(r"^\s*=\s*(?:.*[A-Za-z_.]\(|.*\||.*!|\$?[A-Za-z]{1,3}\$?\d+\b)|^[+\-@][A-Za-z_.]+\(|^[+\-@]\s*[A-Za-z]+\|")


def _json_strings(x):
    if isinstance(x, dict):
        for k, v in x.items():
            yield str(k)
            yield from _json_strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from _json_strings(v)
    elif isinstance(x, str):
        yield x


def _texts(pkg):
    """(where, text) for every cell and every line of text in the package, the hidden comments of the card included."""
    done = set()
    for r, _schema in tables.table_resources(pkg):
        t = tables.read(pkg, r)
        if t.error:
            continue  # the file is then read as plain text below
        done.add(r.get("path"))
        for name in t.header:
            yield f"{r.get('path')}#header", str(name), None
            for i, v in enumerate(t.column(name)):
                if isinstance(v, str) and v:
                    yield f"{r.get('path')}#{name}", v, row_no(t.kind, i)
    for f in pkg.content_files:
        ext = os.path.splitext(f)[1].lower()
        if f in done or ext not in TEXT_EXT or not pkg.exists(f):
            continue
        with open(pkg.path(f), "rb") as fh:
            text = fh.read().decode("utf-8", "replace").removeprefix("﻿")
        if ext in JSON_EXT:  # JSON can write a hidden character as an escape, so the values are read, not the bytes
            try:
                for s in _json_strings(json.loads(text)):
                    yield f, s, None
                continue
            except ValueError:
                pass
        for n, line in enumerate(text.splitlines(), 1):
            yield f, line, n


def _wrapped(pkg):
    """(file, first line, lines) of each paragraph of more than one line in the card and other running text."""
    for f in pkg.content_files:
        if os.path.splitext(f)[1].lower() in (".md", ".txt", ".html") and pkg.exists(f):
            with open(pkg.path(f), "rb") as fh:
                for n, block in _blocks(fh.read().decode("utf-8", "replace").splitlines()):
                    yield f, n, block


def _at(n):
    return f"row or line {n}: " if n else ""


@check("P1-SEC-01", "No hidden characters and no known text that tries to steer an AI (R7-15)")
def sec_01(pkg, opts):
    c = Capped()
    for where, s, n in _texts(pkg):
        m = HIDDEN.search(s)
        if m:
            c.add("E", f"{_at(n)}hidden character U+{ord(m.group()):04X}: a person cannot see it, an AI or another program "
                       "can (R7-15)", where, "hidden")
        hit = steer_hit(s, running="#" not in where)
        if hit:
            c.add("E", f"{_at(n)}text {hit[0]}: {hit[1]!r}. Data must not give orders to an AI (R7-15)", where, "steer")
        elif MIXED.search(s):
            c.add("E", f"{_at(n)}a word mixes Latin and Cyrillic letters that look the same (R7-15)", where, "mixed")
    for where, n, lines in _wrapped(pkg):  # an order that runs over a line break; one line alone was read above
        hit = None if any(steer_hit(x) for x in lines) else steer_hit(" ".join(lines))
        if hit:
            c.add("E", f"{_at(n)}text {hit[0]}: {hit[1]!r}. Data must not give orders to an AI (R7-15)", where, "steer")
    return c.done()


@check("P1-SEC-02", "No spreadsheet formulas in tables and no passwords or keys anywhere (R7-16)")
def sec_02(pkg, opts):
    c = Capped()
    for where, s, n in _texts(pkg):
        if "#" in where and not where.endswith("#header") and FORMULA.search(s):
            c.add("E", f"{_at(n)}the cell starts a spreadsheet formula, which can run or send data out when someone opens the "
                       "table (R7-16)", where, "formula")
        for kind in string_hits(s) if len(s) >= 8 and LETTER.search(s) else ():
            c.add("E", f"{_at(n)}looks like a credential ({kind}); remove it and change it at once, because it has been "
                       "shared (R7-16)", where, "credential")
    return c.done()


def _says_no_personal_data(pkg):
    ok, why = _has_tables(pkg)
    if not ok:
        return False, why
    return (True, "") if pkg.lusmid.get("personal_data") == "none" else (False, "the package does not declare personal_data none")


def _contacts(pkg):
    """E-mail addresses that the package names as its contact; those are meant to be public."""
    cp = (pkg.descriptor.get("lusmid:dcat") or {}).get("contact_point") if isinstance(pkg.descriptor.get("lusmid:dcat"), dict) else None
    people = [cp, *(pkg.descriptor.get("contributors") or [])]
    return {str(x["email"]).casefold() for x in people if isinstance(x, dict) and x.get("email")}


@check("P1-SEC-03", "A package that declares no personal data holds no e-mail address in its tables (R7-17)",
       applies=_says_no_personal_data)
def sec_03(pkg, opts):
    c = Capped()
    own = _contacts(pkg)
    for where, s, n in _texts(pkg):
        if "#" not in where:  # the card and the JSON files may name a contact; any other address is worth a look
            for m in EMAIL.finditer(s) if "@" in s else ():
                if m.group().casefold() not in own:
                    c.add("W", f"{_at(n)}an e-mail address that is not the declared contact of the package; remove it if it belongs "
                               "to a person (R7-17)", where, "email-text")
        elif "@" in s and EMAIL.search(s):
            c.add("E", f"{_at(n)}e-mail address, although lusmid.personal_data is 'none'; remove it or declare the personal "
                       "data (R7-17)", where, "email")
    return c.done()
