/* LUSMID checker: runs the LUSMID Python tool inside this browser tab (Pyodide, WebAssembly).
   Nothing is uploaded: files are read from the visitor's computer into memory and checked here. */
import { loadPyodide } from "./py/pyodide.mjs";
const BASE = new URL("./", self.location.href).href;
let py = null, ready = null, arrowLoaded = false, booted = false, MAN = null, confLoaded = false;

function say(type, data) { self.postMessage(Object.assign({ type }, data || {})); }

async function boot(manifest) {
  MAN = manifest;
  say("progress", { step: "Loading the Python engine (first time only, then cached)", pct: 5 });
  py = await loadPyodide({ indexURL: BASE + "py/" });
  say("progress", { step: "Loading the checking libraries", pct: 35 });
  await py.loadPackage(["jsonschema", "pyyaml", "micropip", "packaging"]);
  say("progress", { step: "Loading the catalogue (DCAT) checker", pct: 60 });
  const wheels = manifest.wheels.map(w => BASE + "wheels/" + w);
  py.globals.set("_wheels", py.toPy(wheels));
  await py.runPythonAsync("import micropip\nawait micropip.install(list(_wheels), deps=False)");
  say("progress", { step: "Loading LUSMID " + manifest.version, pct: 80 });
  const src = new Uint8Array(await (await fetch(BASE + manifest.lusmid_zip)).arrayBuffer());
  py.FS.writeFile("/tmp/lusmid_src.zip", src);
  await py.runPythonAsync(PY_SETUP);
  say("progress", { step: "Ready", pct: 100 });
  booted = true;
  say("ready", { version: py.runPython("_lusmid_version()"), tools: py.runPython("_tool_spec()") });
}

async function needArrow(paths) {
  if (arrowLoaded || !paths.some(p => /\.parquet$/i.test(p))) return;
  say("progress", { step: "Loading the Parquet reader (about 15 MB, once)", pct: 20 });
  await py.loadPackage(["pyarrow"]);
  arrowLoaded = true;
}

function writeTree(root, files) {
  py.runPython(`import shutil, os\nshutil.rmtree(${JSON.stringify(root)}, ignore_errors=True)\nos.makedirs(${JSON.stringify(root)})`);
  for (const f of files) {
    const p = root + "/" + f.path;
    py.FS.mkdirTree(p.substring(0, p.lastIndexOf("/")));
    py.FS.writeFile(p, new Uint8Array(f.bytes));
  }
}

async function check(msg) {
  const o = msg.options || {};
  let files = msg.files;
  if (msg.zip) {
    py.FS.writeFile("/tmp/in.zip", new Uint8Array(msg.zip));
    files = null;
  }
  say("progress", { step: "Reading your files", pct: 10 });
  if (files) writeTree("/work/pkg", files);
  else py.runPython("_unzip('/tmp/in.zip', '/work/pkg')");
  if (o.qms) writeTree("/work/qms", [{ path: "qms_index.csv", bytes: o.qms }].concat(o.qmsMeta ? [{ path: "qms_index.meta.json", bytes: o.qmsMeta }] : []));
  const paths = files ? files.map(f => f.path) : py.runPython("_list('/work/pkg')").toJs();
  await needArrow(paths);
  say("progress", { step: "Running the checks", pct: 40 });
  py.globals.set("_opts", JSON.stringify({
    level: o.level || null, qms: o.qms ? "/work/qms/qms_index.csv" : null,
    expect: o.expectHash || null, family: o.family || null, hosting: o.hosting || null,
    strict: !!o.strict,
  }));
  const out = await py.runPythonAsync("_run_check(json.loads(_opts))");
  say("result", { report: JSON.parse(out) });
}

async function draft(msg) {
  say("progress", { step: msg.files.some(f => /\.xls[xm]$/i.test(f.path)) ? "Reading your Excel file" : "Reading your data files", pct: 10 });
  writeTree("/work/src", msg.files);
  await needArrow(msg.files.map(f => f.path));
  say("progress", { step: "Writing a draft package and checking it", pct: 40 });
  py.globals.set("_dname", msg.name || "");
  const out = await py.runPythonAsync("_run_draft(_dname)");
  const r = JSON.parse(out);
  if (r.error) { say("draft", { report: r, zip: null }); return; }
  const zip = py.FS.readFile("/tmp/draft.zip");
  say("draft", { report: r, zip: zip.buffer });
}

/* QMS import: an eQMS document-list export (CSV or Excel) -> qms_index.csv + meta (lusmid.qms_import, as the CLI) */
async function qms(msg) {
  py.FS.writeFile("/tmp/qms_export", new Uint8Array(msg.bytes));
  py.globals.set("_qargs", JSON.stringify({ op: msg.op, name: msg.name || "export.csv", profile: msg.profile || null,
    sheet: msg.sheet || null, header_row: msg.headerRow == null ? null : msg.headerRow, meta: msg.meta || {} }));
  const out = await py.runPythonAsync("_run_qms(json.loads(_qargs))");
  say("qms", { op: msg.op, result: JSON.parse(out) });
}

/* review tools (lusmid.tools): read a file's columns, or run a tool on the chosen files */
async function needConformance() {
  if (confLoaded || !MAN || !MAN.conformance_zip) return;
  say("progress", { step: "Loading the conformance cases (once)", pct: 20 });
  const b = new Uint8Array(await (await fetch(BASE + MAN.conformance_zip)).arrayBuffer());
  py.FS.writeFile("/tmp/conformance.zip", b);
  py.runPython("_unzip('/tmp/conformance.zip', '/lib/lusmid_conformance')");
  confLoaded = true;
}
async function tool(msg) {
  if (msg.op === "columns") {
    await needArrow([msg.name]);
    py.FS.writeFile("/tmp/tool_in", new Uint8Array(msg.bytes));
    py.globals.set("_targs", JSON.stringify({ m: msg.module, i: msg.input, n: msg.name }));
    const out = await py.runPythonAsync("_tool_columns(json.loads(_targs))");
    say("tool", { op: "columns", input: msg.input, result: JSON.parse(out) });
    return;
  }
  const names = {};
  py.runPython("import shutil\nshutil.rmtree('/work/toolin', ignore_errors=True)");
  const all = [];
  for (const [id, files] of Object.entries(msg.inputs || {})) {
    py.FS.mkdirTree("/work/toolin/" + id);
    names[id] = files.map((f, i) => { py.FS.writeFile("/work/toolin/" + id + "/" + i, new Uint8Array(f.bytes)); all.push(f.name); return f.name; });
  }
  await needArrow(all);
  if (msg.module === "qualify") await needConformance();
  say("progress", { step: "Running the review", pct: 50 });
  py.globals.set("_targs", JSON.stringify({ m: msg.module, inputs: names, options: msg.options || {} }));
  const out = await py.runPythonAsync("_tool_run(json.loads(_targs))");
  say("tool", { op: "run", result: JSON.parse(out) });
}

self.onmessage = async (e) => {
  const m = e.data;
  try {
    if (m.type === "boot") { ready = ready || boot(m.manifest); await ready; return; }
    await ready;
    if (m.type === "check") await check(m);
    else if (m.type === "draft") await draft(m);
    else if (m.type === "qms") await qms(m);
    else if (m.type === "tool") await tool(m);
  } catch (err) {
    const lines = String(err && err.message || err).split("\n").map(s => s.trim()).filter(Boolean);
    const fatal = !booted || /fatal error/i.test(String(err && err.message || err));
    say("error", { message: lines[lines.length - 1] || "unknown error", detail: lines.slice(-8).join("\n"), fatal });
  }
};

const PY_SETUP = String.raw`
import sys, os, json, zipfile, shutil, io
with zipfile.ZipFile('/tmp/lusmid_src.zip') as z:
    z.extractall('/lib/lusmid_src')
sys.path.insert(0, '/lib/lusmid_src')
import lusmid
from lusmid import cli, use_gate

def _lusmid_version():
    return lusmid.__version__ + ' (specification ' + lusmid.SPEC_TEXT_VERSION + ')'

def _list(root):
    out = []
    for d, _, fs in os.walk(root):
        for f in fs:
            out.append(os.path.relpath(os.path.join(d, f), root).replace(os.sep, '/'))
    return out

def _unzip(zpath, root):
    shutil.rmtree(root, ignore_errors=True)
    os.makedirs(root)
    with zipfile.ZipFile(zpath) as z:
        for n in z.namelist():
            p = os.path.normpath(n)
            if p.startswith('..') or os.path.isabs(p):
                raise ValueError('unsafe path in ZIP: ' + n)
        z.extractall(root)
    # a ZIP of one folder: use that folder as the package root
    items = [x for x in os.listdir(root) if x != '__MACOSX']
    if len(items) == 1 and os.path.isdir(os.path.join(root, items[0])) \
            and not os.path.exists(os.path.join(root, 'datapackage.json')):
        inner = os.path.join(root, items[0])
        tmp = root + '_x'
        shutil.rmtree(tmp, ignore_errors=True)
        shutil.move(inner, tmp)
        shutil.rmtree(root)
        shutil.move(tmp, root)

def _mark(c):
    if cli._module_c_skipped(c):
        return 'module_c'
    if cli._above_claim(c):
        return 'above_claim'
    if cli._out_of_scope(c):
        return 'out_of_scope'
    return 'in_scope'

def _run_check(o):
    o = dict(o)
    pkg = '/work/pkg'
    if not os.path.isfile(os.path.join(pkg, 'datapackage.json')):
        return json.dumps({'error': 'no_descriptor', 'files': sorted(_list(pkg))[:40]})
    shutil.rmtree('/work/out', ignore_errors=True)
    os.makedirs('/work/out')
    rep, code = cli.validate(pkg, level=o['level'], strict=o['strict'], out='/work/out', quiet=True,
                             qms_index=o['qms'], expect_hash=o['expect'])
    # the same call as lusmid gate (cli._run_gate): no level, the fingerprint is a must for a GMP use
    grep, gcode = cli.validate(pkg, quiet=True, qms_index=o['qms'], expect_hash=o['expect'], gate_run=True)
    g = grep['use_gate']
    if o['family'] and o['hosting']:
        problem = use_gate.connection_problem(pkg, o['family'], o['hosting'])
        if problem:
            g = {'status': use_gate.DO_NOT_USE, 'text': use_gate.TEXT[use_gate.DO_NOT_USE],
                 'warnings': g.get('warnings', []),
                 'reasons': [{'gate': 'UG-2', 'kind': 'violation', 'message': problem}] + g.get('reasons', [])}
    for c in rep['checks']:
        c['_group'] = _mark(c)
    rp = os.path.join('/work/out', 'conformance_report.json')
    raw = open(rp, encoding='utf-8').read() if os.path.exists(rp) else json.dumps(rep, indent=2, default=str)
    return json.dumps({'report': rep, 'exit': code, 'gate': g, 'gate_exit': gcode, 'raw': raw}, default=str)

def _excel_to_csv(src):
    """Excel workbooks (.xlsx, .xlsm): each sheet with data becomes a CSV file. Values as Excel last saved them."""
    import csv, datetime, re
    notes = []
    for f in sorted(os.listdir(src)):
        if not f.lower().endswith(('.xlsx', '.xlsm')):
            continue
        from openpyxl import load_workbook
        wb = load_workbook(os.path.join(src, f), read_only=True, data_only=True)
        stem = os.path.splitext(f)[0]
        sheets = []
        for ws in wb.worksheets:
            rows = []
            for r in ws.iter_rows(values_only=True):
                vals = []
                for v in r:
                    if v is None: vals.append('')
                    elif isinstance(v, datetime.datetime):
                        vals.append(v.date().isoformat() if v.time() == datetime.time(0) else v.isoformat())
                    elif isinstance(v, (datetime.date, datetime.time)): vals.append(v.isoformat())
                    elif isinstance(v, float) and v.is_integer(): vals.append(str(int(v)))
                    else: vals.append(str(v))
                rows.append(vals)
            while rows and not any(x.strip() for x in rows[-1]): rows.pop()
            if not rows: continue
            w = max(len(r) for r in rows)
            while w and not any(len(r) >= w and r[w - 1].strip() for r in rows): w -= 1
            sheets.append((ws.title, [r[:w] + [''] * (w - len(r[:w])) for r in rows]))
        wb.close()
        for title, rows in sheets:
            name = stem if len(sheets) == 1 else stem + '_' + (re.sub(r'[^A-Za-z0-9]+', '_', title).strip('_') or 'sheet')
            with open(os.path.join(src, name + '.csv'), 'w', newline='', encoding='utf-8') as fh:
                csv.writer(fh).writerows(rows)
            notes.append(f"Excel: sheet '{title}' of {f} was saved as {name}.csv ({len(rows) - 1} data rows). Check dates and numbers in the CSV; formulas were saved as their last calculated values.")
        if not sheets:
            notes.append(f"Excel: {f} has no sheet with data.")
        os.remove(os.path.join(src, f))
    return notes

def _tool_spec():
    try:
        from lusmid.tools import base as _tb
        return _tb.web_spec()
    except Exception as e:  # a broken tool must not stop the checker
        print('review tools not available:', type(e).__name__, e)
        return '[]'

def _tool_columns(a):
    from lusmid.tools import base as _tb
    return _tb.web_columns(a['m'], a['i'], a['n'], open('/tmp/tool_in', 'rb').read())

def _tool_run(a):
    from lusmid.tools import base as _tb
    inputs = {}
    for k, names in a['inputs'].items():
        inputs[k] = [(n, open('/work/toolin/%s/%d' % (k, i), 'rb').read()) for i, n in enumerate(names)]
    return _tb.web_run(a['m'], inputs, a['options'])

def _run_qms(a):
    from lusmid import qms_import as q
    data = open('/tmp/qms_export', 'rb').read()
    try:
        if a['op'] == 'detect':
            return json.dumps({'ok': True, 'found': q.detect(data, a['name'], a.get('sheet'), a.get('header_row'))}, default=str)
        m = a.get('meta') or {}
        res = q.run(data, a['name'], a['profile'], m.get('exported_at', ''), m.get('exported_by', ''),
                    m.get('interface_doc', ''), m.get('interface_version', ''))
        res['profile_json'] = json.dumps(a['profile'], indent=2, ensure_ascii=False) + '\n'
        res['tool'] = 'lusmid qms-import ' + lusmid.__version__
        return json.dumps(res, default=str)
    except q.ImportProblem as e:
        return json.dumps({'ok': False, 'problem': str(e)})

def _run_draft(name):
    from lusmid.init import init
    src = '/work/src'
    shutil.rmtree('/work/draft', ignore_errors=True)
    if os.path.exists('/tmp/draft.zip'):
        os.remove('/tmp/draft.zip')
    xl_notes = _excel_to_csv(src)
    data = sorted(f for f in os.listdir(src) if f.lower().endswith(('.csv', '.parquet')))
    if not data:
        return json.dumps({'error': 'no_data_files'})
    source = os.path.join(src, data[0]) if len(data) == 1 else src
    folder, notes = init(source, out='/work/draft', name=name or None)
    rep, code = cli.validate('/work/draft', level='1', quiet=True, out=None)
    for c in rep['checks']:
        c['_group'] = _mark(c)
    buf = io.BytesIO()
    root = (name or os.path.splitext(data[0])[0] if len(data) == 1 else name or 'lusmid') + '-lusmid'
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        for rel in sorted(_list('/work/draft')):
            z.write(os.path.join('/work/draft', rel), root + '/' + rel)
    open('/tmp/draft.zip', 'wb').write(buf.getvalue())
    notes = xl_notes + (notes if isinstance(notes, list) else [str(notes)])
    return json.dumps({'report': rep, 'exit': code, 'notes': notes,
                       'files': sorted(_list('/work/draft')), 'zip_name': root + '.zip'}, default=str)
`;
