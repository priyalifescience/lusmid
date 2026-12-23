"""Shared parts of the review tools: the report, its HTML and text forms, column suggestions, the CLI runner and the
browser entry points (worker.js calls web_spec, web_columns and web_run)."""
from __future__ import annotations

import datetime as _dt
import hashlib
import html
import json
import os
import re
import sys

from .. import __version__
from ..qms_import import norm_header
from ..tabular import TableProblem, read_table

DISCLAIMER = ("A self-check and review aid from the free LUSMID tools. It does not replace the review that your "
              "procedures require, it can miss problems, and its result is not evidence of compliance. No authority "
              "has reviewed or endorsed it.")
STATUSES = ("pass", "warn", "fail", "info")


class ToolProblem(ValueError):
    """Bad input or options; the message is shown to the user as it is."""


class Report:
    """The common result of every tool. Table cells are text; rows beyond `limit` are cut (the count is kept)."""

    def __init__(self, tool: str, title: str):
        self.d = {"format": "lusmid-tool-report/0.1", "tool": tool, "title": title,
                  "tool_version": f"lusmid {__version__}",
                  "run_at": _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat(),
                  "verdict": {"status": "info", "text": ""}, "tiles": [], "sections": [], "inputs": [],
                  "options": {}, "notes": [], "attachments": [], "disclaimer": DISCLAIMER}

    def input(self, role: str, name: str, data: bytes, extra: dict | None = None):
        rec = {"role": role, "name": name, "size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        rec.update(extra or {})
        self.d["inputs"].append(rec)
        return rec

    def options(self, opts: dict):
        self.d["options"] = {k: v for k, v in opts.items() if v not in (None, "", [], False)}

    def tile(self, label: str, value, status: str | None = None, note: str | None = None):
        assert status in (None,) + STATUSES
        self.d["tiles"].append({"label": label, "value": str(value), "status": status, "note": note})

    def section(self, title: str, text: str | None = None, columns=None, rows=None, items=None,
                status: str | None = None, limit: int = 1000, key: str | None = None):
        assert status in (None,) + STATUSES
        s = {"title": title, "status": status, "key": key or re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_")}
        if text:
            s["text"] = text
        if columns is not None:
            rows = [[("" if c is None else str(c)) for c in r] for r in (rows or [])]
            s["columns"] = [str(c) for c in columns]
            s["rows"] = rows[:limit]
            s["rows_total"] = len(rows)
        if items:
            s["items"] = [str(x) for x in items]
        self.d["sections"].append(s)
        return s

    def attach(self, name: str, text: str, mime: str = "application/json", label: str | None = None):
        """A file the tool made for the user (for example an exchange manifest). The CLI writes it with --save-to
        DIR; the browser offers it as a download. sha256 is of the UTF-8 text."""
        self.d["attachments"].append({"name": name, "label": label or name, "mime": mime, "text": text,
                                      "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()})

    def note(self, text: str):
        self.d["notes"].append(str(text))

    def verdict(self, status: str, text: str):
        assert status in STATUSES
        self.d["verdict"] = {"status": status, "text": text}

    def to_dict(self) -> dict:
        return self.d


def exit_code(rep: dict) -> int:
    return 0 if rep["verdict"]["status"] in ("pass", "info") else 1


# ---- column suggestions -------------------------------------------------------------------------------------

def suggest_column(columns, synonyms, used=()) -> str | None:
    """First column whose normalised name equals a synonym, else one that contains it as a word."""
    normed = {c: norm_header(c) for c in columns}
    for exact in (True, False):
        for syn in synonyms or []:
            s = norm_header(syn)
            for c in columns:
                if c in used:
                    continue
                if (normed[c] == s) if exact else (len(s) > 3 and re.search(r"\b" + re.escape(s) + r"\b", normed[c])):
                    return c
    return None


def suggest_all(mod, input_id: str, columns) -> dict:
    """{option id: column or [columns]} for the column options of one input."""
    out, used = {}, set()
    for o in mod.OPTIONS:
        if o.get("type") != "columns" or o.get("input") != input_id:
            continue
        c = suggest_column(columns, o.get("synonyms"), used)
        if c:
            used.add(c)
            out[o["id"]] = [c] if o.get("multiple") else c
    return out


# ---- option values ------------------------------------------------------------------------------------------

def clean_options(mod, raw: dict) -> dict:
    """Options from the CLI or the browser, checked and typed. Unknown keys are refused."""
    spec = {o["id"]: o for o in mod.OPTIONS}
    bad = [k for k in raw if k not in spec]
    if bad:
        raise ToolProblem(f"unknown options: {', '.join(sorted(bad))}")
    out = {}
    for k, o in spec.items():
        v = raw.get(k, o.get("default"))
        t = o.get("type")
        if t == "columns":
            if isinstance(v, str):
                v = [x.strip() for x in v.split(",") if x.strip()] if o.get("multiple") else (v.strip() or None)
            if o.get("multiple"):
                v = [str(x) for x in (v or [])]
        elif t == "number":
            if v in (None, ""):
                v = None
            else:
                try:
                    v = float(v)
                except (TypeError, ValueError):
                    raise ToolProblem(f"{o['label']}: {v!r} is not a number") from None
                if "min" in o and v < o["min"] or "max" in o and v > o["max"]:
                    raise ToolProblem(f"{o['label']}: must be between {o.get('min')} and {o.get('max')}")
        elif t == "bool":
            v = v in (True, "true", "1", 1, "yes", "on")
        elif t == "select":
            if v in (None, ""):
                v = o.get("default")
            if v not in [c[0] for c in o["choices"]]:
                raise ToolProblem(f"{o['label']}: choose one of {', '.join(c[0] for c in o['choices'])}")
        else:
            v = "" if v is None else str(v).strip()
        if o.get("required") and v in (None, "", []):
            raise ToolProblem(f"{o['label']} is needed")
        out[k] = v
    return out


def check_inputs(mod, inputs: dict):
    spec = {i["id"]: i for i in mod.INPUTS}
    bad = [k for k in inputs if k not in spec]
    if bad:
        raise ToolProblem(f"unknown inputs: {', '.join(sorted(bad))}")
    for k, i in spec.items():
        files = inputs.get(k) or []
        if i.get("required") and not files:
            raise ToolProblem(f"{i['label']} is needed")
        if files and not i.get("multiple") and len(files) > 1:
            raise ToolProblem(f"{i['label']}: choose one file")


def table_of(rep: Report, role: str, item, sheet=None) -> dict:
    """Read one (name, bytes) input as a table and record its fingerprint in the report."""
    name, data = item
    try:
        t = read_table(data, name, sheet)
    except TableProblem as e:
        raise ToolProblem(f"{name}: {e}") from e
    rep.input(role, name, data, {"rows": len(t["rows"]), "columns": len(t["columns"])})
    for n in t["notes"]:
        rep.note(f"{name}: {n}")
    return t


# ---- renderings ---------------------------------------------------------------------------------------------

def render_text(rep: dict) -> str:
    out = [f"{rep['title']} ({rep['tool_version']}, {rep['run_at']})", f"Result: {rep['verdict']['status'].upper()}: "
           f"{rep['verdict']['text']}", ""]
    for t in rep["tiles"]:
        out.append(f"  {t['label']}: {t['value']}" + (f" ({t['note']})" if t.get("note") else ""))
    for s in rep["sections"]:
        out += ["", f"== {s['title']}" + (f" [{s['status']}]" if s.get("status") else "")]
        if s.get("text"):
            out.append(s["text"])
        for it in s.get("items", []):
            out.append(f"  - {it}")
        if "columns" in s:
            out.append("  " + " | ".join(s["columns"]))
            for r in s["rows"][:20]:
                out.append("  " + " | ".join(r))
            if s["rows_total"] > 20:
                out.append(f"  ... {s['rows_total'] - 20} more rows (all in the JSON and HTML report)")
    if rep["notes"]:
        out += ["", "Notes:"] + [f"  - {n}" for n in rep["notes"]]
    for att in rep.get("attachments") or []:
        out += ["", f"Made: {att['name']} (sha256 {att['sha256']})"]
    out += ["", "Input files:"] + [f"  {i['role']}: {i['name']} ({i['size']} bytes) sha256 {i['sha256']}" for i in rep["inputs"]]
    return "\n".join(out) + "\n"


_PRINT_CSS = (
    "@page{size:A4;margin:16mm 14mm 18mm;@bottom-left{content:%FOOT%;font:8.5pt Segoe UI,Arial,sans-serif;color:#555}"
    "@bottom-right{content:'Page ' counter(page) ' of ' counter(pages);font:8.5pt Segoe UI,Arial,sans-serif;color:#555}}"
    "*{box-sizing:border-box}body{font:10pt/1.45 Segoe UI,Arial,sans-serif;color:#111;margin:0 auto;max-width:190mm;padding:0}"
    "@media screen{body{padding:24px 16px;max-width:1000px}}"
    ".brand{display:flex;justify-content:space-between;font-size:9.5pt;color:#444}.brand b{color:#111}"
    "h1{font-size:19pt;font-weight:600;margin:4pt 0 2pt}"
    "header{border-bottom:3pt solid #86BC24;padding-bottom:8pt;margin-bottom:12pt}"
    "h2{font-size:12.5pt;font-weight:600;margin:14pt 0 6pt;padding-bottom:3pt;border-bottom:1.5pt solid #111;break-after:avoid}"
    "h2 .st{float:right;font-size:9pt;font-weight:600;border:0.75pt solid #767A72;border-left:4pt solid #A4A9A2;padding:1pt 6pt;margin-top:2pt}"
    "h2 .st.pass{border-left-color:#86BC24}h2 .st.warn{background:#FFF1D6;border-color:#B26B00;color:#7A4300}"
    "h2 .st.fail{background:#111;color:#fff;border-color:#111}"
    "p{margin:0 0 5pt}ul{margin:0 0 6pt 16pt;padding:0}"
    "table{width:100%;border-collapse:collapse;margin:4pt 0 6pt}thead{display:table-header-group}tr{break-inside:avoid}"
    "th,td{text-align:left;vertical-align:top;padding:3pt 5pt;border:0.5pt solid #bbb;font-size:9pt;overflow-wrap:break-word}"
    "thead th{background:#EBECE7;font-weight:600;font-size:8.5pt}"
    ".kv th{width:28%;background:#F4F5F1;font-weight:600;font-size:9pt}"
    ".mono{font-family:Consolas,monospace;font-size:8pt;overflow-wrap:anywhere}"
    ".verdict{border:1pt solid #999;border-left:5pt solid #999;padding:6pt 9pt;margin:0 0 8pt;font-weight:600;font-size:11pt}"
    ".verdict.pass{border-left-color:#86BC24}.verdict.warn{border-left-color:#B26B00}.verdict.fail{border-left-color:#111}"
    ".verdict .tag{font-family:Consolas,monospace;margin-right:8pt}"
    ".tiles{display:grid;grid-template-columns:repeat(4,1fr);border-left:0.5pt solid #bbb;border-top:0.5pt solid #bbb;margin:4pt 0 6pt}"
    ".tile{border-right:0.5pt solid #bbb;border-bottom:0.5pt solid #bbb;border-top:3pt solid #A4A9A2;padding:4pt 6pt;break-inside:avoid}"
    ".tile.pass{border-top-color:#86BC24}.tile.warn{border-top-color:#B26B00}.tile.fail{border-top-color:#111}"
    ".tile span{display:block;font-size:8.5pt;color:#333}.tile b{display:block;font-size:13pt;overflow-wrap:anywhere}"
    ".tile small{display:block;font-size:8pt;color:#555}"
    ".small{font-size:8.5pt;color:#555}"
    ".sign{break-inside:avoid}.sign table{table-layout:fixed}.sign th{width:18%;background:#F4F5F1}.sign td{width:32%;height:24pt}"
    ".dec{display:flex;gap:24pt;margin:6pt 0}.remarks{border:0.75pt solid #777;min-height:60pt;padding:5pt 6pt;font-size:9pt;white-space:pre-wrap}"
    ".about{break-inside:avoid}"
    "@media print{.tiles{grid-template-columns:repeat(4,1fr)}}")


def _tool_module(rep: dict):
    from . import available
    return next((m for m in available() if m.COMMAND == rep.get("tool")), None)


def render_html(rep: dict) -> str:
    """Static, printable A4 report (no scripts, no outside resources), with page numbers and a review and sign-off block.
    The sign-off cells carry data-f / data-d markers so the browser checker can fill in what the reviewer typed."""
    e = html.escape
    st_word = {"pass": "PASS", "warn": "REVIEW", "fail": "FAIL", "info": "INFO"}
    sec_word = {"pass": ("Passed", "pass"), "warn": ("Review", "warn"), "fail": ("Failed", "fail"), "info": ("For information", "info")}
    mod = _tool_module(rep)
    in_label = {i["id"]: i["label"] for i in getattr(mod, "INPUTS", [])}
    opt_label = {o["id"]: o["label"] for o in getattr(mod, "OPTIONS", [])}
    foot = '"' + re.sub(r'["\\\\<>]', '', f"LUSMID review report \u00b7 {rep['title']}") + '"'
    v = rep["verdict"]
    parts = [f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><title>{e(rep['title'])}</title>"
             f"<style>{_PRINT_CSS.replace('%FOOT%', foot)}</style></head><body><header>"
             "<div class='brand'><b>Priya Life Science</b><span>LUSMID review report</span></div>",
             f"<h1>{e(rep['title'])}</h1><table class='kv'>"]
    for k, val in (("Record type", rep["title"]), ("Tool version", rep["tool_version"]),
                   ("Run at (UTC)", rep["run_at"].replace("T", " ").replace("+00:00", "")), ("Report format", rep["format"]),
                   ("Files read", str(len(rep["inputs"])))):
        parts.append(f"<tr><th>{e(k)}</th><td>{e(val)}</td></tr>")
    parts.append("</table></header>")
    parts.append(f"<p class='verdict {e(v['status'])}'><span class='tag'>{st_word.get(v['status'], v['status'].upper())}</span>"
                 f"{e(v['text'])}</p>")
    n = 1
    parts.append(f"<h2>{n}. Summary of results</h2><div class='tiles'>")
    for t in rep["tiles"]:
        parts.append(f"<div class='tile {e(t.get('status') or '')}'><span>{e(t['label'])}</span><b>{e(str(t['value']))}</b>"
                     + (f"<small>{e(t['note'])}</small>" if t.get("note") else "") + "</div>")
    parts.append("</div>")
    for s in rep["sections"]:
        n += 1
        w = sec_word.get(s.get("status") or "")
        parts.append(f"<h2>{n}. {e(s['title'])}" + (f"<span class='st {w[1]}'>{w[0]}</span>" if w else "") + "</h2>")
        if s.get("text"):
            parts.append(f"<p>{e(s['text'])}</p>")
        if s.get("items"):
            parts.append("<ul>" + "".join(f"<li>{e(i)}</li>" for i in s["items"]) + "</ul>")
        if "columns" in s:
            if not s["rows"]:
                parts.append("<p class='small'>None.</p>")
            else:
                parts.append("<table><thead><tr>" + "".join(f"<th>{e(c)}</th>" for c in s["columns"]) + "</tr></thead><tbody>")
                parts += ["<tr>" + "".join(f"<td{' class=mono' if re.fullmatch(r'[0-9a-f]{40,}', str(c)) else ''}>{e(str(c))}</td>"
                                           for c in r) + "</tr>" for r in s["rows"]]
                parts.append("</tbody></table>")
                if s["rows_total"] > len(s["rows"]):
                    parts.append(f"<p class='small'>{s['rows_total'] - len(s['rows'])} more rows are in the JSON report.</p>")
    n += 1
    parts.append(f"<h2>{n}. Files and settings used</h2>")
    if rep.get("options"):
        parts.append("<table class='kv'>")
        for k, val in rep["options"].items():
            shown = ", ".join(map(str, val)) if isinstance(val, list) else ("yes" if val is True else "no" if val is False else str(val))
            parts.append(f"<tr><th>{e(opt_label.get(k, k))}</th><td>{e(shown)}</td></tr>")
        parts.append("</table>")
    else:
        parts.append("<p class='small'>No settings were given: the defaults were used.</p>")
    n += 1
    parts.append(f"<h2>{n}. Source files and fingerprints</h2><table><thead><tr><th style='width:22%'>Role</th><th style='width:26%'>File</th>"
                 "<th style='width:12%'>Size (bytes)</th><th>SHA-256</th></tr></thead><tbody>"
                 + "".join(f"<tr><td>{e(in_label.get(i['role'], i['role']))}</td><td>{e(i['name'])}</td><td>{i['size']:,}</td>"
                           f"<td class='mono'>{e(i['sha256'])}</td></tr>" for i in rep["inputs"])
                 + ("" if rep["inputs"] else "<tr><td colspan='4'>No files were read.</td></tr>") + "</tbody></table>"
                 "<p class='small'>The SHA-256 fingerprint of each file exactly as it was read. Compute it again on the stored "
                 "files (certutil -hashfile FILE SHA256 on Windows, shasum -a 256 FILE on Mac or Linux) to show that the files "
                 "kept are the files reviewed.</p>")
    for a in rep.get("attachments") or []:
        parts.append(f"<p class='small'>Made by this run: {e(a['name'])} (SHA-256 <span class='mono'>{e(a['sha256'])}</span>)</p>")
    if rep["notes"]:
        n += 1
        parts.append(f"<h2>{n}. Remarks</h2><ul>" + "".join(f"<li>{e(x)}</li>" for x in rep["notes"]) + "</ul>")
    n += 1
    parts.append(f"<section class='sign'><h2>{n}. Review and sign-off</h2><p class='small'>Completed by the reviewer in the user's "
                 "organisation; not an approval by Priya Life Science. Entries typed on a screen are not an electronic "
                 "signature.</p><table><tr><th>Reviewed by (name)</th><td data-f='by'></td><th>Role</th><td data-f='role'></td></tr>"
                 "<tr><th>Date</th><td data-f='date'></td><th>Signature</th><td></td></tr></table><p class='dec'>"
                 + "".join(f"<span data-d='{d}'>&#9744; {d}</span>" for d in ("Accepted", "Accepted with actions", "Not accepted"))
                 + "</p><div class='remarks'>Reviewer remarks: <span data-f='rem'></span></div></section>")
    n += 1
    parts.append(f"<section class='about'><h2>{n}. About this report</h2><p>{e(rep['disclaimer'])}</p></section></body></html>")
    return "".join(parts)


# ---- command line -------------------------------------------------------------------------------------------

def add_parser(sub, mod):
    p = sub.add_parser(mod.COMMAND, help=mod.SUMMARY)
    for i in mod.INPUTS:
        flag = "--" + i["id"].replace("_", "-")
        if i.get("positional"):
            p.add_argument(i["id"], nargs="+" if i.get("multiple") else None, help=i.get("help") or i["label"])
        else:
            p.add_argument(flag, dest="in_" + i["id"], action="append" if i.get("multiple") else "store",
                           metavar="FILE", help=(i.get("help") or i["label"]) + (" (repeat for more files)" if i.get("multiple") else ""))
    for o in mod.OPTIONS:
        flag = "--" + o["id"].replace("_", "-")
        h = o.get("help") or o["label"]
        if o.get("type") == "bool":
            p.add_argument(flag, dest="opt_" + o["id"], action="store_true", help=h)
        elif o.get("type") == "select":
            p.add_argument(flag, dest="opt_" + o["id"], choices=[c[0] for c in o["choices"]], help=h)
        else:
            p.add_argument(flag, dest="opt_" + o["id"], metavar="COLUMNS" if o.get("type") == "columns" and o.get("multiple")
                           else "COLUMN" if o.get("type") == "columns" else "VALUE",
                           help=h + (" (comma-separated)" if o.get("type") == "columns" and o.get("multiple") else ""))
    p.add_argument("--json", dest="out_json", metavar="FILE", help="write the full report as JSON")
    p.add_argument("--html", dest="out_html", metavar="FILE", help="write a printable HTML report with a sign-off box")
    p.add_argument("--quiet", action="store_true", help="print only the result line")
    p.add_argument("--save-to", dest="save_to", metavar="DIR", help="folder for files the tool makes (for example "
                   "the exchange manifest); never replaces an existing file")
    p.set_defaults(_tool=mod)
    return p


def run_cli(a) -> int:
    mod = a._tool
    inputs = {}
    try:
        for i in mod.INPUTS:
            v = getattr(a, i["id"], None) if i.get("positional") else getattr(a, "in_" + i["id"], None)
            if v is None:
                continue
            paths = v if isinstance(v, list) else [v]
            items = []
            for pth in paths:
                if os.path.isdir(pth):
                    for d, _, fs in os.walk(pth):
                        for f in sorted(fs):
                            full = os.path.join(d, f)
                            with open(full, "rb") as fh:
                                items.append((os.path.relpath(full, pth).replace(os.sep, "/"), fh.read()))
                else:
                    with open(pth, "rb") as fh:
                        items.append((os.path.basename(pth), fh.read()))
            inputs[i["id"]] = items
        raw = {o["id"]: getattr(a, "opt_" + o["id"]) for o in mod.OPTIONS if getattr(a, "opt_" + o["id"], None) not in (None, False)}
        for line in auto_columns(mod, inputs, raw):  # the same suggestions as the browser page
            if not a.quiet:
                print(line)
        rep = run_tool(mod, inputs, raw)
    except OSError as e:
        print(f"cannot read input: {e}", file=sys.stderr)
        return 3
    except ToolProblem as e:
        print(str(e), file=sys.stderr)
        return 3
    if a.quiet:
        print(f"{rep['verdict']['status'].upper()}: {rep['verdict']['text']}")
    else:
        sys.stdout.write(render_text(rep))
    if a.out_json:
        with open(a.out_json, "w", encoding="utf-8", newline="\n") as f:
            json.dump(rep, f, indent=2, ensure_ascii=False)
            f.write("\n")
    if a.out_html:
        with open(a.out_html, "w", encoding="utf-8", newline="\n") as f:
            f.write(render_html(rep))
    for att in rep.get("attachments") or []:
        if not a.save_to:
            print(f"made {att['name']}; give --save-to DIR to write it", file=sys.stderr)
            continue
        os.makedirs(a.save_to, exist_ok=True)
        dest = os.path.join(a.save_to, att["name"])
        if os.path.exists(dest):
            print(f"not replacing existing {dest}", file=sys.stderr)
            return 3
        with open(dest, "w", encoding="utf-8", newline="\n") as f:
            f.write(att["text"])
        print(f"wrote {dest} (sha256 {att['sha256']})")
    return exit_code(rep)


def auto_columns(mod, inputs: dict, raw: dict) -> list:
    """Fill column options the user did not give with the column suggested by name (as the browser does). Changes
    `raw` in place; returns one line per column used, for the user to check."""
    lines = []
    for i in mod.INPUTS:
        opts = [o for o in mod.OPTIONS if o.get("type") == "columns" and o.get("input") == i["id"] and o["id"] not in raw]
        files = inputs.get(i["id"]) or []
        if not opts or len(files) != 1:
            continue
        try:
            cols = read_table(files[0][1], files[0][0])["columns"]
        except TableProblem:
            continue  # the tool itself reports the unreadable file
        sug = suggest_all(mod, i["id"], cols)
        given = {raw[o["id"]] for o in mod.OPTIONS if o.get("type") == "columns" and isinstance(raw.get(o["id"]), str)}
        for o in opts:
            v = sug.get(o["id"])
            if not v or (isinstance(v, str) and v in given) or (isinstance(v, list) and set(v) & given):
                continue
            raw[o["id"]] = v
            lines.append(f"using column {', '.join(v) if isinstance(v, list) else v!r} for {o['label']} (found by its "
                         f"name; give --{o['id'].replace('_', '-')} to change it)")
    return lines


def run_tool(mod, inputs: dict, raw_options: dict) -> dict:
    check_inputs(mod, inputs)
    opts = clean_options(mod, raw_options)
    rep = mod.run(inputs, opts)
    if isinstance(rep, Report):
        rep = rep.to_dict()
    return rep


# ---- browser (worker.js) ------------------------------------------------------------------------------------

def web_spec() -> str:
    from . import available
    return json.dumps([{"command": m.COMMAND, "module": m.__name__.rsplit(".", 1)[-1], "title": m.TITLE,
                        "summary": m.SUMMARY, "help": getattr(m, "HELP", ""), "inputs": m.INPUTS,
                        "options": [{k: v for k, v in o.items() if k != "synonyms"} for o in m.OPTIONS]}
                       for m in available()])


def web_columns(module: str, input_id: str, name: str, data: bytes, sheet=None) -> str:
    from . import load
    mod = load(module)
    try:
        t = read_table(data, name, sheet)
    except TableProblem as e:
        return json.dumps({"ok": False, "problem": str(e)})
    return json.dumps({"ok": True, "columns": t["columns"], "rows": len(t["rows"]), "header_row": t["header_row"],
                       "sheet": t["sheet"], "sheets": t["sheets"], "suggested": suggest_all(mod, input_id, t["columns"]),
                       "sample": t["rows"][:3]})


def web_run(module: str, inputs: dict, options: dict) -> str:
    from . import load
    mod = load(module)
    try:
        rep = run_tool(mod, inputs, options)
    except ToolProblem as e:
        return json.dumps({"ok": False, "problem": str(e)})
    return json.dumps({"ok": True, "report": rep, "html": render_html(rep)}, default=str)
