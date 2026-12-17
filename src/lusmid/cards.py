"""Reading the dataset card README.md (clause 11): front matter, level-2 sections, the "Not for" list."""
import re

from .rules import split_card

SECTIONS = ["Motivation", "Composition", "Collection", "Preprocessing/cleaning/labelling", "Uses", "Distribution",
            "Maintenance"]

H2 = re.compile(r"^##[ \t]+(.+?)[ \t]*#*[ \t]*$", re.M)
NOT_FOR = re.compile(r"^[ \t]*(?:#{3,6}[ \t]+)?(\*\*)?not for(\*\*)?[ \t]*:?(\*\*)?[ \t]*:?[ \t]*$", re.I | re.M)
LIST_ITEM = re.compile(r"^[ \t]*(?:[-*+]|\d+[.)])[ \t]+(\S.*)$")
COMMENT = re.compile(r"<!--.*?-->", re.S)
FENCE = re.compile(r"^(```|~~~).*?^\1[ \t]*$", re.M | re.S)


def norm_heading(h: str) -> str:
    """R11-01: case-insensitive, ignoring spaces around slashes."""
    return re.sub(r"\s*/\s*", "/", h.strip()).casefold()


SETEXT = re.compile(r"^(?![ \t]*(?:[-*+>#]|\d+[.)])[ \t])([^\n]*\S[^\n]*)\n[ \t]{0,3}-{2,}[ \t]*$", re.M)


def _blank(m):
    """Same-length replacement that keeps line breaks, so offsets stay aligned."""
    return re.sub(r"[^\n]", " ", m.group(0))


def sections(body: str) -> dict:
    """{normalised heading: section text} for every level-2 heading (ATX `## x` or setext `x` over `---`).
    Headings inside code fences or HTML comments do not count, and HTML comments are not content. Offsets are
    taken and sliced on texts of the same length. Later duplicates are kept under 'heading#2' and so on."""
    nocomment = COMMENT.sub(_blank, body)          # template questions in HTML comments are not content
    masked = FENCE.sub(_blank, nocomment)          # headings inside code fences do not count
    marks = [(m.start(), m.end(), m.group(1)) for m in H2.finditer(masked)]
    marks += [(m.start(), m.end(), m.group(1)) for m in SETEXT.finditer(masked)
              if not re.fullmatch(r"[ \t]*-{2,}[ \t]*", m.group(1))]
    marks.sort()
    out = {}
    for i, (start, end_h, title) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else len(body)
        key = norm_heading(title)
        k, n = key, 1
        while k in out:
            n += 1
            k = f"{key}#{n}"
        out[k] = nocomment[end_h:end].strip()
    return out


def not_for_items(uses_text: str) -> list:
    """Items of the list that follows a 'Not for' line in the Uses section."""
    m = NOT_FOR.search(uses_text)
    if not m:
        return []
    items = []
    for line in uses_text[m.end():].splitlines():
        if not line.strip():
            if items:
                break
            continue
        li = LIST_ITEM.match(line)
        if not li:
            break
        items.append(li.group(1).strip())
    return items


def uses_without_not_for(uses_text: str) -> str:
    m = NOT_FOR.search(uses_text)
    if not m:
        return uses_text.strip()
    rest = uses_text[m.end():].splitlines()
    i = 0
    while i < len(rest) and (not rest[i].strip() or LIST_ITEM.match(rest[i])):
        i += 1
    return (uses_text[:m.start()] + "\n".join(rest[i:])).strip()


def read(pkg):
    """(front matter or None, body, sections, error) for the package's README.md."""
    if not pkg.exists("README.md"):
        return None, "", {}, "README.md not found"
    try:
        with open(pkg.path("README.md"), encoding="utf-8") as f:
            text = f.read()
    except UnicodeDecodeError:
        return None, "", {}, "README.md is not UTF-8"
    fm, body, err = split_card(text)
    return fm, body, sections(body), err


def plain(text: str) -> str:
    """Markdown section text as one plain paragraph (for Croissant RAI fields)."""
    t = re.sub(r"^#{3,6}[ \t]+", "", text, flags=re.M)
    t = re.sub(r"[*_`]", "", t)
    t = re.sub(r"^[ \t]*(?:[-*+]|\d+[.)])[ \t]+", "", t, flags=re.M)
    return re.sub(r"\s+", " ", t).strip()
