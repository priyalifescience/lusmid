"""Level 1 card and wording checks: P1-CARD-01 (R11-01, R11-03, R11-04) and P1-LNT-01 (R15-11, R15-12)."""
import json
import re

from .. import cards, rules, schemas, tables
from ..registry import Finding, check


@check("P1-CARD-01", "README.md card: front matter, the seven sections, a 'Not for' list, author and reviewer roles")
def card_01(pkg, opts):
    out = []
    fm, body, secs, err = cards.read(pkg)
    if err and fm is None and not body:
        return [Finding("E", err, "README.md")]
    if err:
        out.append(Finding("E", err + " (R11-01)", "README.md"))
    else:
        for path, msg in schemas.errors(schemas.CARD_IRI, fm):
            out.append(Finding("E", f"front matter {path}: {msg} (R11-03)", "README.md"))
        if isinstance(fm, dict) and fm.get("lusmid_review_status") == "pending":
            # CC-14 (R11-03a): one error in place of the missing review fields; the card meets R11-03 only once
            # the review is done, the fields are filled and the key is removed
            out.append(Finding("E", "card review pending: lusmid_review_status is pending, so the author role, "
                                    "reviewer role and review date are not yet recorded (R11-03a)", "README.md"))
    for name in cards.SECTIONS:
        key = cards.norm_heading(name)
        if key not in secs:
            out.append(Finding("E", f"level-2 heading '## {name}' is missing (R11-01)", "README.md"))
        elif not re.sub(r"^#{3,6}[^\n]*$", "", re.sub(r"<!--.*?-->", "", secs[key], flags=re.S), flags=re.M).strip():
            # template questions sit in HTML comments and do not count as content (R11-02)
            out.append(Finding("E", f"section '{name}' is empty (R11-01)", "README.md"))
    if "uses" in secs and not cards.not_for_items(secs["uses"]):
        out.append(Finding("E", "the Uses section has no non-empty 'Not for' list (R11-04)", "README.md"))
    return out


# ---- P1-LNT-01 ----------------------------------------------------------------------------------

def _texts(pkg):
    """(where, text) for exactly the R15-11 paths."""
    fm, body, secs, err = cards.read(pkg)
    if body:
        yield "README.md (card body)", body
    for r in pkg.resources:
        rn = r.get("name") or r.get("path")
        if isinstance(r.get("description"), str):
            yield f"resource {rn} description", r["description"]
        sch = r.get("schema")
        if not isinstance(sch, dict) and tables.is_table(r):
            from ..tables import table_schema
            sch = table_schema(pkg, r)
        for f in (sch or {}).get("fields") or [] if isinstance(sch, dict) else []:
            if isinstance(f, dict) and isinstance(f.get("description"), str):
                yield f"resource {rn} field {f.get('name')} description", f["description"]
    if pkg.exists("badge.svg"):
        try:
            with open(pkg.path("badge.svg"), encoding="utf-8") as fh:
                svg = fh.read()
            yield "badge.svg text", re.sub(r"<[^>]+>", " ", svg)
        except UnicodeDecodeError:
            pass
    if pkg.exists("crosswalk.json"):
        try:
            with open(pkg.path("crosswalk.json"), encoding="utf-8") as fh:
                cw = json.load(fh)
        except (ValueError, UnicodeDecodeError):
            cw = None
        rows = cw.get("rows") if isinstance(cw, dict) else cw
        for i, row in enumerate(rows if isinstance(rows, list) else []):
            if not isinstance(row, dict):
                continue
            for col in ("lusmid_artefacts", "notes"):  # never the expectation column (R15-11)
                v = row.get(col)
                if isinstance(v, list):
                    v = " ; ".join(str(x) for x in v)
                if isinstance(v, str):
                    yield f"crosswalk.json row {i + 1} {col}", v


# A column may say that a medicine was approved or a listing certified (R15-12). It is a claim only when the text
# speaks of the data itself or of a GxP rule.
ABOUT_PACKAGE = re.compile(r"\b(?:this|these|the|our|all) (?:data(?:set)?|data set|package|file|table|column|field|record|value|tool|system|software)s?\b|"
                           r"lusmid|\b(?:G[MLCDV]P|GxP|ALCOA|Annex \d+|Part 11|for (?:release|use|AI))\b", re.I)
PRODUCT_TERMS = {"approved", "certified", "certification"}
IN_COLUMN = "approval or certification of a product, in a column description"


@check("P1-LNT-01", "Wording lint: no compliance or certification claims (R15-11, R15-12)")
def lnt_01(pkg, opts):
    out, exempt = [], {}
    for where, text in _texts(pkg):
        hits, used = rules.lint(text)
        if " field " in where and not ABOUT_PACKAGE.search(text):
            kept = [h for h in hits if h[0] != "en" or h[1] not in PRODUCT_TERMS]
            used = used + [IN_COLUMN] if len(kept) < len(hits) else used
            hits = kept
        for lang, term, matched in hits:
            out.append(Finding("E", f"claim wording {matched!r} ({lang} term '{term}'): a self-check never claims "
                                    "compliance, certification or approval (R15-11)", where))
        for phrase in used:
            exempt.setdefault(phrase, []).append(where)
    for phrase, wheres in sorted(exempt.items()):
        out.append(Finding("A", f"allow-list exemption used: '{phrase}' ({len(wheres)}x) (R15-12)", wheres[0]))
    return out
