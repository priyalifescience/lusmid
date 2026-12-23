"""Partner exchange package: a manifest for GMP data files sent between a sponsor and a contract manufacturer
(CDMO/CMO) or a contract lab, so the receiver can check that every file arrived complete and unchanged.

make    lists every file with its size and sha256, records table shape (columns, rows) and composite key
        uniqueness for CSV/Excel/Parquet files, and writes exchange_manifest.json with a self-hash
        (manifest_sha256, the "manifest fingerprint").
verify  checks a received set of files against that manifest.

Background: the approach BioPhorum describes for sponsor-CMO deviation data exchange (CSV as a minimum, a composite
key, digital signatures); the marketing authorisation holder stays accountable for data a CDMO produces; the July
2025 draft of EU GMP Chapter 4 asks for periodic review of service providers. This tool does not sign or encrypt
anything and is not a transfer channel. Standard library only (it runs in the browser too); run() writes no files.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import re

from .. import __version__
from ..qms_import import norm_header
from ..tabular import TableProblem, read_table
from .base import Report, ToolProblem

COMMAND = "exchange"
TITLE = "Partner exchange package"
SUMMARY = ("Make a manifest for GMP data files you send to a partner, or check files you received against their "
           "manifest, so both sides can see that every file arrived complete and unchanged.")
HELP = ("For sponsors, contract manufacturers and contract labs that exchange deviations, test results, batch "
        "records or stability data. The sender picks the files and makes exchange_manifest.json. The receiver "
        "picks the files received and the manifest, and runs verify. The tool does not sign or encrypt anything: "
        "record the manifest fingerprint in your quality agreement records or QMS, or sign the manifest file with "
        "your own e-signature tool.")

FORMAT = "lusmid-exchange/0.1"
MANIFEST_NAME = "exchange_manifest.json"
TABLE_EXT = (".csv", ".xlsx", ".xlsm", ".parquet")
RECORD_TYPES = (("deviation", "Deviations"), ("test_results", "Test results / certificates of analysis"),
                ("batch_record", "Batch records"), ("stability", "Stability data"), ("complaint", "Complaints"),
                ("change_control", "Change controls"), ("other", "Other"))

INPUTS = [
    {"id": "files", "label": "Files being exchanged", "required": True, "multiple": True, "accept": "*",
     "help": "the files to send, or the files received (any type; a folder keeps its sub-folders)"},
    {"id": "manifest", "label": "Exchange manifest", "required": False, "multiple": False, "accept": ".json",
     "help": "exchange_manifest.json from the sender (only for mode verify)"},
]
OPTIONS = [
    {"id": "mode", "label": "What to do", "type": "select", "default": "make",
     "choices": [("make", "Make a manifest for files to send"),
                 ("verify", "Verify files received against their manifest")]},
    {"id": "sender", "label": "Sender", "type": "text", "help": "organisation sending the files"},
    {"id": "receiver", "label": "Receiver", "type": "text", "help": "organisation receiving the files"},
    {"id": "agreement", "label": "Quality agreement or contract reference", "type": "text"},
    {"id": "purpose", "label": "Purpose", "type": "text", "help": "why the files are sent, for example a monthly "
                                                                    "deviation transfer"},
    {"id": "prepared_by", "label": "Prepared by (individual ID)", "type": "text",
     "help": "the person who prepared the package, as your organisation identifies them"},
    {"id": "record_type", "label": "Record type", "type": "select", "default": "other",
     "choices": list(RECORD_TYPES)},
    {"id": "key", "label": "Composite key columns", "type": "text",
     "help": "column names that together identify one record, comma-separated, for example \"Deviation ID, Site\"; "
             "checked in every table file that has those columns"},
    {"id": "fingerprint", "label": "Expected manifest fingerprint (verify)", "type": "text",
     "help": "the manifest fingerprint the sender gave you by another route (QMS record, signed e-mail); "
             "verify then also checks that the manifest is the one the sender recorded"},
]

_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_PERSONAL = re.compile(
    r"^(name|full name|first name|last name|given name|family name|surname|forename|initials|"
    r"(patient|subject|employee|operator|analyst|person|contact|donor) (name|id|number|initials)|"
    r"patient|donor|date of birth|birth date|birthdate|dob|age|sex|gender|email|e mail|email address|"
    r"phone|telephone|mobile|phone number|home address|address|postcode|zip code|social security number|ssn|"
    r"national id|ppsn|nhs number|medical record number|mrn)$")
_PERSONAL_WORD = re.compile(r"\b(patient|e ?mail|phone|telephone|date of birth|birth date|surname)\b")


# ---- helpers ------------------------------------------------------------------------------------------------

def canonical(obj) -> bytes:
    """The bytes the manifest fingerprint is taken over: sorted keys, UTF-8, separators (",", ":")."""
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def fingerprint(manifest: dict) -> str:
    """sha256 of the canonical JSON of the manifest without its manifest_sha256 field."""
    return hashlib.sha256(canonical({k: v for k, v in manifest.items() if k != "manifest_sha256"})).hexdigest()


def path_problem(path) -> str | None:
    """Why a path cannot go in a manifest, or None. Paths are relative, with forward slashes."""
    if not isinstance(path, str) or not path.strip():
        return "the path is empty"
    if "\\" in path:
        return "the path has a backslash (use forward slashes)"
    if path.startswith("/") or re.match(r"^[A-Za-z]:", path):
        return "the path is absolute"
    parts = path.split("/")
    if any(p == ".." for p in parts):
        return "the path has a '..' part"
    if any(p in ("", ".") for p in parts):
        return "the path has an empty or '.' part"
    if any(ord(c) < 32 for c in path):
        return "the path has a control character"
    return None


def _norm_path(name: str) -> str:
    return str(name).replace("\\", "/")


def _base(path: str) -> str:
    return path.rsplit("/", 1)[-1]


def _size(n: int) -> str:
    for unit in ("bytes", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n} {unit}" if unit == "bytes" else f"{n:.1f} {unit}"
        n /= 1024


def _parse_key(text: str) -> list:
    return [k.strip() for k in (text or "").split(",") if k.strip()]


def _is_table_name(path: str) -> bool:
    return path.lower().endswith(TABLE_EXT)


def _read(path: str, data: bytes):
    """(table dict or None, problem text or None) for a table-type file."""
    if not data:
        return None, "the file is empty"
    try:
        return read_table(data, path), None
    except TableProblem as e:
        return None, str(e)


def _key_check(table: dict, key: list):
    """(key_unique True/False/None, duplicates [(values, count)], blank rows, missing columns)."""
    if not key:
        return None, [], 0, []
    normed = {norm_header(c): i for i, c in reversed(list(enumerate(table["columns"])))}
    idx, missing = [], []
    for k in key:
        if k in table["columns"]:
            idx.append(table["columns"].index(k))
        elif norm_header(k) in normed:
            idx.append(normed[norm_header(k)])
        else:
            missing.append(k)
    if missing:
        return None, [], 0, missing
    counts, blank = {}, 0
    for r in table["rows"]:
        vals = tuple(r[i] for i in idx)
        if any(v == "" for v in vals):
            blank += 1
        counts[vals] = counts.get(vals, 0) + 1
    dups = sorted((v, n) for v, n in counts.items() if n > 1)
    return not dups, dups, blank, []


def _personal_columns(columns) -> list:
    out = []
    for c in columns:
        n = norm_header(c)
        if _PERSONAL.match(n) or _PERSONAL_WORD.search(n):
            out.append(c)
    return out


def _is_manifest_bytes(data: bytes) -> bool:
    try:
        m = json.loads(data.decode("utf-8-sig"))
    except (ValueError, UnicodeDecodeError):
        return False
    return isinstance(m, dict) and str(m.get("format", "")).startswith("lusmid-exchange/")


def _items(inputs: dict, role: str):
    return [(_norm_path(n), d) for n, d in (inputs.get(role) or [])]


def _key_section(rep, rows, key, verify=False):
    if not key:
        return
    if not rows:
        rep.section("Composite key check", status="warn",
                    text=f"No table file has all the key columns ({', '.join(key)}). Check the column names.")
        return
    worst = "warn" if any(r[1] != "unique" for r in rows) else "pass"
    rep.section("Composite key check", status=worst, columns=["File", "Result", "Duplicate key values (rows)"],
                rows=rows, text=f"Key: {', '.join(key)}. Each combination of these values should appear once in a "
                                "file. Duplicates can mean double entries or a key that does not identify a record."
                + (" Duplicates were already in the sent files if the file matches its manifest." if verify else ""))


def _dup_text(dups, limit=20) -> str:
    shown = "; ".join(" + ".join(v) + f" ({n})" for v, n in dups[:limit])
    return shown + (f"; and {len(dups) - limit} more" if len(dups) > limit else "")


# ---- make ---------------------------------------------------------------------------------------------------

def _make(inputs: dict, o: dict) -> Report:
    rep = Report(COMMAND, TITLE)
    rep.options(o)
    key = _parse_key(o.get("key"))
    files = _items(inputs, "files")
    warnings, refused = [], []

    kept = []
    for path, data in files:
        if _base(path) == MANIFEST_NAME and _is_manifest_bytes(data):
            rep.note(f"{path} is an earlier exchange manifest; it was left out of the new one.")
            continue
        kept.append((path, data))
    seen = {}
    for path, data in kept:
        why = path_problem(path)
        if why:
            refused.append([path, why])
        seen[path] = seen.get(path, 0) + 1
    refused += [[p, f"the same path appears {n} times"] for p, n in sorted(seen.items()) if n > 1]
    if not kept:
        refused.append(["(none)", "no files to list"])
    if refused:
        rep.section("Paths that cannot go in a manifest", status="fail", columns=["Path", "Problem"], rows=refused,
                    text="Manifest paths must be relative, with forward slashes, without '..', and each path once. "
                         "Rename or move the files and run again.")
        rep.verdict("fail", f"No manifest was made: {len(refused)} path problem(s).")
        return rep

    entries, table_rows, key_rows, personal = [], [], [], []
    for path, data in sorted(kept):
        rep.input("files", path, data)
        ent = {"path": path, "size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        shape = ""
        if not data:
            warnings.append(f"{path} is empty (0 bytes).")
        elif _is_table_name(path):
            t, prob = _read(path, data)
            if prob:
                warnings.append(f"{path} could not be read as a table ({prob}); only its size and sha256 are listed.")
            else:
                uniq, dups, blank, missing = _key_check(t, key)
                ent["table"] = {"columns": list(t["columns"]), "rows": len(t["rows"]), "key_unique": uniq}
                shape = f"{len(t['rows'])} rows, {len(t['columns'])} columns"
                for n in t["notes"]:
                    rep.note(f"{path}: {n}")
                if key and not missing:
                    key_rows.append([path, "unique" if uniq else f"{len(dups)} duplicated value(s)", _dup_text(dups)])
                    if dups:
                        warnings.append(f"{path}: {len(dups)} composite key value(s) appear more than once.")
                    if blank:
                        key_rows.append([path, f"{blank} row(s) with an empty key value", ""])
                        warnings.append(f"{path}: {blank} row(s) have an empty value in a key column.")
                elif key and len(missing) < len(key):
                    rep.note(f"{path} has only some of the key columns (missing: {', '.join(missing)}); "
                             "the key was not checked there.")
                pc = _personal_columns(t["columns"])
                if pc:
                    personal.append(f"{path}: {', '.join(pc)}")
        entries.append(ent)
        table_rows.append([path, str(len(data)), ent["sha256"], shape])

    for field, label in (("sender", "Sender"), ("receiver", "Receiver"), ("prepared_by", "Prepared by")):
        if not o.get(field):
            warnings.append(f"{label} is not filled in, so the manifest does not show it.")
    if key and not key_rows:
        warnings.append(f"No table file has all the key columns ({', '.join(key)}).")

    manifest = {
        "format": FORMAT,
        "created_at": _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat(),
        "sender": o.get("sender") or "",
        "receiver": o.get("receiver") or "",
        "agreement_ref": o.get("agreement") or "",
        "purpose": o.get("purpose") or "",
        "record_type": o.get("record_type") or "other",
        "prepared_by": o.get("prepared_by") or "",
        "tool": f"lusmid {__version__}",
        "key": key,
        "files": entries,
    }
    manifest["manifest_sha256"] = fingerprint(manifest)
    text = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    rep.attach(MANIFEST_NAME, text, "application/json", "Exchange manifest (send it with the files)")

    tables = [e for e in entries if "table" in e]
    total = sum(e["size"] for e in entries)
    rep.tile("Files", len(entries))
    rep.tile("Total size", _size(total), note=f"{total} bytes" if total >= 1024 else None)
    rep.tile("Tables", len(tables))
    rep.tile("Table rows", sum(e["table"]["rows"] for e in tables))
    rep.tile("Manifest fingerprint", manifest["manifest_sha256"][:16] + "...", note="full value below")

    rep.section("Manifest", columns=["Field", "Value"], rows=[
        ["Format", FORMAT], ["Created (UTC)", manifest["created_at"]], ["Sender", manifest["sender"]],
        ["Receiver", manifest["receiver"]], ["Quality agreement / contract", manifest["agreement_ref"]],
        ["Purpose", manifest["purpose"]], ["Record type", manifest["record_type"]],
        ["Prepared by", manifest["prepared_by"]], ["Composite key", ", ".join(key)],
        ["Manifest fingerprint (manifest_sha256)", manifest["manifest_sha256"]],
        ["SHA-256 of the manifest file", hashlib.sha256(text.encode("utf-8")).hexdigest()]])
    rep.section("Files in the manifest", columns=["Path", "Size (bytes)", "SHA-256", "Table"], rows=table_rows)
    _key_section(rep, key_rows, key)
    if warnings:
        rep.section("Warnings", status="warn", items=warnings)
    if personal:
        rep.section("Columns that may hold personal data", status="info", items=personal,
                    text="These column names suggest personal data (names, contact details, dates of birth, "
                         "patient or subject details). Check that sending them is covered by your agreement and "
                         "data protection rules, or remove or pseudonymise them first.")
    rep.section("What to do next", items=[
        f"Send the files together with {MANIFEST_NAME}, unchanged, by your agreed transfer route.",
        f"Record the manifest fingerprint {manifest['manifest_sha256']} in your QMS or quality agreement records, "
        "or sign the manifest file with your own e-signature tool. This tool does not sign anything.",
        "Give the receiver the fingerprint by a second route (for example in the QMS record or a signed e-mail), "
        "so they can check the manifest itself, not only the files.",
        "Ask the receiver to run this tool in verify mode and keep the report with the transfer record."])
    rep.note("The manifest self-hash shows accidental changes to the manifest. It does not prove who made it: "
             "anyone can make a new manifest. The fingerprint recorded or signed by the sender does that.")
    if warnings:
        rep.verdict("warn", f"Manifest made for {len(entries)} files, with {len(warnings)} warning(s) to review.")
    else:
        rep.verdict("pass", f"Manifest made for {len(entries)} files.")
    return rep


# ---- verify -------------------------------------------------------------------------------------------------

def _load_manifest(item):
    """(manifest dict or None, list of problems)."""
    name, data = item
    try:
        m = json.loads(data.decode("utf-8-sig"))
    except UnicodeDecodeError:
        return None, [f"{name} is not UTF-8 text."]
    except ValueError as e:
        return None, [f"{name} is not valid JSON ({e.msg}, line {e.lineno})."]
    if not isinstance(m, dict):
        return None, [f"{name} is not a JSON object."]
    fmt = m.get("format")
    if fmt != FORMAT:
        if isinstance(fmt, str) and fmt.startswith("lusmid-exchange/"):
            return None, [f"Manifest format {fmt} is not known to this version of the tool (it reads {FORMAT})."]
        return None, [f"{name} is not an exchange manifest (format {fmt!r}, expected {FORMAT})."]
    probs = []
    files = m.get("files")
    if not isinstance(files, list):
        return None, ["The manifest has no list of files."]
    seen = set()
    for i, f in enumerate(files):
        if not isinstance(f, dict):
            probs.append(f"File entry {i + 1} is not an object.")
            continue
        p = f.get("path")
        why = path_problem(p)
        if why:
            probs.append(f"File entry {i + 1} ({p!r}): {why}.")
        elif p in seen:
            probs.append(f"The path {p} is listed more than once.")
        seen.add(p)
        if not isinstance(f.get("size"), int) or isinstance(f.get("size"), bool) or f["size"] < 0:
            probs.append(f"File entry {i + 1} ({p}): size is not a whole number.")
        if not isinstance(f.get("sha256"), str) or not _HEX64.match(f["sha256"]):
            probs.append(f"File entry {i + 1} ({p}): sha256 is not 64 lower-case hex characters.")
        t = f.get("table")
        if t is not None and (not isinstance(t, dict) or not isinstance(t.get("columns"), list)
                              or not isinstance(t.get("rows"), int)):
            probs.append(f"File entry {i + 1} ({p}): the table record needs columns (a list) and rows (a number).")
    if not isinstance(m.get("key", []), list):
        probs.append("The key field is not a list.")
    return m, probs


def _match(listed: list, received: list):
    """Pair manifest paths with received paths. Returns ({manifest path: received path}, {received path: how})."""
    pairs, how = {}, {}
    rec_set = set(received)
    for p in listed:
        if p in rec_set:
            pairs[p] = p
            how[p] = "path"
    free_l = [p for p in listed if p not in pairs]
    free_r = [r for r in received if r not in how]
    # received under an extra top folder, or without some leading folders
    for p in list(free_l):
        cands = [r for r in free_r if r.endswith("/" + p) or p.endswith("/" + r)]
        if len(cands) == 1 and sum(1 for q in free_l if cands[0].endswith("/" + q) or q.endswith("/" + cands[0])) == 1:
            pairs[p] = cands[0]
            how[cands[0]] = "folder" if "/" in cands[0] else "name"
            free_l.remove(p)
            free_r.remove(cands[0])
    # loose files: by file name when it is unique on both sides
    for p in list(free_l):
        b = _base(p)
        cl = [q for q in free_l if _base(q) == b]
        cr = [r for r in free_r if _base(r) == b]
        if len(cl) == 1 and len(cr) == 1:
            pairs[p] = cr[0]
            how[cr[0]] = "name"
            free_l.remove(p)
            free_r.remove(cr[0])
    return pairs, how


def _verify(inputs: dict, o: dict) -> Report:
    rep = Report(COMMAND, TITLE)
    rep.options(o)
    mitem = (inputs.get("manifest") or [None])[0]
    rep.input("manifest", _norm_path(mitem[0]), mitem[1])
    m, probs = _load_manifest(mitem)
    if m is None:
        rep.section("Manifest", status="fail", items=probs)
        rep.verdict("fail", "The manifest cannot be used: " + probs[0])
        return rep

    fails, warns = [], []
    stated = m.get("manifest_sha256")
    actual = fingerprint(m)
    if not stated:
        fails.append("The manifest has no manifest_sha256 (fingerprint) field.")
    elif stated != actual:
        fails.append("The manifest was changed after it was made: its fingerprint does not match its content "
                     f"(stated {stated}, content gives {actual}).")
    expected = (o.get("fingerprint") or "").strip().lower()
    if expected:
        if expected != actual:
            fails.append(f"The manifest is not the one the sender recorded: expected fingerprint {expected}, "
                         f"this manifest gives {actual}.")
        else:
            rep.note("The manifest fingerprint matches the expected fingerprint you gave.")
    fails += probs
    entries = [f for f in m["files"] if isinstance(f, dict) and not path_problem(f.get("path"))]

    received = []
    for path, data in _items(inputs, "files"):
        if data == mitem[1]:
            rep.note(f"{path} is the manifest itself; it is not counted as a received file.")
            continue
        why = path_problem(path)
        if why:
            raise ToolProblem(f"Received file {path!r}: {why}.")
        received.append((path, data))
    rec = {}
    for path, data in received:
        if path in rec:
            raise ToolProblem(f"Received file {path} was given twice.")
        rec[path] = data

    listed = [f["path"] for f in entries]
    pairs, how = _match(listed, sorted(rec))
    by_folder = sorted(r for r, h in how.items() if h == "folder")
    by_name = sorted(r for r, h in how.items() if h == "name")
    if by_folder:
        rep.note(f"{len(by_folder)} file(s) were matched to the manifest with a different top folder "
                 f"(for example {by_folder[0]}).")
    if by_name:
        rep.note(f"{len(by_name)} file(s) were matched to the manifest by file name only, because they were picked "
                 "without their folders. Each name was unique on both sides.")

    key = m.get("key") if isinstance(m.get("key"), list) and m.get("key") else _parse_key(o.get("key"))
    key = [str(k) for k in key]
    rows, key_rows = [], []
    n_ok = n_changed = n_missing = 0
    for f in entries:
        p = f["path"]
        r = pairs.get(p)
        if r is None:
            n_missing += 1
            fails.append(f"{p} is listed in the manifest but was not received.")
            rows.append([p, "", "missing", f"expected {f.get('size')} bytes"])
            continue
        data = rec[r]
        rep.input("files", r, data)
        sha = hashlib.sha256(data).hexdigest()
        detail = []
        same = len(data) == f.get("size") and sha == f.get("sha256")
        if len(data) != f.get("size"):
            detail.append(f"size {len(data)} bytes, manifest {f.get('size')}")
        if sha != f.get("sha256"):
            detail.append("sha256 differs")
        t_m = f.get("table") if isinstance(f.get("table"), dict) else None
        if t_m is not None:
            t, prob = _read(r, data)
            if prob:
                detail.append(f"cannot be read as a table now ({prob})")
                same = False
            else:
                if len(t["rows"]) != t_m.get("rows"):
                    detail.append(f"{len(t['rows'])} rows, manifest {t_m.get('rows')}")
                    same = False
                if list(t["columns"]) != list(t_m.get("columns") or []):
                    gone = [c for c in t_m.get("columns") or [] if c not in t["columns"]]
                    new = [c for c in t["columns"] if c not in (t_m.get("columns") or [])]
                    detail.append("columns differ" + (f"; missing: {', '.join(map(str, gone))}" if gone else "")
                                  + (f"; added: {', '.join(new)}" if new else "")
                                  + ("; order changed" if not gone and not new else ""))
                    same = False
                uniq, dups, blank, missing = _key_check(t, key)
                if key and not missing:
                    key_rows.append([r, "unique" if uniq else f"{len(dups)} duplicated value(s)", _dup_text(dups)])
                    if dups:
                        warns.append(f"{r}: {len(dups)} composite key value(s) appear more than once.")
                    if blank:
                        key_rows.append([r, f"{blank} row(s) with an empty key value", ""])
                        warns.append(f"{r}: {blank} row(s) have an empty value in a key column.")
        if same:
            n_ok += 1
            rows.append([p, r if r != p else "", "matches", ""])
        else:
            n_changed += 1
            fails.append(f"{p} has changed: {'; '.join(detail)}.")
            rows.append([p, r if r != p else "", "changed", "; ".join(detail)])
    extra = sorted(set(rec) - set(pairs.values()))
    for x in extra:
        rep.input("files", x, rec[x])
        warns.append(f"{x} was received but is not listed in the manifest.")
        rows.append(["", x, "not listed", f"{len(rec[x])} bytes"])

    rep.tile("Files in manifest", len(entries))
    rep.tile("Match", n_ok, "pass" if n_ok == len(entries) and entries else None)
    rep.tile("Changed", n_changed, "fail" if n_changed else None)
    rep.tile("Missing", n_missing, "fail" if n_missing else None)
    rep.tile("Not listed", len(extra), "warn" if extra else None)

    st = "pass" if stated == actual and not (expected and expected != actual) else "fail"
    rep.section("Manifest", status=st, columns=["Field", "Value"], rows=[
        ["Format", m.get("format")], ["Created (UTC)", m.get("created_at", "")], ["Sender", m.get("sender", "")],
        ["Receiver", m.get("receiver", "")], ["Quality agreement / contract", m.get("agreement_ref", "")],
        ["Purpose", m.get("purpose", "")], ["Record type", m.get("record_type", "")],
        ["Prepared by", m.get("prepared_by", "")], ["Made with", m.get("tool", "")],
        ["Composite key", ", ".join(key)], ["Manifest fingerprint (stated)", stated or ""],
        ["Manifest fingerprint (from content)", actual]],
        text="Compare the fingerprint with the one the sender recorded in the QMS or quality agreement records, "
             "or check the sender's signature on the manifest file.")
    rep.section("Files", status="fail" if (n_changed or n_missing) else ("warn" if extra else "pass"),
                columns=["Manifest path", "Received as", "Result", "Detail"], rows=rows)
    _key_section(rep, key_rows, key, verify=True)
    if fails:
        rep.section("Problems", status="fail", items=fails)
    if warns:
        rep.section("Warnings", status="warn", items=warns)
    for field in ("sender", "receiver", "agreement", "purpose", "prepared_by"):
        if o.get(field):
            rep.note("Sender, receiver, agreement, purpose and prepared by are taken from the manifest in verify "
                     "mode; the values you typed were not used.")
            break
    rep.note("Matching files show that what arrived is what the manifest lists. They do not show that the content "
             "is correct or complete for its purpose; review the data under your own procedures.")
    if fails:
        rep.verdict("fail", f"{len(fails)} problem(s): " + fails[0])
    elif warns:
        rep.verdict("warn", f"All {len(entries)} files match the manifest, with {len(warns)} warning(s) to review.")
    else:
        rep.verdict("pass", f"All {len(entries)} files match the manifest.")
    return rep


def run(inputs: dict, options: dict) -> Report:
    mode = options.get("mode") or "make"
    if mode == "verify":
        if not inputs.get("manifest"):
            raise ToolProblem("Verify needs the exchange manifest: give the manifest file the sender sent with the "
                              "files.")
        return _verify(inputs, options)
    if inputs.get("manifest"):
        raise ToolProblem("A manifest is only used in verify mode. Choose mode verify to check received files, "
                          "or leave the manifest out to make a new one.")
    if options.get("fingerprint"):
        raise ToolProblem("The expected fingerprint is only used in verify mode.")
    return _make(inputs, options)
