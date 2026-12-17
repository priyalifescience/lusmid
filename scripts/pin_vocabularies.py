"""CC-30 (spec 8.4, 8.7, R7-07): the pinned vocabulary files and the ISO 4217 list derived from two SIX Group lists.

The stored files sit in src/lusmid/data/vocab/ with their sha256 in data/vocab/SOURCES.json; they were fetched once
from their publishers (URLs in SOURCES.json) and are never fetched at check time (R15-03).

The two SIX lists are not stored, because SIX's website terms do not allow copying (THIRD_PARTY_NOTICES.md).
SOURCES.json pins their URL and sha256 ("not_stored") and the sha256 of data/iso4217.json ("derived"), which holds:

  active    = every <Ccy> of ISO 4217 List One (current currency and funds codes)
  withdrawn = every <Ccy> of List Three (historic denominations) that is not active

  python scripts/pin_vocabularies.py --check               # stored files and data/iso4217.json match their pins
  python scripts/pin_vocabularies.py --check --lists DIR   # also derive iso4217.json again from your own download
  python scripts/pin_vocabularies.py --lists DIR           # rewrite data/iso4217.json from your own download

DIR holds iso4217_list_one.xml and iso4217_list_three.xml with the pinned sha256. Exit 1 on any difference.
"""
import argparse
import hashlib
import json
import os
import sys
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "src", "lusmid", "data")
VOCAB = os.path.join(DATA, "vocab")
ISO = os.path.join(DATA, "iso4217.json")


def sources():
    with open(os.path.join(VOCAB, "SOURCES.json"), encoding="utf-8") as f:
        return json.load(f)


def hash_problems(files, folder):
    out = []
    for name, e in files.items():
        p = os.path.join(folder, name)
        if not os.path.isfile(p):
            out.append(f"{name}: missing")
            continue
        with open(p, "rb") as f:
            got = hashlib.sha256(f.read()).hexdigest()
        if got != e["sha256"]:
            out.append(f"{name}: sha256 {got}, pinned {e['sha256']}")
    return out


def iso4217(src, lists):
    one = ET.parse(os.path.join(lists, "iso4217_list_one.xml")).getroot()
    three = ET.parse(os.path.join(lists, "iso4217_list_three.xml")).getroot()
    active = sorted({e.findtext("Ccy").strip() for e in one.iter("CcyNtry") if (e.findtext("Ccy") or "").strip()})
    hist = {e.findtext("Ccy").strip() for e in three.iter("HstrcCcyNtry") if (e.findtext("Ccy") or "").strip()}
    files = src["not_stored"]["files"]
    f1, f3 = files["iso4217_list_one.xml"], files["iso4217_list_three.xml"]
    return {
        "source": ("ISO 4217 code values as published by the maintenance agency (SIX Group): 'active' is every code "
                   "of List One, 'withdrawn' every code of List Three that is not in List One. Derived by "
                   "scripts/pin_vocabularies.py (CC-30, spec 8.4). The lists themselves are not stored: see "
                   "THIRD_PARTY_NOTICES.md."),
        "list_one": {"url": f1["url"], "published": one.get("Pblshd"), "sha256": f1["sha256"]},
        "list_three": {"url": f3["url"], "published": three.get("Pblshd"), "sha256": f3["sha256"]},
        "active": active,
        "withdrawn": sorted(hist - set(active)),
    }


def text(d):
    return json.dumps(d, indent=2, ensure_ascii=False) + "\n"


def main(argv):
    ap = argparse.ArgumentParser(description="Pinned vocabulary files and data/iso4217.json")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--lists", metavar="DIR")
    a = ap.parse_args(argv)
    if not a.check and not a.lists:
        ap.error("give --check, --lists DIR, or both")
    src = sources()
    bad = hash_problems(src["files"], VOCAB)
    if a.check:
        bad += hash_problems(src["derived"], DATA)
    if a.lists:
        bad += hash_problems(src["not_stored"]["files"], a.lists)
    for b in bad:
        print(f"MISS {b}")
    if bad:
        return 1
    if a.lists:
        want = text(iso4217(src, a.lists))
        if a.check:
            with open(ISO, encoding="utf-8") as f:
                if f.read() != want:
                    print("data/iso4217.json differs from the pinned lists")
                    return 1
        else:
            with open(ISO, "w", encoding="utf-8", newline="\n") as f:
                f.write(want)
            sha = hashlib.sha256(want.encode("utf-8")).hexdigest()
            print(f"data/iso4217.json written; put this sha256 in SOURCES.json (derived): {sha}")
            return 0
    print("data/iso4217.json up to date")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
