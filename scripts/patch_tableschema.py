"""Make vendor/<profile>.lusmid-patched.json for the three Data Package v2 profiles from the unmodified Data Package v2 profile (P12, spec issue 38).

The Table Schema v2 text defines a `list` field type ("new" in the v2.0 changelog, 26 June 2024), but the published
profile https://datapackage.org/profiles/2.0/tableschema.json (downloaded 2026-12-09) has no `list` entry. This
script copies each profile (all three carry an inline Table Schema) and adds a `list` field subschema built from
the text:
  delimiter: default ","; itemType: one of string, integer, boolean, number, datetime, date, time (the text spells
  "datetme", a typo); format: default only.
The original file stays byte for byte in vendor/tableschema.json. Run: python scripts/patch_tableschema.py
"""
import copy
import hashlib
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VENDOR = os.path.join(ROOT, "src", "lusmid", "data", "schemas", "vendor")


def _list_field(base):
    lst = copy.deepcopy(base)
    lst["title"] = "List Field"
    lst["description"] = ("The field contains data that is an ordered one-level depth collection of primitive values "
                          "with a fixed item type. [LUSMID patch: from the Table Schema v2 text; missing from the "
                          "published 2.0 profile]")
    props = lst["properties"]
    props["type"] = {"type": "string", "enum": ["list"]}
    props["format"] = {"enum": ["default"], "default": "default"}
    props["delimiter"] = {"type": "string", "minLength": 1, "default": ","}
    props["itemType"] = {"type": "string",
                         "enum": ["string", "integer", "boolean", "number", "datetime", "date", "time"],
                         "default": "string"}
    return lst


def _patch(node):
    """Append a list field next to every inline 'Array Field' subschema. Returns how many places were patched."""
    n = 0
    if isinstance(node, dict):
        one_of = node.get("oneOf")
        if isinstance(one_of, list) and any(isinstance(x, dict) and x.get("title") == "Array Field" for x in one_of):
            if any(isinstance(x, dict) and x.get("properties", {}).get("type", {}).get("enum") == ["list"]
                   for x in one_of):
                raise SystemExit("upstream profile already has a list field type: drop the patch")
            one_of.append(_list_field(next(x for x in one_of if x.get("title") == "Array Field")))
            n += 1
        for v in node.values():
            n += _patch(v)
    elif isinstance(node, list):
        for v in node:
            n += _patch(v)
    return n


def main():
    for name in ("datapackage", "dataresource", "tableschema"):
        src = os.path.join(VENDOR, name + ".json")
        raw = open(src, "rb").read()
        d = json.loads(raw)
        n = _patch(d)
        if n == 0:
            raise SystemExit(f"{name}.json: no inline Table Schema field list found")
        d["$comment"] = (f"LUSMID local patch of https://datapackage.org/profiles/2.0/{name}.json (sha256 "
                         f"{hashlib.sha256(raw).hexdigest()}): adds the `list` field type defined in the Table "
                         f"Schema v2 text ({n} place(s)). Made by scripts/patch_tableschema.py.")
        out = os.path.join(VENDOR, name + ".lusmid-patched.json")
        with open(out, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(d, indent=2, ensure_ascii=False) + "\n")
        print(f"wrote {out} ({n} place(s))")


if __name__ == "__main__":
    main()
