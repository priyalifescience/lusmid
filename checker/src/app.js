/* LUSMID checker, application UI v9 (23 Dec 2026), built to the LUSMID checker design standard (DESIGN.md, UI v9).
   All text from the report is inserted with textContent (never as HTML). The Python engine runs in worker.js (Pyodide);
   this file is the screen, the routing and the printable report. */
(function () {
  "use strict";
  var BASE = new URL("./", document.currentScript.src).href;
  var $ = function (id) { return document.getElementById(id); };
  var worker = null, manifest = null, busy = false, dead = false, engineReady = false, runKind = "";
  var lastRaw = null, lastZip = null, lastZipName = null, lastRep = null, lastGate = null, lastRes = null, lastIsDraft = false,
    lastOpts = null, lastInput = "", lastPlain = null, isDemo = false, pending = null, path = null,
    sentFiles = null, lastFiles = [], lastRawHash = "", restarting = false, draftItems = [];
  var STATUS = {
    "pass": ["Passed", "pass"], "fail": ["Failed", "fail"], "warn": ["Warning", "warn"], "open": ["Waiting for input", "open"],
    "advisory": ["For information", "advisory"], "n/a-justified": ["Not applicable", "na"], "not-run": ["Not run", "notrun"]
  };
  var LEVEL_NAME = { "1": "Level 1: Described", "2": "Level 2: Traceable", "3": "Level 3: Evidence-ready", "3+C": "Level 3+C: Test custody" };
  var LEVEL_SUB = { "1": "Described", "2": "Traceable", "3": "Evidence-ready", "3+C": "Test custody" };
  var LEVELS = ["1", "2", "3", "3+C"], RANK = { "1": 1, "2": 2, "3": 3, "3+C": 4 };
  var GROUP_NOTE = { above_claim: "above the claimed level", module_c: "module C, claim is not 3+C", out_of_scope: "out of scope" };
  var PTR_LABEL = { "resolved": "Resolved", "format-only": "Format only", "mismatch": "Found, details differ", "unresolved": "Not found",
    "attested, not resolvable offline": "Attested, not looked up", "no-index": "No QMS index given" };
  var PTR_CLS = { "resolved": "pass", "mismatch": "warn", "unresolved": "fail" };
  var RESULT_VIEWS = { dashboard: 1, findings: 1, register: 1, gate: 1, evidence: 1, draft: 1, notes: 1 };
  var ICON = {
    plus: "M12 5v14M5 12h14", arrow: "M5 12h14M13 6l6 6-6 6", down: "M12 4v11M7 10l5 5 5-5M5 20h14", print: "M7 9V4h10v5M7 17H5v-6h14v6h-2M7 14h10v6H7z",
    again: "M20 11a8 8 0 1 0-2.3 5.7M20 4v7h-7", file: "M6 3h8l4 4v14H6zM14 3v4h4", box: "M3 7l9-4 9 4v10l-9 4-9-4zM3 7l9 4 9-4M12 11v10",
    warn: "M12 3l9 16H3zM12 10v4M12 17h.01", shield: "M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z", play: "M8 5v14l11-7z",
    up: "M12 20V9M7 14l5-5 5 5M5 4h14", json: "M8 4H6v6l-2 2 2 2v6h2M16 4h2v6l2 2-2 2v6h-2", copy: "M8 8h11v12H8zM5 16V4h11"
  };

  /* ---------- small helpers ---------- */
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = String(text); return e; }
  function clear(n) { while (n.firstChild) n.removeChild(n.firstChild); return n; }
  function stKey(c) { return isOpen(c) ? "open" : c.status; }
  function chip(key) { var s = STATUS[key] || [key, "notrun"]; return el("span", "st " + s[1], s[0]); }
  function isOpen(c) { return c.status === "not-run" && c._group === "in_scope"; }
  function levelOf(c) { return c.id.indexOf("P3C-") === 0 ? "3+C" : String(c.level); }
  function p(rep) { return rep.package || {}; }
  function svg(d) { var s = document.createElementNS("http://www.w3.org/2000/svg", "svg"); s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("aria-hidden", "true");
    var pa = document.createElementNS("http://www.w3.org/2000/svg", "path"); pa.setAttribute("d", d); s.appendChild(pa); return s; }
  function plural(n, w) { return n + " " + w + (n === 1 ? "" : "s"); }
  function bytes(n) { return n < 1024 ? n + " B" : n < 1048576 ? (n / 1024).toFixed(1) + " KB" : (n / 1048576).toFixed(1) + " MB"; }
  function num(n) { return Number(n || 0).toLocaleString("en-GB"); }
  function sentence(s) {
    s = String(s || ""); if (!s) return "";
    var w = s.split(/\s/)[0], code = /[._$\/#]/.test(w.replace(/[.,:;]$/, "")) || /[a-z][A-Z]/.test(w); // file names and code words keep their case
    return (code ? s : s.charAt(0).toUpperCase() + s.slice(1)) + (/[.!?)]$/.test(s) ? "" : ".");
  }
  /* a raised key: icon block on the left, then the words */
  function btn(label, icon, cls, onClick) {
    var b = el("button", "btn" + (cls ? " " + cls : "")); b.type = "button";
    if (icon) { var ib = el("span", "ib"); ib.appendChild(svg(ICON[icon] || icon)); b.appendChild(ib); }
    b.appendChild(document.createTextNode(label));
    if (onClick) b.addEventListener("click", onClick);
    return b;
  }
  function fkey(label, icon, main, onClick) {
    var b = el("button", "fk" + (main ? " pri" : "")); b.type = "button"; b.appendChild(svg(ICON[icon] || icon)); b.appendChild(document.createTextNode(label));
    if (onClick) b.addEventListener("click", onClick); return b;
  }
  function hint(r) {
    // the command-line flags in the reasons map to fields on this page
    return String(r || "").replace(/run with --qms-index <site export qms_index\.csv>/g, "add the QMS index export under Additional QA information")
      .replace(/\(--qms-index\)/g, "(add the QMS index under Additional QA information)")
      .replace(/Give --expect-hash, or --qms-index/g, "Give the fingerprint recorded in your quality system under Additional QA information, or the QMS index")
      .replace(/\(--verify-release, /g, "(release verification after QA release, command-line tool; ")
      .replace(/\(--verify-release\)/g, "(release verification, run after QA release with the command-line tool)");
  }
  function counts(checks) {
    var k = { pass: 0, advisory: 0, "n/a-justified": 0, warn: 0, fail: 0, open: 0, "not-run": 0, inScope: 0 };
    checks.forEach(function (c) { var s = stKey(c); k[s] = (k[s] || 0) + 1; if (c._group === "in_scope") k.inScope++; });
    return k;
  }
  function sbar(parts, label) {
    var tot = parts.reduce(function (a, x) { return a + x[1]; }, 0), b = el("div", "sbar");
    b.setAttribute("role", "img"); b.setAttribute("aria-label", label + ": " + parts.filter(function (x) { return x[1]; }).map(function (x) { return x[1] + " " + x[0]; }).join(", "));
    parts.forEach(function (x) { if (!x[1] || !tot) return; var i = el("i", "k-" + x[2]); i.style.width = (100 * x[1] / tot) + "%"; b.appendChild(i); });
    return b;
  }
  /* summary of results: joined cells [label, value, note, status class] */
  function kpis(box, cells) {
    clear(box); box.style.setProperty("--n", Math.min(cells.length, 5));
    cells.forEach(function (t) {
      var k = el("div", "kpi " + (t[3] || "")); k.appendChild(el("span", "lab", t[0]));
      var v = String(t[1]); k.appendChild(el("span", "big" + (/^[0-9a-f]{8,}\u2026?\.*$/i.test(v) ? " hash" : /^[\d.,%\s\/+-]*$/.test(v) || v.length < 10 ? "" : " txt"), v));
      if (t[2]) k.appendChild(el("span", "sm", t[2])); box.appendChild(k);
    });
  }
  /* record details: joined cells [label, value, extra class] */
  function recCells(box, cells) {
    clear(box);
    cells.forEach(function (c) {
      var d = el("div", "rc" + (c[2] && /wide/.test(c[2]) ? " wide" : "")); d.appendChild(el("dt", null, c[0]));
      var v = el("dd", c[2] ? c[2].replace("wide", "").trim() || null : null, c[1] == null || c[1] === "" ? "\u2013" : c[1]);
      if (c[3]) v.id = c[3]; if (c[4]) v.title = c[4]; d.appendChild(v); box.appendChild(d);
    });
  }
  function isoShort(s) { return String(s || "").replace("T", " ").replace(/:\d\d(\.\d+)?(?=[+-]\d\d:\d\d$|Z$|$)/, "").replace(/(\+00:00|Z)$/, " UTC"); }
  function fmtWhen(iso) {
    var d = iso ? new Date(iso) : null;
    return d && !isNaN(d) ? d.toLocaleString("en-GB", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" }) : (iso || "");
  }
  function ridText() { return lastRawHash ? lastRawHash.slice(0, 16) + "\u2026" : "Being calculated"; }
  function checkRec(box, full) {
    var rep = lastRep, pk = p(rep);
    var cells = [["Package", lastIsDraft ? "Draft package" + (pk.name ? ": " + pk.name : "") : (pk.name || "Package without a name"), "wide", full ? "d-name" : null],
      ["Version", pk.dataset_version], ["Record class", pk.record_class],
      ["Level claimed", rep.level_claimed != null ? "Level " + rep.level_claimed : "None"],
      ["Level confirmed", rep.level_confirmed ? "Level " + rep.level_confirmed : "None"],
      ["Last checked", fmtWhen(rep.run_at_utc)],
      ["Report ID", ridText(), "mono rid wide", null, lastRawHash || ""]];
    if (full) { cells.push(["Access", pk.access]); cells.push(["LUSMID", rep.validator && rep.validator.version]); }
    recCells(box, cells);
  }
  function csvSave(head, rows, name) {
    var q = function (v) { v = String(v == null ? "" : v); if (/^[=+\-@\t\r]/.test(v)) v = "'" + v; return '"' + v.replace(/"/g, '""') + '"'; };
    var out = [head.map(q).join(",")].concat(rows.map(function (r) { return r.map(q).join(","); }));
    save(new Blob(["\ufeff" + out.join("\r\n") + "\r\n"], { type: "text/csv;charset=utf-8" }), name);
    engine("Saved " + plural(rows.length, "row") + " as CSV.", null, "ok");
  }
  function pkgSlug() { var pk = lastRep ? p(lastRep) : {}; return (slug(pk.name) || "package") + ((lastRep && (lastRep.run_at_utc || "").slice(0, 10)) ? "_" + lastRep.run_at_utc.slice(0, 10) : ""); }

  /* ---------- review and sign-off (Dashboard and review tools); the entries go into the PDF report ---------- */
  function signForm(box, pre) {
    clear(box); var f = el("div", "sign"), r3 = el("div", "r3");
    [["by", "Reviewed by", "for example U-201", "text"], ["role", "Role", "for example QA reviewer", "text"], ["date", "Review date", "", "date"]].forEach(function (x) {
      var l = el("label", null, x[1]), i = el("input"); i.type = x[3]; i.id = pre + "-" + x[0]; if (x[2]) i.placeholder = x[2]; i.autocomplete = "off"; l.appendChild(i); r3.appendChild(l);
    });
    f.appendChild(r3);
    var fs = el("fieldset", "dec-f"), row = el("div", "dec"); fs.appendChild(el("legend", null, "Review decision"));
    ["Accepted", "Accepted with actions", "Not accepted"].forEach(function (d) {
      var l = el("label"), i = el("input"); i.type = "radio"; i.name = pre + "-dec"; i.value = d; l.appendChild(i); l.appendChild(document.createTextNode(d)); row.appendChild(l);
    });
    fs.appendChild(row); f.appendChild(fs);
    var lr = el("label", null, "Reviewer remarks"), ta = el("textarea"); ta.id = pre + "-rem"; ta.placeholder = "Actions, justification or reference to the QMS record"; lr.appendChild(ta); f.appendChild(lr);
    var ft = el("div", "foot"); ft.appendChild(btn("Save PDF report", "down", "pri", function (e) { if (pre === "so") printReport(e); else tPdf(e); }));
    ft.appendChild(el("span", null, "Your entries go into the PDF report. Sign the PDF under your own procedure. This is not an electronic signature."));
    f.appendChild(ft); box.appendChild(f);
  }
  function signVals(pre) {
    var g = function (k) { var x = $(pre + "-" + k); return x ? x.value.trim() : ""; };
    var d = document.querySelector("input[name=" + pre + "-dec]:checked");
    return { by: g("by"), role: g("role"), date: g("date"), dec: d ? d.value : "", rem: g("rem") };
  }

  /* ---------- engine status ---------- */
  function engine(text, pct, cls) {
    $("engine-text").textContent = text;
    if (pct != null) $("engine-bar").style.width = pct + "%";
    $("engine").className = "engine" + (cls ? " " + cls : "");
  }
  function setGo(t) { $("go-t").textContent = t; }
  function enable(on) {
    if (dead) on = false;
    ["in-folder", "in-zip", "in-csv"].forEach(function (id) { $(id).disabled = !on; });
    Array.prototype.forEach.call(document.querySelectorAll(".choice"), function (b) { b.disabled = !on; });
    $("go").disabled = !on || !pending;
    ["q-file", "q-prof", "q-sample"].forEach(function (id) { $(id).disabled = !on; });
    $("q-go").disabled = !on || !qState.found;
    if (typeof tGoState === "function" && tCur) { tGoState(); Array.prototype.forEach.call(document.querySelectorAll("#t-inputs input[type=file]"), function (f) { f.disabled = !on || PREVIEW; }); }
  }
  function sysVer(v) {
    var s = $("sys-ver"); s.textContent = "LUSMID " + String(v || "").replace(/ \(specification /, ", spec ").replace(/\)$/, "");
  }

  /* ---------- routing: #/dashboard, #/new, ... ---------- */
  var TOOL_VIEWS = { reconcile: "reconcile", audit: "audit_review", testdata: "testdata", exchange: "exchange", qualify: "qualify" };
  var VIEWS = ["dashboard", "new", "qms", "reconcile", "audit", "testdata", "exchange", "qualify", "findings", "register", "gate", "evidence", "draft", "notes", "guide"];
  var NEEDS_RESULT = { findings: 1, register: 1, gate: 1, evidence: 1, draft: 1, notes: 1 };
  var curView = "dashboard";
  function route() {
    var v = (location.hash.match(/^#\/([a-z]+)/) || [])[1];
    if (!v) return;
    if (VIEWS.indexOf(v) < 0 || (NEEDS_RESULT[v] && !lastRep) || (v === "draft" && !lastIsDraft)) { v = "dashboard"; history.replaceState(null, "", "#/dashboard"); }
    show(v, true);
  }
  function show(v, focus) {
    curView = v;
    var sec = TOOL_VIEWS[v] ? "tool" : v;
    Array.prototype.forEach.call(document.querySelectorAll("main .view"), function (x) { x.hidden = x.id !== "v-" + sec; });
    if (TOOL_VIEWS[v]) toolShow(TOOL_VIEWS[v]);
    $("a-print").hidden = !(lastRep && RESULT_VIEWS[v]);
    demoStrip();
    Array.prototype.forEach.call(document.querySelectorAll(".side-nav a[data-v]"), function (a) {
      var on = a.dataset.v === v; a.classList.toggle("on", on); if (on) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
    });
    $("crumb").textContent = $("v-" + sec).dataset.title;
    document.title = $("v-" + sec).dataset.title + " | LUSMID checker | Priya Life Science";
    if (focus) { window.scrollTo(0, 0); var h = $("h-" + sec); if (h) h.focus({ preventScroll: true }); }
  }
  /* the demo strip shows on result pages for the example, and on review tool pages for a sample result */
  function demoStrip() {
    var v = curView, d = $("demo"), t = $("demo-t"), a = $("demo-a");
    if (RESULT_VIEWS[v]) {
      d.hidden = !(isDemo && lastRep) || v === "draft";
      t.textContent = "You are looking at the fictional tablet plant example. It is made up, not real data."; a.textContent = "Check your own package"; a.setAttribute("href", "#/new");
    } else if (TOOL_VIEWS[v] || v === "qms") {
      var st = TOOL_VIEWS[v] ? tState(TOOL_VIEWS[v]) : null;
      d.hidden = TOOL_VIEWS[v] ? !(st.res && st.fromSample) : !(qState.sample && qState.res);
      t.textContent = "You are looking at made-up sample files, not real data."; a.textContent = "Use your own files";
      a.setAttribute("href", TOOL_VIEWS[v] ? "#t-body" : "#q-s1");
    } else d.hidden = true;
  }
  function go(v) { if (location.hash !== "#/" + v) location.hash = "#/" + v; else route(); }
  window.addEventListener("hashchange", route);
  // in-page anchors (user guide sections, Go to section) must not break the routing
  document.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest("a[href^='#']"); if (!a) return;
    var h = a.getAttribute("href"); if (h.indexOf("#/") === 0 || h === "#") return;
    var t = $(h.slice(1)); if (!t) return;
    e.preventDefault();
    if (h === "#q-s1") qMode("setup");
    var inGuide = !!t.closest("#v-guide");
    if (inGuide && curView !== "guide") go("guide");
    setTimeout(function () { t.scrollIntoView({ block: "start" }); if (t.tabIndex >= 0 || t.hasAttribute("tabindex")) t.focus({ preventScroll: true }); }, 0);
  });
  function navState() {
    Array.prototype.forEach.call(document.querySelectorAll(".side-nav a.rv"), function (a) {
      if (lastRep) a.removeAttribute("aria-disabled"); else a.setAttribute("aria-disabled", "true");
    });
    $("nav-draft").hidden = !lastIsDraft || !lastRep;
  }
  // info buttons next to page titles
  Array.prototype.forEach.call(document.querySelectorAll(".info"), function (b) {
    b.addEventListener("click", function () { var on = b.getAttribute("aria-expanded") !== "true"; b.setAttribute("aria-expanded", String(on)); $(b.getAttribute("aria-controls")).hidden = !on; });
  });

  /* ---------- new check: steps ---------- */
  function step(n) {
    Array.prototype.forEach.call(document.querySelectorAll("#stepper li"), function (li) {
      var k = +li.dataset.s; li.className = k < n ? "done" : k === n ? "now" : "";
      li.querySelector("small").textContent = k < n ? "Done" : k === n ? "Now" : k === 4 ? "Last" : "Next";
      if (k === n) li.setAttribute("aria-current", "step"); else li.removeAttribute("aria-current");
    });
  }
  var S2_HELP = { pkg: "Adds the package folder or its ZIP. It is read on this computer and never uploaded.", csv: "Adds your Excel, CSV or Parquet files. They are read on this computer and never uploaded.", ex: "Nothing to add for the example." };
  function choose(pth) {
    path = pth; setPending(null);
    Array.prototype.forEach.call(document.querySelectorAll(".choice"), function (b) { b.setAttribute("aria-pressed", String(b.dataset.path === pth)); });
    Array.prototype.forEach.call(document.querySelectorAll(".pane"), function (x) { x.hidden = x.dataset.path !== pth; });
    $("s2-help").textContent = S2_HELP[pth];
    $("opt").hidden = pth === "csv";
    $("s2").hidden = false; $("s3").hidden = false;
    if (pth === "ex") setPending({ kind: "example", label: "the fictional tablet plant example" });
    else step(2);
  }
  function setPending(x) {
    pending = x;
    var pk = $("picked");
    if (x) { pk.hidden = false; pk.textContent = "Ready to check: " + x.label + "."; step(3); }
    else { pk.hidden = true; pk.textContent = ""; }
    $("go").disabled = !x || busy || !worker || dead;
  }
  Array.prototype.forEach.call(document.querySelectorAll(".choice"), function (b) {
    b.addEventListener("click", function () { if (!busy) choose(b.dataset.path); });
  });
  function restart() {
    if (busy) return;
    path = null; setPending(null); step(1);
    Array.prototype.forEach.call(document.querySelectorAll(".choice"), function (b) { b.setAttribute("aria-pressed", "false"); });
    ["o-hash", "o-level", "o-family", "o-hosting", "o-qms"].forEach(function (id) { $(id).value = ""; });
    $("o-strict").checked = false; qmsNames();
    $("s2").hidden = true; $("s3").hidden = true; $("opt").hidden = true;
  }
  $("restart").addEventListener("click", restart);
  function qmsNames() {
    var fs = Array.prototype.slice.call($("o-qms").files || []), n = $("o-qms-n");
    if (fs.length) n.textContent = "Chosen: " + fs.map(function (f) { return f.name; }).join(", ");
    else { clear(n); n.appendChild(document.createTextNode("No index yet? Make one on the ")); var a = el("a", null, "QMS import"); a.href = "#/qms"; n.appendChild(a); n.appendChild(document.createTextNode(" page.")); }
  }
  $("o-qms").addEventListener("change", qmsNames);
  // opening New check from a result starts a clean form
  var freshForm = false;
  window.addEventListener("hashchange", function () { if (location.hash === "#/new" && freshForm && !busy) { freshForm = false; restart(); } });
  /* Check again, Add fingerprint, Change index: back to New check with the same choice kept */
  function keepForm() { freshForm = false; go("new"); if (!path) choose(isDemo || !lastRep ? "ex" : "pkg"); }
  function checkAgain() {
    if (busy || dead) return;
    keepForm();
    setTimeout(function () { if (pending && !$("go").disabled) $("go").click(); }, 0);
  }
  function focusField(id) { keepForm(); $("opt").hidden = path === "csv"; setTimeout(function () { var f = $(id); f.scrollIntoView({ block: "center" }); f.focus(); }, 60); }
  function addFingerprint() { focusField("o-hash"); }

  $("go").addEventListener("click", function () {
    if (!pending || busy || dead) return;
    var x = pending;
    busy = true; enable(false); setGo("Reading your files\u2026");
    runKind = x.kind === "csv" ? "draft" : x.kind === "example" ? "example" : "check";
    var pr = x.kind === "files" ? readAll(x.list).then(function (files) { return runCheck(files, null, x.name); }) :
      x.kind === "zip" ? x.file.arrayBuffer().then(function (b) { return runCheck(null, b, x.name); }) :
      x.kind === "csv" ? runDraft(x.list) : runExample();
    pr.catch(readFail);
  });
  function idle() { busy = false; setGo("Start the check"); $("stop").hidden = true; enable(true); }
  /* Stop: end a long check by stopping the engine, then start it again (the chosen files stay chosen) */
  $("stop").addEventListener("click", function () {
    if (!busy || !worker) return;
    worker.terminate(); worker = null; engineReady = false; sentFiles = null; restarting = true;
    busy = false; setGo("Start the check"); $("stop").hidden = true; enable(false);
    engine("Check stopped. The checker is starting again\u2026", 0, "");
    start();
  });
  /* SHA-256 of each input file, for the report (data integrity record) */
  function sha256(buf) {
    if (!buf || !(window.crypto && crypto.subtle)) return Promise.resolve("");
    return crypto.subtle.digest("SHA-256", buf).then(function (h) {
      return Array.prototype.map.call(new Uint8Array(h), function (b) { return ("0" + b.toString(16)).slice(-2); }).join("");
    }).catch(function () { return ""; });
  }
  function fileRecord(list) {
    return Promise.all(list.filter(function (x) { return x[1]; }).map(function (x) {
      return sha256(x[1]).then(function (h) { return { path: x[0], size: x[1].byteLength, sha: h }; });
    }));
  }
  function readFail(e) {
    var m = String(e && (e.name ? e.name + ": " + e.message : e) || e);
    fail(/NotReadable|NotFound|Security/i.test(m) ? "READ: " + m : m, m);
  }

  /* ---------- the engine (worker.js) ---------- */
  /* preview build (a static demo page): no engine; shows a result the real engine made for the fictional example */
  var PREVIEW = window.LUSMID_PREVIEW || "";
  function previewStart() {
    document.body.classList.add("is-preview"); dead = true; enable(false); waitMsg(false);
    Array.prototype.forEach.call(document.querySelectorAll(".side-nav a.xt"), function (a) { a.hidden = true; });
    var n = el("p", "chk-note", "This is a preview. It shows a result the real checker made for the fictional example. Checking your own files needs the full checker, which is not online yet.");
    n.id = "pv-note"; $("v-new").insertBefore(n, $("v-new").querySelector(".split"));
    var n2 = el("p", "chk-note", "This is a preview. Below is a made-up sample export that the real tool converted. Converting your own export needs the full checker, which is not online yet.");
    n2.id = "pv-note-q"; $("v-qms").insertBefore(n2, $("q-s1"));
    var n3 = el("p", "chk-note", "This is a preview. Below is the result the real tool gave for made-up sample files. Using your own files needs the full checker, which is not online yet.");
    n3.id = "pv-note-t"; $("v-tool").insertBefore(n3, $("t-wait"));
    fetch(BASE + "preview_tools.json").then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }).then(function (d) {
      tSpec = d.spec || [];
      Object.keys(d.results || {}).forEach(function (m) {
        var st = tState(m), x = d.results[m]; st.res = x.result; st.sampleNames = x.inputs || {}; st.opts = x.options || {}; st.fromSample = true;
      });
      if (TOOL_VIEWS[curView]) { toolShow(TOOL_VIEWS[curView]); demoStrip(); }
    }).catch(function () {});
    fetch(BASE + "preview_qms.json").then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }).then(function (d) {
      qState = { bytes: null, name: d.name, found: d.found, prof: null, res: null, profile: null, hrowManual: false, sample: true };
      var pk = $("q-picked"); pk.hidden = false; pk.textContent = "Sample export (made-up data): " + d.name;
      qRender(d.found); qShowResult(d.result); engine("Preview: sample result only. Nothing is uploaded.", 100, "ok");
    }).catch(function () {});
    fetch(BASE + PREVIEW).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }).then(function (d) {
      sysVer(d.version); runKind = "demo"; lastInput = "the fictional tablet plant example, with its built-in QMS index export (result made by the full checker; shown in the preview)"; showResult(d.result, null);
      engine("Preview: sample result only. Nothing is uploaded.", 100, "ok");
    }).catch(function () { engine("The sample result could not be loaded. Reload the page.", 0, "err"); waitMsg(true); });
  }
  function previewOff(e, isPrint) { if (!PREVIEW || isPrint) return false; if (e) e.stopImmediatePropagation(); engine("Saving files is switched off in this preview. Printing and Save PDF report work.", 100, ""); return true; }
  function start() {
    if (PREVIEW) { previewStart(); return; }
    if (!window.Worker || !window.WebAssembly) {
      dead = true; engine("This browser cannot run the checker. Use a current Chrome, Edge, Firefox or Safari.", 0, "err"); waitMsg(true); return;
    }
    fetch(BASE + "manifest.json", { cache: "no-cache" }).then(function (r) { return r.json(); }).then(function (m) {
      manifest = m;
      worker = new Worker(BASE + "worker.js?v=" + encodeURIComponent(m.build || ""), { type: "module" });
      worker.onmessage = onMsg;
      worker.onerror = function (e) { dead = true; fail("The checker stopped: " + (e.message || "unknown error"), null, true); };
      worker.postMessage({ type: "boot", manifest: m });
    }).catch(function () { dead = true; enable(false); engine("The checker files could not be loaded. Reload the page.", 0, "err"); waitMsg(true); });
  }
  function waitMsg(failed) {
    if (lastRep) return;
    $("dash-wait-h").textContent = failed ? "The checker could not start" : "Checking the example";
    $("dash-wait-p").textContent = failed ? "Reload the page. If it fails again, use a current Chrome, Edge or Firefox, or the command-line tool (lusmid validate <folder>)." :
      "The fictional tablet plant example is being checked in this browser tab so you can see a full result. This takes 10 to 30 seconds.";
    if (failed) $("dash-wait").querySelector(".spin").hidden = true;
  }
  function onMsg(e) {
    var m = e.data;
    if (m.type === "progress") engine(restarting ? "Check stopped. Starting the checker again: " + m.step : m.step, m.pct, "");
    else if (m.type === "ready") {
      engineReady = true; sysVer(m.version);
      try { tSpec = JSON.parse(m.tools || "[]"); if (!Array.isArray(tSpec)) tSpec = []; } catch (e) { tSpec = []; }
      if (TOOL_VIEWS[curView]) toolShow(TOOL_VIEWS[curView]); engine(restarting ? "Check stopped. The checker is ready again; nothing is uploaded." : "Ready. Nothing is uploaded.", 100, "ok"); restarting = false; enable(true);
      if (!lastRep && !busy) { waitMsg(false); busy = true; enable(false); runKind = "demo"; runExample().catch(readFail); }
    }
    else if (m.type === "result") { idle(); engine("Done. Nothing was uploaded.", 100, "ok"); showResult(m.report, null); }
    else if (m.type === "draft") { idle(); engine("Done. Draft written in this browser; nothing was uploaded.", 100, "ok"); showResult(m.report, m.zip); }
    else if (m.type === "qms") qmsResult(m);
    else if (m.type === "tool") toolMsg(m);
    else if (m.type === "error") { if (m.fatal) dead = true; fail(m.message, m.detail, m.fatal); }
  }
  function fail(msg, detail, fatal) {
    msg = String(msg || "");
    if (tOp) { toolFail(msg, detail); return; }
    if (qOp) { // an error of the QMS import page stays on that page
      qOp = null; busy = false; setGo("Start the check"); enable(!dead);
      engine(dead ? "The checker stopped. Reload the page." : "The export could not be converted.", 0, "err");
      qError("The export could not be converted", [msg].concat(detail && detail !== msg ? ["Technical detail: " + detail] : [])); return;
    }
    busy = false; setGo("Start the check"); $("stop").hidden = true; sentFiles = null; enable(!dead);
    if (fatal && !engineReady) {
      $("sys-ver").textContent = "Engine not started";
      engine("The checker could not start in this browser. Reload the page.", 0, "err"); waitMsg(true); return;
    }
    engine(dead ? "The checker stopped. Reload the page before the next check." : "The check could not finish.", 0, "err");
    if (runKind === "demo") { // the automatic example failed: say so on the dashboard, keep the rest usable
      $("dash-wait-h").textContent = "The example could not be checked"; $("dash-wait-p").textContent = msg; $("dash-wait").querySelector(".spin").hidden = true; return;
    }
    var xl = runKind === "draft";
    var plain = /^READ: /.test(msg) ? "A file could not be read. It may have been moved, changed or opened by another program after you chose it. Choose it again and press Start the check." :
      /^HASH: /.test(msg) ? msg.slice(6) :
      /^NODATA$/.test(msg) ? "No Excel, CSV or Parquet file was found in what you chose. Choose a .xlsx, .xlsm, .csv or .parquet file." :
      xl && /BadZipFile|not a zip file|InvalidFileException|encrypt|password/i.test(msg) ? "This Excel file could not be opened. It may be password-protected or damaged. Open it in Excel, remove the password, and save it again as Excel Workbook (.xlsx) or as CSV." :
      /fetch|NetworkError|Failed to fetch/i.test(msg) && !xl ? "The example files could not be loaded. Check the internet connection and reload the page." :
      /BadZipFile|not a zip file/i.test(msg) ? "This file is not a valid ZIP. Make a new ZIP of the package folder and try again." :
      /MemoryError|out of memory|RangeError/i.test(msg) ? "The package is too large for this browser tab. Run the command-line tool instead: lusmid validate <folder>." :
      /unsafe path in ZIP/i.test(msg) ? "The ZIP holds a file path that points outside the package. It was not opened." :
      dead ? "The checker stopped and must be restarted. Reload the page, then try again. A very large package can be checked with the command-line tool: lusmid validate <folder>." :
      "The checker stopped with an error. The same package can be checked with the command-line tool: lusmid validate <folder>.";
    errPanel("The check could not finish", plain, detail);
  }
  function errPanel(head, text, detail) {
    lastRep = null; isDemo = false; navState(); clearCounts();
    $("a-print").hidden = true; $("d-act").hidden = true; $("dash").hidden = true; $("dash-wait").hidden = true;
    var box = clear($("dash-err")); box.hidden = false;
    box.appendChild(el("b", null, head)); box.appendChild(el("p", null, text));
    if (detail) { var det = el("details"); det.appendChild(el("summary", null, "Technical detail")); det.appendChild(el("pre", null, detail)); box.appendChild(det); }
    var a = el("a", "btn pri"); a.href = "#/new"; var ib = el("span", "ib"); ib.appendChild(svg(ICON.plus)); a.appendChild(ib); a.appendChild(document.createTextNode("New check")); a.style.marginTop = "12px"; box.appendChild(a);
    step(4); go("dashboard"); demoStrip(); setTimeout(function () { $("h-dashboard").focus(); }, 0);
  }

  /* ---------- inputs ---------- */
  function readAll(list) {
    return Promise.all(list.map(function (x) { return x.file.arrayBuffer().then(function (b) { return { path: x.path, bytes: b }; }); }));
  }
  function alertInline(t) { if (busy) idle(); engine(t, null, "err"); }
  function opts() {
    var o = { level: $("o-level").value, expectHash: $("o-hash").value.trim(), family: $("o-family").value, hosting: $("o-hosting").value, strict: $("o-strict").checked };
    if (runKind === "demo") o = { level: "", expectHash: "", family: "", hosting: "", strict: false };
    if ((o.family && !o.hosting) || (!o.family && o.hosting)) { alertInline("Choose both the AI family and where it runs, or neither."); return null; }
    if (o.expectHash && !/^(sha256:)?[0-9a-f]{64}$/i.test(o.expectHash)) {
      alertInline("The fingerprint must be the 64 letters and numbers that the release record shows (0-9, a-f). Check it under Additional QA information."); return null;
    }
    var qs = runKind === "demo" ? [] : Array.prototype.slice.call($("o-qms").files);
    if (!qs.length && qmsReady && runKind !== "demo") { // the index made on the QMS import page
      o.qms = qmsReady.csv.slice(0); o.qmsMeta = qmsReady.meta ? qmsReady.meta.slice(0) : null;
      o.qmsName = "qms_index.csv (made on the QMS import page)"; o.qmsMetaName = "qms_index.meta.json (made on the QMS import page)";
      return Promise.resolve(o);
    }
    var csv = qs.filter(function (f) { return /\.csv$/i.test(f.name); })[0], meta = qs.filter(function (f) { return /\.json$/i.test(f.name); })[0];
    if (qs.length && !csv) { alertInline("Choose the QMS index CSV (and its .meta.json)."); return null; }
    if (!csv) return Promise.resolve(o);
    return Promise.all([csv.arrayBuffer(), meta ? meta.arrayBuffer() : null]).then(function (b) { o.qms = b[0]; o.qmsMeta = b[1]; o.qmsName = csv.name; o.qmsMetaName = meta ? meta.name : ""; return o; });
  }
  function begin(label) { busy = true; enable(false); if (runKind !== "demo") { step(3); $("stop").hidden = false; } setGo("Checking\u2026"); engine(label, 5, ""); }
  function runCheck(files, zip, name, qmsOverride) {
    var pr = opts(); if (!pr) return Promise.resolve();
    begin("Checking " + name);
    return pr.then(function (o) {
      var builtIn = !!(qmsOverride && !o.qms);
      if (builtIn) { o.qms = qmsOverride[0]; o.qmsMeta = qmsOverride[1]; o.qmsName = manifest.example_qms; o.qmsMetaName = manifest.example_qms_meta; }
      lastOpts = { level: o.level, strict: o.strict, qms: !!o.qms, expectHash: !!o.expectHash, family: o.family, hosting: o.hosting };
      lastInput = (runKind === "demo" ? "the fictional tablet plant example" : pending && pending.label ? pending.label : name) +
        (builtIn ? ", with its built-in QMS index export" : qmsOverride && o.qms ? ", with your QMS index export" : "");
      var zipName = runKind === "demo" || runKind === "example" ? manifest.example_zip : pending && pending.file ? pending.file.name : name + ".zip";
      var ins = zip ? [[zipName, zip]] : files.map(function (f) { return [f.path, f.bytes]; });
      if (o.qms) ins.push([o.qmsName || "QMS index (CSV)", o.qms]);
      if (o.qmsMeta) ins.push([o.qmsMetaName || "QMS index (meta.json)", o.qmsMeta]);
      delete o.qmsName; delete o.qmsMetaName;
      return fileRecord(ins).then(function (rec) {
        if (!busy || !worker) return; // stopped while the files were being fingerprinted
        sentFiles = rec;
        var transfer = zip ? [zip] : files.map(function (f) { return f.bytes; });
        worker.postMessage({ type: "check", files: files, zip: zip, options: o }, transfer);
      });
    });
  }
  function stripTop(list) {
    // a folder pick gives "folder/sub/file": drop the first part so the package root is the chosen folder
    var tops = {};
    list.forEach(function (x) { tops[x.path.split("/")[0]] = 1; });
    if (Object.keys(tops).length === 1 && list.every(function (x) { return x.path.indexOf("/") > 0; })) {
      var top = Object.keys(tops)[0];
      list.forEach(function (x) { x.path = x.path.slice(top.length + 1); });
      return top;
    }
    return "package";
  }
  $("in-folder").addEventListener("change", function () {
    var list = Array.prototype.map.call(this.files, function (f) { return { file: f, path: f.webkitRelativePath || f.name }; });
    this.value = "";
    if (!list.length) { alertInline("That folder is empty. Choose the package folder, the one that holds datapackage.json."); return; }
    var name = stripTop(list);
    setPending({ kind: "files", list: list, name: name, label: "folder " + name + " (" + plural(list.length, "file") + ")" });
  });
  $("in-zip").addEventListener("change", function () {
    var f = this.files[0]; this.value = ""; if (!f) return;
    setPending({ kind: "zip", file: f, name: f.name.replace(/\.zip$/i, ""), label: "ZIP file " + f.name });
  });
  $("in-csv").addEventListener("change", function () {
    var list = Array.prototype.map.call(this.files, function (f) { return { file: f, path: f.name }; });
    this.value = ""; if (!list.length) return;
    if (list.some(function (x) { return /\.xls$/i.test(x.path); })) { alertInline("Old .xls files cannot be read. In Excel use File, Save As, and choose Excel Workbook (.xlsx) or CSV."); return; }
    setPending({ kind: "csv", list: list, label: list.length === 1 ? list[0].path : plural(list.length, "file") + ": " + list.map(function (x) { return x.path; }).join(", ") });
  });
  function runDraft(list) {
    lastOpts = null; lastInput = pending && pending.label ? pending.label : "";
    begin("Writing a draft package");
    var name = list.length === 1 ? list[0].path.replace(/\.(csv|parquet|xlsx|xlsm)$/i, "") : "";
    return readAll(list).then(function (files) {
      return fileRecord(files.map(function (f) { return [f.path, f.bytes]; })).then(function (rec) {
        if (!busy || !worker) return;
        sentFiles = rec;
        worker.postMessage({ type: "draft", files: files, name: slug(name) }, files.map(function (f) { return f.bytes; }));
      });
    });
  }
  function slug(s) { return String(s || "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 60); }
  function runExample() {
    return Promise.all([manifest.example_zip, manifest.example_qms, manifest.example_qms_meta].map(function (u) {
      return fetch(BASE + u).then(function (r) { if (!r.ok) throw new Error("Failed to fetch " + u); return r.arrayBuffer(); });
    })).then(function (b) { return runCheck(null, b[0], "the fictional tablet plant example", [b[1], b[2]]); });
  }
  /* drag and drop: a ZIP, or a folder */
  var drop = $("drop");
  ["dragenter", "dragover"].forEach(function (t) { drop.addEventListener(t, function (e) { e.preventDefault(); if (!busy && worker) drop.classList.add("on"); }); });
  ["dragleave", "drop"].forEach(function (t) { drop.addEventListener(t, function () { drop.classList.remove("on"); }); });
  drop.addEventListener("drop", function (e) {
    e.preventDefault();
    if (busy || !manifest || $("in-folder").disabled) return;
    var items = e.dataTransfer.items, entry = items && items[0] && items[0].webkitGetAsEntry ? items[0].webkitGetAsEntry() : null;
    if (entry && entry.isDirectory) {
      walk(entry, "").then(function (list) {
        if (!list.length) { alertInline("That folder is empty. Drop the package folder, the one that holds datapackage.json."); return; }
        setPending({ kind: "files", list: list, name: entry.name, label: "folder " + entry.name + " (" + plural(list.length, "file") + ")" });
      });
    } else {
      var f = e.dataTransfer.files[0];
      if (f && /\.zip$/i.test(f.name)) setPending({ kind: "zip", file: f, name: f.name.replace(/\.zip$/i, ""), label: "ZIP file " + f.name });
      else alertInline("Drop a package folder or a ZIP file.");
    }
  });
  function walk(dir, prefix) {
    return new Promise(function (res) {
      var reader = dir.createReader(), all = [];
      (function more() {
        reader.readEntries(function (ents) {
          if (!ents.length) {
            Promise.all(all.map(function (en) {
              var pp = prefix + en.name;
              if (en.isDirectory) return walk(en, pp + "/");
              return new Promise(function (r2) { en.file(function (f) { r2([{ file: f, path: pp }]); }, function () { r2([]); }); });
            })).then(function (parts) { res([].concat.apply([], parts)); });
            return;
          }
          all = all.concat(ents); more();
        }, function () { res([]); });
      })();
    });
  }

  /* ---------- QMS import: eQMS document-list export -> QMS index (lusmid.qms_import in the worker, as the CLI) ---------- */
  var qState = { bytes: null, name: "", found: null, prof: null, res: null, profile: null, hrowManual: false, sample: false },
    qOp = null, qmsReady = null, qAll = false;
  var Q_REQ = { document_id: 1, version: 1, status: 1 };
  var Q_SETUP = ["q-s2", "q-s2w", "q-s2p", "q-s3"];
  function qMsg(t, cls) { engine(t, null, cls || ""); }
  function qSend(op, extra) {
    qOp = op; busy = true; enable(false);
    engine(op === "detect" ? "Reading the export " + qState.name : "Converting the export", op === "detect" ? 30 : 60, "");
    worker.postMessage(Object.assign({ type: "qms", op: op, bytes: qState.bytes.slice(0), name: qState.name }, extra || {}));
  }
  /* the page has two modes: set-up (sections 1 to 5) and result (QMS import: result) */
  function qMode(m) {
    var res = m === "result";
    $("q-s1").hidden = res; Q_SETUP.forEach(function (id) { $(id).hidden = res || !qState.found; });
    $("q-res").hidden = !res; $("q-keys").hidden = !res;
    var t = res ? "QMS import: result" : "QMS import";
    $("v-qms").dataset.title = t; $("h-qms").textContent = t;
    $("q-lead").textContent = res ? "The QMS index is ready." + (qState.res && (qState.res.warnings || []).length ? " Read the warning before you use it." : "") :
      "Turn the document list from your eQMS into the QMS index that LUSMID uses to find evidence. No connection to your eQMS is needed.";
    if (curView === "qms") { $("crumb").textContent = t; document.title = t + " | LUSMID checker | Priya Life Science"; demoStrip(); }
  }
  function qStart(buf, name, sample) {
    qState = { bytes: buf, name: name, found: null, prof: qState.prof, res: null, profile: null, hrowManual: false, sample: !!sample };
    $("q-err").hidden = true; qMode("setup");
    var pk = $("q-picked"); pk.hidden = false; pk.textContent = (sample ? "Sample export (made-up data): " : "Export: ") + name + ", " + bytes(buf.byteLength);
    qSend("detect", {});
  }
  $("q-file").addEventListener("change", function () {
    var f = this.files[0]; this.value = ""; if (!f) return;
    if (/\.xls$/i.test(f.name)) { qMsg("Old .xls files cannot be read. In Excel use File, Save As, and choose Excel Workbook (.xlsx) or CSV.", "err"); return; }
    f.arrayBuffer().then(function (b) { qStart(b, f.name, false); }).catch(function (e) { qMsg("The file could not be read: " + e.message, "err"); });
  });
  $("q-prof").addEventListener("change", function () {
    var f = this.files[0]; this.value = ""; if (!f) return;
    f.text().then(function (t) {
      var pr = JSON.parse(t);
      if (!pr || pr.format !== "lusmid-qms-mapping/0.1") throw new Error("not a LUSMID QMS mapping file");
      qState.prof = pr; qMsg("Mapping file " + f.name + " loaded" + (qState.found ? " and applied." : ". Now choose the export."), "ok");
      if (qState.found) qRender(qState.found);
    }).catch(function (e) { qMsg("The mapping file could not be used: " + e.message, "err"); });
  });
  $("q-sample").addEventListener("click", function () {
    if (!manifest || !manifest.example_qms_export) return;
    fetch(BASE + manifest.example_qms_export).then(function (r) { if (!r.ok) throw new Error(r.status); return r.arrayBuffer(); })
      .then(function (b) { qState.prof = null; qStart(b, "example_qms_export.csv", true); })
      .catch(function () { qMsg("The sample export could not be loaded. Check the internet connection.", "err"); });
  });
  $("q-sheet").addEventListener("change", function () { if (qState.bytes) { qState.hrowManual = false; qSend("detect", { sheet: this.value }); } });
  $("q-hrow").addEventListener("change", function () {
    var n = parseInt(this.value, 10); if (!qState.bytes || !(n >= 1)) return;
    qState.hrowManual = true; qSend("detect", { sheet: qState.found && qState.found.sheet, headerRow: n - 1 });
  });
  function qOptions(sel, cols, cur) {
    clear(sel); var o = el("option", null, "Not in this export"); o.value = ""; sel.appendChild(o);
    cols.forEach(function (c) { var x = el("option", null, c); x.value = c; sel.appendChild(x); });
    sel.value = cols.indexOf(cur) >= 0 ? cur : "";
  }
  function qRender(f) {
    var pr = qState.prof || {}, pc = pr.columns || {}, cols = f.columns;
    $("q-found").textContent = (qState.name ? qState.name + ": " : "") + "column names found in row " + f.header_row + (f.sheet ? " of sheet \u201c" + f.sheet + "\u201d" : "") +
      ", " + cols.length + " columns. Check that each LUSMID field shows the right column of your export.";
    $("q-sheet-l").hidden = !(f.sheets && f.sheets.length > 1);
    if (f.sheets && f.sheets.length > 1) { qOptions($("q-sheet"), f.sheets, f.sheet); $("q-sheet").firstChild.remove(); $("q-sheet").value = f.sheet; }
    $("q-hrow").value = f.header_row;
    var tb = clear($("q-map"));
    f.fields.forEach(function (fld) {
      var tr = el("tr"), th = el("th", null, f.field_labels[fld] || fld); th.scope = "row";
      if (Q_REQ[fld]) th.appendChild(el("span", "q-req", fld === "version" ? "needed (or major version)" : "needed"));
      var td = el("td"), s = el("select"); s.dataset.f = fld; s.setAttribute("aria-label", "Column for " + (f.field_labels[fld] || fld));
      qOptions(s, cols, fld in pc ? pc[fld] : f.suggested[fld]);
      var v = el("td", "mono");
      var showV = function () { var j = cols.indexOf(s.value); v.textContent = j < 0 ? "Not mapped" : (f.sample[0] && f.sample[0][j]) || "Empty"; };
      s.addEventListener("change", showV); showV();
      td.appendChild(s); tr.appendChild(th); tr.appendChild(td); tr.appendChild(v); tb.appendChild(tr);
    });
    var wb = clear($("q-words")), pw = pr.status_words || {}, skip = pr.skip_statuses || [];
    if (!f.status_words.length) { var r0 = el("tr"), c0 = el("td", "none", "Choose the Status column above to see its words."); c0.colSpan = 4; r0.appendChild(c0); wb.appendChild(r0); }
    f.status_words.forEach(function (w) {
      var tr = el("tr", w.known ? null : "q-unknown"); tr.dataset.w = w.word; tr.dataset.def = w.known ? w.maps_to : "";
      tr.appendChild(el("td", null, w.word)); tr.appendChild(el("td", null, String(w.count)));
      var td = el("td"), s = el("select"); s.setAttribute("aria-label", "Meaning of " + w.word);
      if (!w.known) { var k = el("option", null, "Unknown: keep as \u201c" + w.maps_to + "\u201d (not in force)"); k.value = ""; s.appendChild(k); }
      f.index_statuses.forEach(function (st) {
        var lab = st === "pending_effective" ? "Approved, not yet effective" : st === "in_review" ? "In review" : st.charAt(0).toUpperCase() + st.slice(1).replace("_", " ");
        var o = el("option", null, lab + (st === "effective" || st === "approved" ? " (in force)" : "")); o.value = st; s.appendChild(o);
      });
      var key = Object.keys(pw).filter(function (k2) { return k2.toLowerCase() === w.word.toLowerCase(); })[0];
      s.value = key ? pw[key] : (w.known ? w.maps_to : "");
      td.appendChild(s); tr.appendChild(td);
      var tc = el("td"), lb = el("label"), cb = el("input"); cb.type = "checkbox"; cb.setAttribute("aria-label", "Leave out rows with status " + w.word);
      cb.checked = skip.some(function (x) { return x.toLowerCase() === w.word.toLowerCase(); });
      lb.appendChild(cb); lb.appendChild(document.createTextNode("Leave out")); tc.appendChild(lb); tr.appendChild(tc); wb.appendChild(tr);
    });
    var sh = clear($("q-shead")), hr = el("tr"); cols.forEach(function (c) { hr.appendChild(el("th", null, c)); }); sh.appendChild(hr);
    var sb = clear($("q-sbody")); f.sample.forEach(function (r) { var tr = el("tr"); cols.forEach(function (c, j) { tr.appendChild(el("td", null, r[j] || "Empty")); }); sb.appendChild(tr); });
    if (pr.system) $("q-system").value = pr.system;
    $("q-order").value = pr.date_order || "";
    $("q-order-hint").textContent = f.date_order_hint ? "Found from the data: " + (f.date_order_hint === "dmy" ? "day/month/year." : "month/day/year.") :
      f.needs_date_order ? "Choose one: some dates could be read either way." : "";
    if (pr.utc_offset) $("q-off").value = pr.utc_offset;
    $("q-tpl").value = pr.ref_id_template || "{document_id}@{version}";
    $("q-pid").value = (pr.patterns || {}).document_id || ""; $("q-pver").value = (pr.patterns || {}).version || "";
    if (qState.sample) {
      if (!$("q-system").value) $("q-system").value = "eqms:QMS-01";
      if (!$("q-off").value) $("q-off").value = "+00:00";
      if (!$("q-by").value) $("q-by").value = "U-5KD20M";
      if (!$("q-vdoc").value) { $("q-vdoc").value = "VAL-QMS-EXPORT-0002"; $("q-vver").value = "1"; }
      if (!$("q-at").value) $("q-at").value = "2026-12-23T09:30";
    }
    f.notes.forEach(function (n) { qMsg(n, ""); });
    Q_SETUP.forEach(function (id) { $(id).hidden = false; });
  }
  function qProfile() {
    var f = qState.found, cols = {}, words = {}, skip = [];
    Array.prototype.forEach.call(document.querySelectorAll("#q-map select"), function (s) { if (s.value) cols[s.dataset.f] = s.value; });
    Array.prototype.forEach.call(document.querySelectorAll("#q-words tr[data-w]"), function (tr) {
      var s = tr.querySelector("select"), cb = tr.querySelector("input");
      if (s.value && s.value !== tr.dataset.def) words[tr.dataset.w] = s.value;
      if (cb.checked) skip.push(tr.dataset.w);
    });
    return { format: "lusmid-qms-mapping/0.1", system: $("q-system").value.trim(), columns: cols,
      header_row: qState.hrowManual ? f.header_row - 1 : null, sheet: f.sheets && f.sheets.length > 1 ? f.sheet : null,
      date_order: $("q-order").value || f.date_order_hint || null, utc_offset: $("q-off").value.trim() || null,
      ref_id_template: $("q-tpl").value.trim() || "{document_id}@{version}", status_words: words, skip_statuses: skip,
      patterns: (function () { var o = {}; if ($("q-pid").value.trim()) o.document_id = $("q-pid").value.trim(); if ($("q-pver").value.trim()) o.version = $("q-pver").value.trim(); return o; })() };
  }
  $("q-go").addEventListener("click", function () {
    if (busy || !qState.found || !worker) return;
    var pr = qProfile(), off = pr.utc_offset, at = $("q-at").value;
    qState.profile = pr;
    qSend("run", { profile: pr, sheet: pr.sheet, meta: { exported_at: at ? at + (off ? (off === "Z" ? "+00:00" : off) : "") : "",
      exported_by: $("q-by").value.trim(), interface_doc: $("q-vdoc").value.trim(), interface_version: $("q-vver").value.trim() } });
  });
  function qError(head, items) {
    var b = clear($("q-err")); b.hidden = false; qMode("setup");
    b.appendChild(el("b", null, head));
    if (items && items.length) { var ul = el("ul", "list"); items.slice(0, 60).forEach(function (t) { ul.appendChild(el("li", null, t)); }); if (items.length > 60) ul.appendChild(el("li", null, "\u2026 and " + (items.length - 60) + " more")); b.appendChild(ul); }
    b.scrollIntoView({ block: "nearest" });
  }
  function csvRows(t) {
    var rows = [], row = [], cur = "", q = false;
    for (var i = 0; i < t.length; i++) {
      var ch = t[i];
      if (q) { if (ch === '"') { if (t[i + 1] === '"') { cur += '"'; i++; } else q = false; } else cur += ch; }
      else if (ch === '"') q = true; else if (ch === ",") { row.push(cur); cur = ""; }
      else if (ch === "\n") { row.push(cur.replace(/\r$/, "")); rows.push(row); row = []; cur = ""; } else cur += ch;
    }
    if (cur || row.length) { row.push(cur); rows.push(row); }
    return rows;
  }
  var Q_ST = { effective: ["Effective", "pass"], approved: ["Approved", "pass"], pending_effective: ["Not yet effective", "open"], superseded: ["Superseded", "na"],
    obsolete: ["Obsolete", "na"], draft: ["Draft", "notrun"], cancelled: ["Cancelled", "notrun"], in_review: ["In review", "notrun"] };
  function qShowResult(r) {
    qState.res = r; $("q-err").hidden = true;
    if (r.problem) { qError("The export could not be read", [r.problem]); return; }
    if (!r.ok) { qError("Nothing was made: " + (r.errors.length === 1 ? "1 problem" : r.errors.length + " problems") + " to fix in the export or the choices above", r.errors.concat((r.warnings || []).map(function (w) { return "Warning: " + w; }))); return; }
    var st = r.stats || {}, by = st.by_status || {}, meta = r.meta || (function () { try { return JSON.parse(r.meta_json || "{}"); } catch (e) { return {}; } })(), cv = meta.conversion || {};
    $("q-sum").textContent = plural(st.rows_written, "document") + ": " + Object.keys(by).map(function (k) { return by[k] + " " + k.replace("_", " "); }).join(", ") +
      (st.rows_skipped_by_status ? "; " + st.rows_skipped_by_status + " left out by status" : "") + ". From " + (st.source_file || "") + ", mapping fingerprint " + String(st.profile_sha256 || "").slice(0, 12) + "\u2026";
    var ifr = meta.export_interface_ref || {};
    recCells($("q-rec"), [["Record type", "QMS index"], ["Source system", meta.source_system], ["Exported at", isoShort(meta.exported_at)],
      ["Exported by", meta.exported_by], ["Validation report", ifr.ref_id, "wide"]]);
    var inForce = (by.effective || 0) + (by.approved || 0), known = inForce + (by.pending_effective || 0) + (by.superseded || 0);
    kpis($("q-tiles"), [["Documents", String(st.rows_written || 0), "Read and written", "none"], [by.approved ? "Effective or approved" : "Effective", String(inForce), "In force", "ok"],
      ["Not yet effective", String(by.pending_effective || 0), "Approved, not in force", by.pending_effective ? "mid" : "none"], ["Superseded", String(by.superseded || 0), "Not in force", "none"],
      ["Draft, obsolete or other", String((st.rows_written || 0) - known), "Not in force", "none"]]);
    var ul = clear($("q-msgs"));
    var msg = function (kind, text) { var li = el("li"); li.appendChild(chip(kind)); li.appendChild(el("span", null, text)); ul.appendChild(li); };
    (r.warnings || []).forEach(function (w) { msg("warn", sentence(w)); });
    (r.notes || []).forEach(function (n) { msg("advisory", sentence(n)); });
    if (r.meta_problems && r.meta_problems.length) r.meta_problems.forEach(function (m) { msg("warn", "Export record not ready (needed for Level 2): " + m); });
    else msg("advisory", "Export record ready: qms_index.meta.json names the eQMS, the export time and person, the validation report, and this conversion (tool version, source file and mapping fingerprints).");
    $("q-dl-meta").disabled = !!(r.meta_problems && r.meta_problems.length);
    qAll = false; qTable();
    var conv = clear($("q-conv"));
    [["Tool", cv.tool || r.tool || ""], ["Source file", st.source_file || cv.source_file], ["Source file SHA-256", st.source_sha256 || cv.source_sha256], ["Mapping SHA-256", st.profile_sha256 || cv.mapping_sha256],
      ["Rows read", st.rows_read], ["Rows written", st.rows_written], ["Rows left out", (st.rows_skipped_by_status || 0) + (st.blank_rows ? " (and " + st.blank_rows + " blank rows)" : "")],
      ["Converted at", isoShort(cv.converted_at)]].forEach(function (x) {
      var tr = el("tr"); tr.appendChild(el("td", null, x[0])); tr.appendChild(el("td", /SHA/.test(x[0]) ? "mono" : null, x[1] == null ? "" : String(x[1]))); conv.appendChild(tr);
    });
    qMode("result");
    engine("Converted " + plural(st.rows_written, "document") + ". Nothing was uploaded.", 100, "ok");
  }
  /* the index table: documents not in force first; 15 rows, or all */
  function qTable() {
    var r = qState.res; if (!r || !r.ok) return;
    var rows = csvRows(r.csv), head = rows.shift() || [], ix = function (k) { return head.indexOf(k); }, tb = clear($("q-out"));
    var list = rows.map(function (x, i) { return { x: x, n: i + 1, inf: /^(effective|approved)$/.test(x[ix("status")]) }; });
    list.sort(function (a, b) { return (a.inf - b.inf) || (a.n - b.n); });
    var shown = qAll ? list : list.slice(0, 15);
    shown.forEach(function (o) {
      var x = o.x, tr = el("tr"); tr.appendChild(el("td", "rn", String(o.n)));
      tr.appendChild(el("td", "mono", x[ix("ref_id")] || "")); tr.appendChild(el("td", null, x[ix("title")] || "")); tr.appendChild(el("td", null, x[ix("version")] || ""));
      var s = Q_ST[x[ix("status")]] || [x[ix("status")] || "", "notrun"], tc = el("td", "stc"); tc.appendChild(el("span", "st " + s[1], s[0])); tr.appendChild(tc);
      tr.appendChild(el("td", null, x[ix("effective_from")] || "Empty")); tb.appendChild(tr);
    });
    $("q-shown").textContent = shown.length < list.length ? "Showing " + shown.length + " of " + plural(list.length, "document") + ", those not in force first. The CSV file holds all rows." :
      "Showing all " + plural(list.length, "document") + ", those not in force first.";
    $("q-more").hidden = shown.length >= list.length; $("q-more").textContent = "Show all " + list.length + " documents";
  }
  $("q-more").addEventListener("click", function () { qAll = true; qTable(); });
  $("q-back").addEventListener("click", function () { qMode("setup"); window.scrollTo(0, 0); });
  $("q-words-go").addEventListener("click", function () { qMode("setup"); setTimeout(function () { $("q-s2w").scrollIntoView({ block: "start" }); }, 0); });
  function qmsResult(m) {
    var op = qOp; qOp = null; idle();
    if (op === "detect" || m.op === "detect") {
      var r = m.result;
      if (!r.ok) { qState.found = null; qError("The export could not be read", [r.problem]); engine("The export could not be read.", 0, "err"); return; }
      qState.found = r.found; qRender(r.found); engine("Export read. Check the columns, then press Convert.", 100, "ok"); enable(true);
      return;
    }
    qShowResult(m.result);
  }
  function qBlob(t, type) { return new Blob([t], { type: type }); }
  function qCsv(e) { if (previewOff(e) || !qState.res || !qState.res.ok) return; save(qBlob(qState.res.csv, "text/csv;charset=utf-8"), "qms_index.csv"); }
  $("q-dl-csv").addEventListener("click", qCsv); $("q-dl-csv2").addEventListener("click", qCsv);
  $("q-dl-meta").addEventListener("click", function (e) { if (previewOff(e) || !qState.res || !qState.res.meta_json) return; save(qBlob(qState.res.meta_json, "application/json"), "qms_index.meta.json"); });
  $("q-dl-map").addEventListener("click", function (e) { if (previewOff(e) || !qState.res || !qState.res.profile_json) return; save(qBlob(qState.res.profile_json, "application/json"), "lusmid_qms_mapping.json"); });
  $("q-use").addEventListener("click", function (e) {
    if (previewOff(e) || !qState.res || !qState.res.ok) return;
    var enc = new TextEncoder(), r = qState.res, withMeta = !(r.meta_problems && r.meta_problems.length);
    qmsReady = { csv: enc.encode(r.csv).buffer, meta: withMeta ? enc.encode(r.meta_json).buffer : null };
    $("q-inuse-t").textContent = "In use: the QMS index made on the QMS import page (" + plural(r.stats.rows_written, "document") + (withMeta ? ", with its export record)." : ", without an export record).");
    $("q-inuse").hidden = false;
    engine("The index will be used in the next check. Choose the package to check.", 100, "ok"); go("new"); if (path) $("opt").hidden = path === "csv";
  });
  $("q-inuse-x").addEventListener("click", function (e) { e.preventDefault(); qmsReady = null; $("q-inuse").hidden = true; });

  /* ---------- review tools (lusmid.tools): one page drawn from each tool's description ---------- */
  var tSpec = null, tCur = null, tSt = {}, tPending = null, tOp = null;
  var TOOL_TITLE = { reconcile: "Data move check", audit_review: "Audit trail review", testdata: "AI test data check",
    exchange: "Partner exchange", qualify: "Qualification kit" };
  var STV = { pass: "PASS", warn: "REVIEW", fail: "FAIL", info: "INFO" };
  var STW = { pass: ["Passed", "pass"], warn: ["Review", "warn"], fail: ["Failed", "fail"], info: ["For information", "advisory"] };
  function tSpecOf(m) { return (tSpec || []).filter(function (s) { return s.module === m; })[0] || null; }
  function tState(m) { return tSt[m] || (tSt[m] = { files: {}, cols: {}, opts: {}, res: null, touched: {}, fromSample: false }); }
  function tRequest(msg) {
    return new Promise(function (res, rej) {
      if (busy || !worker || dead) { rej(new Error("The checker is busy. Wait until the status says Ready.")); return; }
      tPending = { res: res, rej: rej }; tOp = msg.op; busy = true; enable(false);
      engine(msg.op === "columns" ? "Reading " + msg.name : "Running " + (tSpecOf(msg.module) || {}).title, msg.op === "columns" ? 30 : 50, "");
      worker.postMessage(Object.assign({ type: "tool" }, msg));
    });
  }
  function toolMsg(m) {
    var pr = tPending; tPending = null; tOp = null; idle();
    if (pr) pr.res(m.result);
  }
  function toolFail(msg, detail) {
    var pr = tPending; tPending = null; tOp = null; busy = false; enable(!dead);
    engine(dead ? "The checker stopped. Reload the page." : "The review could not finish.", 0, "err");
    if (pr) pr.rej(new Error(msg + (detail && detail !== msg ? "\n" + detail : "")));
  }
  function tErr(head, text) {
    var b = clear($("t-err")); b.hidden = false; b.appendChild(el("b", null, head)); if (text) b.appendChild(el("p", null, text));
    b.scrollIntoView({ block: "nearest" });
  }
  function toolShow(m) {
    tCur = m; var sp = tSpecOf(m), title = sp ? sp.title.replace(/ aid$/i, "").replace(/ package$/i, "") : TOOL_TITLE[m] || "Review tool";
    title = TOOL_TITLE[m] || title;
    $("v-tool").dataset.title = title; $("h-tool").textContent = title;
    $("t-lead").textContent = sp ? sentence(sp.summary) : ""; $("t-help").textContent = sp ? sp.help || "" : "";
    $("t-cmd").textContent = "lusmid " + (sp ? sp.command : "") + " --help";
    $("t-err").hidden = true;
    var ready = !!sp && engineReady && !PREVIEW;
    $("t-wait").hidden = !!sp || PREVIEW; $("t-body").hidden = !sp;
    if (sp) { tInputs(sp); tOpts(sp); }
    tRender(tState(m).res);
    $("t-sample").hidden = !(ready && manifest && manifest.tool_samples && manifest.tool_samples[m]);
    tGoState();
  }
  function tGoState() {
    var sp = tSpecOf(tCur), st = tState(tCur);
    var ok = sp && engineReady && !busy && !dead && !PREVIEW && sp.inputs.every(function (i) { return !i.required || (st.files[i.id] || []).length; });
    $("t-go").disabled = !ok;
    var ra = $("t-again"); if (ra) ra.disabled = !ok;
  }
  function tInputs(sp) {
    var box = clear($("t-inputs")), st = tState(sp.module);
    sp.inputs.forEach(function (inp) {
      if (/command line only/i.test(inp.label)) return;
      var d = el("div", "t-in"); d.appendChild(el("span", null, inp.label + (inp.required || /optional/i.test(inp.label) ? "" : " (optional)")));
      var have = (st.files[inp.id] || []).length, names = have ? st.files[inp.id].map(function (f) { return f.name; }) : (PREVIEW && st.sampleNames && st.sampleNames[inp.id] || []);
      var row = el("div", "fbtn"), fn = el("span", "fn" + (names.length ? "" : " empty"), names.length ? names.join(", ") : "No file chosen");
      if (have) { fn.title = tPickedText(st.files[inp.id], st.cols[inp.id]); }
      row.appendChild(fn);
      var mk = function (txt, dir) {
        var l = el("label", "btn sa file"), f = el("input"); f.type = "file";
        if (inp.accept && !dir) f.accept = inp.accept;
        if (inp.multiple) f.multiple = true;
        if (dir) { f.setAttribute("webkitdirectory", ""); f.setAttribute("directory", ""); }
        f.disabled = PREVIEW || !engineReady; f.setAttribute("aria-label", txt + ": " + inp.label); l.appendChild(f); l.appendChild(document.createTextNode(txt));
        f.addEventListener("change", function () { tPick(sp, inp, Array.prototype.slice.call(this.files), dir); this.value = ""; });
        row.appendChild(l);
      };
      mk(names.length ? "Change" : "Choose", false);
      if (inp.multiple) mk("Folder", true);
      d.appendChild(row);
      var help = have && st.cols[inp.id] && st.cols[inp.id].ok ? tPickedText(st.files[inp.id], st.cols[inp.id]) : inp.help ? sentence(inp.help) : "";
      if (PREVIEW && names.length) help = "Sample file (made-up data).";
      if (help) d.appendChild(el("small", null, help));
      box.appendChild(d);
    });
  }
  function tPickedText(files, cols) {
    var n = files.length, size = files.reduce(function (a, f) { return a + f.bytes.byteLength; }, 0);
    return (n === 1 ? "" : plural(n, "file") + ", ") + bytes(size) +
      (cols && cols.ok ? ", " + plural(cols.rows, "row") + ", " + plural(cols.columns.length, "column") + " (column names in row " + cols.header_row + ")" : "");
  }
  function tPick(sp, inp, list, dir) {
    if (!list.length) return;
    var st = tState(sp.module);
    if (list.some(function (f) { return /\.xls$/i.test(f.name); })) { tErr("Old .xls files cannot be read", "In Excel use File, Save As, and choose Excel Workbook (.xlsx) or CSV."); return; }
    Promise.all(list.map(function (f) {
      var nm = dir && f.webkitRelativePath ? f.webkitRelativePath.split("/").slice(1).join("/") || f.name : f.name;
      return f.arrayBuffer().then(function (b) { return { name: nm, bytes: b }; });
    })).then(function (files) {
      st.files[inp.id] = files; delete st.cols[inp.id]; st.res = null; st.fromSample = false; $("t-err").hidden = true;
      return tColumns(sp, inp, st);
    }).then(function () { toolShow(sp.module); demoStrip(); }).catch(function (e) { tErr("The file could not be read", e.message); toolShow(sp.module); });
  }
  function tColumns(sp, inp, st) {
    var needs = sp.options.some(function (o) { return o.type === "columns" && o.input === inp.id; });
    var files = st.files[inp.id] || [];
    if (!needs || files.length !== 1) return Promise.resolve();
    return tRequest({ op: "columns", module: sp.module, input: inp.id, name: files[0].name, bytes: files[0].bytes.slice(0) }).then(function (r) {
      st.cols[inp.id] = r;
      if (!r.ok) { tErr("The file could not be read", r.problem); return; }
      sp.options.forEach(function (o) {
        if (o.type !== "columns" || o.input !== inp.id || st.touched[o.id]) return;
        st.opts[o.id] = r.suggested[o.id] != null ? r.suggested[o.id] : (o.multiple ? [] : "");
      });
      engine("Read " + files[0].name + ". Check the settings, then press Run the review.", 100, "ok");
    });
  }
  function tOpts(sp) {
    var box = clear($("t-opts")), st = tState(sp.module);
    $("t-optcard").hidden = !sp.options.length;
    sp.options.forEach(function (o) {
      var lab = el(o.type === "bool" ? "label" : o.type === "columns" && o.multiple ? "fieldset" : "label", o.type === "bool" ? "chk" : o.type === "columns" && o.multiple ? "t-multi" : null);
      var cur = st.opts[o.id] != null ? st.opts[o.id] : (o.default != null ? o.default : (o.multiple ? [] : ""));
      var set = function (v) { st.opts[o.id] = v; st.touched[o.id] = true; };
      var title = o.label + (o.required ? " (needed)" : "");
      if (o.type === "bool") {
        var cb = el("input"); cb.type = "checkbox"; cb.checked = !!cur; cb.disabled = PREVIEW; cb.addEventListener("change", function () { set(this.checked); });
        lab.appendChild(cb); lab.appendChild(document.createTextNode(" " + title));
      } else if (o.type === "columns" && o.multiple) {
        lab.appendChild(el("legend", null, title));
        var cols = st.cols[o.input] && st.cols[o.input].ok ? st.cols[o.input].columns : (PREVIEW && (cur || []).length ? cur : null);
        if (!cols) lab.appendChild(el("small", null, PREVIEW ? "None chosen" : "Choose the file first."));
        else {
          var wrap = el("div", "t-cbs");
          cols.forEach(function (c) {
            var l2 = el("label"), x = el("input"); x.type = "checkbox"; x.value = c; x.checked = (cur || []).indexOf(c) >= 0; x.disabled = PREVIEW;
            x.addEventListener("change", function () {
              var v = Array.prototype.filter.call(wrap.querySelectorAll("input"), function (i) { return i.checked; }).map(function (i) { return i.value; }); set(v);
            });
            l2.appendChild(x); l2.appendChild(document.createTextNode(" " + c)); wrap.appendChild(l2);
          });
          lab.appendChild(wrap);
        }
      } else {
        lab.appendChild(document.createTextNode(title));
        var ctl;
        if (o.type === "columns" || o.type === "select") {
          ctl = el("select");
          var colList = (st.cols[o.input] && st.cols[o.input].ok) ? st.cols[o.input].columns : (PREVIEW && cur ? [cur] : []);
          var optl = o.type === "select" ? o.choices : [["", "None chosen"]].concat(colList.map(function (c) { return [c, c]; }));
          optl.forEach(function (c) { var x = el("option", null, c[1]); x.value = c[0]; ctl.appendChild(x); });
          ctl.value = cur || (o.type === "select" ? (o.default || optl[0][0]) : "");
          if (o.type === "columns" && !colList.length) { ctl.disabled = true; ctl.firstChild.textContent = PREVIEW ? "None chosen" : "Choose the file first"; }
        } else {
          ctl = el("input"); ctl.type = o.type === "number" ? "number" : "text"; if (o.type === "number") ctl.step = "any";
          ctl.value = cur == null ? "" : cur; ctl.autocomplete = "off"; ctl.spellcheck = false; if (PREVIEW && !ctl.value) ctl.placeholder = "Not given";
        }
        if (PREVIEW) ctl.disabled = true;
        ctl.addEventListener("change", function () { set(this.value); });
        lab.appendChild(ctl);
      }
      if (o.help) lab.appendChild(el("small", null, sentence(o.help)));
      box.appendChild(lab);
    });
  }
  $("t-go").addEventListener("click", function () {
    var sp = tSpecOf(tCur), st = tState(tCur); if (!sp) return;
    tRun(sp, st);
  });
  function tRun(sp, st) {
    var inputs = {}, op = {};
    sp.inputs.forEach(function (i) { if ((st.files[i.id] || []).length) inputs[i.id] = st.files[i.id].map(function (f) { return { name: f.name, bytes: f.bytes.slice(0) }; }); });
    sp.options.forEach(function (o) { var v = st.opts[o.id]; if (v != null && v !== "" && !(Array.isArray(v) && !v.length)) op[o.id] = v; });
    $("t-err").hidden = true;
    return tRequest({ op: "run", module: sp.module, inputs: inputs, options: op }).then(function (r) {
      if (!r.ok) { tErr("The review could not run", r.problem); engine("The review could not run.", 0, "err"); return; }
      st.res = r; tRender(r); demoStrip(); engine("Review finished. Nothing was uploaded.", 100, "ok");
      window.scrollTo(0, 0);
    }).catch(function (e) { tErr("The review could not run", e.message); });
  }
  $("t-sample").addEventListener("click", function () {
    var sp = tSpecOf(tCur), st = tState(tCur), smp = manifest.tool_samples && manifest.tool_samples[tCur]; if (!sp || !smp) return;
    var ids = Object.keys(smp.inputs || {}), mod = tCur;
    Promise.all(ids.map(function (id) {
      return Promise.all(smp.inputs[id].map(function (f) {
        return fetch(BASE + "samples/" + mod + "/" + f).then(function (r) { if (!r.ok) throw new Error("sample " + f); return r.arrayBuffer(); })
          .then(function (b) { return { name: f, bytes: b }; });
      })).then(function (files) { st.files[id] = files; });
    })).then(function () {
      st.cols = {}; st.touched = {}; st.opts = {};
      return ids.reduce(function (pr, id) { return pr.then(function () { return tColumns(sp, sp.inputs.filter(function (i) { return i.id === id; })[0], st); }); }, Promise.resolve());
    }).then(function () {
      Object.keys(smp.options || {}).forEach(function (k) { st.opts[k] = smp.options[k]; st.touched[k] = true; });
      st.fromSample = true; toolShow(mod); return tRun(sp, st);
    }).catch(function (e) { tErr("The sample could not be run", e.message); });
  });
  function attLabel(a) { return /manifest/i.test(a.name + " " + a.label) ? "Manifest" : sentence(String(a.label || a.name).replace(/\s*\(.*\)$/, "")).replace(/\.$/, ""); }
  function tRender(r) {
    var res = $("t-res"), keys = clear($("t-keys"));
    if (!r) { res.hidden = true; $("t-verdict").hidden = true; $("t-goto").hidden = true; $("t-after").hidden = true; keys.hidden = true; $("t-body-h").textContent = "Choose the files and settings"; $("t-go-t").textContent = "Run the review"; tNumber(); return; }
    var rep = r.report, st = tState(tCur); res.hidden = false; $("t-after").hidden = false;
    // function keys
    keys.hidden = false;
    var again = fkey("Run again", "again", false, function () { var sp = tSpecOf(tCur); if (sp && !busy) tRun(sp, tState(tCur)); }); again.id = "t-again"; keys.appendChild(again);
    keys.appendChild(fkey("Report JSON", "down", false, function (e) { if (previewOff(e)) return; save(new Blob([JSON.stringify(rep, null, 2) + "\n"], { type: "application/json" }), "lusmid_" + rep.tool + "_report.json"); }));
    (rep.attachments || []).forEach(function (a) { keys.appendChild(fkey(attLabel(a), "box", false, function (e) { if (previewOff(e)) return; save(new Blob([a.text], { type: a.mime }), a.name); })); });
    keys.appendChild(fkey("Print", "print", false, printPage));
    keys.appendChild(fkey("PDF report", "file", true, tPdf));
    // verdict
    var v = clear($("t-verdict")); v.hidden = false; v.className = "t-verdict st-" + rep.verdict.status;
    v.appendChild(el("span", "tag", STV[rep.verdict.status] || rep.verdict.status)); v.appendChild(el("span", null, rep.verdict.text));
    // record details and summary
    recCells($("t-rec"), [["Record type", TOOL_TITLE[tCur] || rep.title], ["Tool version", rep.tool_version], ["Run at (UTC)", String(rep.run_at || "").replace("T", " ").replace(/:\d\d(\.\d+)?(\+00:00|Z)?$/, "")],
      ["Report format", rep.format], ["Files read", String((rep.inputs || []).length)]]);
    kpis($("t-tiles"), rep.tiles.map(function (t) { return [t.label, t.value, t.note, { pass: "ok", warn: "mid", fail: "bad" }[t.status] || ""]; }));
    // the report sections
    var secs = clear($("t-sections"));
    rep.sections.forEach(function (s) {
      var c = el("section", "sec num t-sec" + (s.status ? " st-" + s.status : "")); c.id = "ts-" + s.key;
      var h = el("div", "sec-h"); h.appendChild(el("span", "sec-n")); h.appendChild(el("h2", null, s.title));
      var rr = el("div", "sec-r"); if (s.status && STW[s.status]) rr.appendChild(el("span", "st " + STW[s.status][1], STW[s.status][0]));
      if (s.columns && s.rows.length) rr.appendChild(btn("Export to CSV", "down", "sa", function (e) { if (previewOff(e)) return; csvSave(s.columns, s.rows, "lusmid_" + rep.tool + "_" + s.key + ".csv"); }));
      h.appendChild(rr); c.appendChild(h);
      if (s.columns) {
        if (s.text) { var pp = el("p", "sec-p"); pp.appendChild(el("b", null, "Details")); pp.appendChild(el("span", null, s.text)); c.appendChild(pp); }
        if (!s.rows.length) c.appendChild(el("p", "t-text", "None."));
        else {
          var w = el("div", "grid-wrap tall"), t = el("table", "grid"), th = el("thead"), tr = el("tr");
          s.columns.forEach(function (x) { var hh = el("th", null, x); hh.scope = "col"; tr.appendChild(hh); }); th.appendChild(tr); t.appendChild(th);
          var tb = el("tbody"); s.rows.slice(0, 300).forEach(function (row) { var r2 = el("tr"); row.forEach(function (x) { r2.appendChild(el("td", /^[0-9a-f]{40,}$/.test(String(x)) ? "mono" : null, x)); }); tb.appendChild(r2); });
          t.appendChild(tb); w.appendChild(t); c.appendChild(w);
          if (s.rows_total > Math.min(300, s.rows.length)) c.appendChild(el("div", "sec-foot", "Showing " + Math.min(300, s.rows.length) + " of " + s.rows_total + " rows. The PDF report and the CSV file hold " + (s.rows_total > s.rows.length ? "the first " + s.rows.length : "all") + "."));
        }
      } else if (s.text) c.appendChild(el("p", "t-text", s.text));
      if (s.items && s.items.length) { var ul = el("ul", "t-items"); s.items.forEach(function (i) { ul.appendChild(el("li", null, i)); }); c.appendChild(ul); }
      secs.appendChild(c);
    });
    // after the settings: files, remarks, sign-off
    var ft = clear($("t-files"));
    (rep.inputs || []).forEach(function (i) { var r3 = el("tr"); r3.appendChild(el("td", null, i.name)); r3.appendChild(el("td", null, num(i.size))); r3.appendChild(el("td", "mono", i.sha256)); ft.appendChild(r3); });
    if (!(rep.inputs || []).length) { var r4 = el("tr"), td4 = el("td", "none", "No files were read."); td4.colSpan = 3; r4.appendChild(td4); ft.appendChild(r4); }
    var nl = clear($("t-notes")); (rep.notes || []).forEach(function (n) { nl.appendChild(el("li", null, n)); });
    $("t-s-notes").hidden = !(rep.notes || []).length;
    $("t-disc").textContent = rep.disclaimer || "";
    $("t-body-h").textContent = "Files and settings used"; $("t-go-t").textContent = "Run the review again";
    tNumber(); tGoState();
  }
  /* number the visible sections of a review tool page from 1, and build the Go to section bar */
  function tNumber() {
    var list = [$("t-s-rec"), $("t-s-sum")].concat(Array.prototype.slice.call($("t-sections").children)).concat([$("t-body"), $("t-s-files"), $("t-s-notes"), $("t-s-sign")]);
    var go_ = clear($("t-goto")), n = 0, hasRes = !$("t-res").hidden, g = el("div", "goto-g");
    go_.appendChild(el("b", null, "Go to section")); go_.appendChild(g);
    list.forEach(function (s) {
      if (!s || s.hidden || (s.closest("#t-res") && !hasRes) || (s.closest("#t-after") && !hasRes)) return;
      n++; s.querySelector(".sec-n").textContent = String(n);
      var a = el("a"); a.href = "#" + s.id; a.appendChild(el("span", null, String(n))); a.appendChild(el("em", null, s.querySelector("h2").textContent)); g.appendChild(a);
    });
    $("t-goto").hidden = !hasRes;
  }
  /* the tool's printable report (made by Python), with the reviewer's entries filled into its sign-off box */
  function tPdf(e) {
    if (previewOff(e, true)) return;
    var r = tState(tCur).res; if (!r) return;
    var v = signVals("ts"), doc = new DOMParser().parseFromString(r.html, "text/html");
    var put = function (k, t) { Array.prototype.forEach.call(doc.querySelectorAll("[data-f='" + k + "']"), function (c) { c.textContent = t; }); };
    put("by", v.by); put("role", v.role); put("date", v.date); put("rem", v.rem);
    Array.prototype.forEach.call(doc.querySelectorAll("[data-d]"), function (d) { d.textContent = (d.getAttribute("data-d") === v.dec ? "\u2612 " : "\u2610 ") + d.getAttribute("data-d"); });
    var out = "<!DOCTYPE html>" + doc.documentElement.outerHTML;
    if (PREVIEW) { openForPrint(out); return; }
    tPrint(out);
  }
  /* print the tool report from an A4-sized frame kept off screen (a zero-size frame prints blank in some browsers) */
  function tPrint(html) {
    var old = $("t-print-frame"); if (old) old.remove();
    var f = document.createElement("iframe"); f.id = "t-print-frame"; f.setAttribute("aria-hidden", "true"); f.tabIndex = -1; f.title = "Report for printing";
    f.style.cssText = "position:fixed;left:-10000px;top:0;width:794px;height:1123px;border:0;visibility:hidden";
    f.onload = function () {
      setTimeout(function () {
        try { f.contentWindow.focus(); f.contentWindow.print(); engine("The print window shows the report. Choose Save as PDF.", null, "ok"); }
        catch (x) { engine("Printing is not available here. Use Report JSON.", null, "err"); }
      }, 150);
    };
    f.srcdoc = html; document.body.appendChild(f);
  }

  /* ---------- results ---------- */
  function clearCounts() { ["c-find", "c-reg", "c-ev", "c-draft"].forEach(function (id) { $(id).textContent = ""; $(id).className = "cnt"; }); }
  function showResult(res, zip) {
    if (res.error === "no_descriptor") {
      errPanel("Not a LUSMID package", "There is no datapackage.json at the top of what you chose. Choose the package folder itself, or choose \u201cAn Excel or CSV file\u201d in step 1 to make a draft.\n\nFiles found: " + (res.files || []).join(", "));
      return;
    }
    if (res.error === "no_data_files") { fail("NODATA"); return; }
    var rep = res.report;
    lastRep = rep; lastGate = res.gate || rep.use_gate; lastRes = res; lastIsDraft = !!zip;
    isDemo = runKind === "demo" || runKind === "example";
    lastRaw = res.raw || JSON.stringify(rep, function (k, v) { return k === "_group" ? undefined : v; }, 2);
    lastZip = zip || null; lastZipName = res.zip_name || "lusmid-draft.zip";
    lastFiles = sentFiles || []; sentFiles = null; lastRawHash = "";
    sha256(new TextEncoder().encode(lastRaw)).then(function (h) {
      if (lastRep !== rep) return; lastRawHash = h;
      Array.prototype.forEach.call(document.querySelectorAll("dd.rid"), function (d) { d.textContent = ridText(); d.title = h; });
    });
    openRows = {};
    $("dash-wait").hidden = true; $("dash-err").hidden = true; $("dash").hidden = false;
    $("d-act").hidden = false; $("a-zip").hidden = !zip;
    var checks = rep.checks || [], k = counts(checks), nf = k.fail + k.warn + k.open;
    draftItems = zip ? makeDraftItems(rep, res.notes || []) : [];
    plainAnswer(rep, lastGate, !!zip);
    renderDash(rep, lastGate, k, zip);
    renderFindings(rep);
    renderRegister(rep, k);
    renderGate(rep, lastGate, !!zip);
    renderEvidence(rep);
    renderDraft();
    renderNotes(rep);
    $("c-find").textContent = nf || ""; $("c-find").className = "cnt" + (k.fail ? " bad" : "");
    $("c-reg").textContent = checks.length; $("c-ev").textContent = (rep.pointers || []).length || "";
    $("c-draft").textContent = zip ? draftItems.length : "";
    navState(); if (runKind !== "demo") { step(4); freshForm = true; }
    // the automatic example must not pull the user away from another page
    if (runKind !== "demo" || curView === "dashboard") { go("dashboard"); setTimeout(function () { $("h-dashboard").focus({ preventScroll: true }); }, 0); }
    show(curView, false);
  }

  function gateWord(gs) { return gs === "no_block_found" ? "No block" : gs === "no_ai_use_declared" ? "Not cleared" : "Closed"; }
  function renderDash(rep, gate, k, zip) {
    var pk = p(rep), checks = rep.checks || [];
    checkRec($("d-rec"), true);
    var claimed = rep.level_claimed == null ? null : String(rep.level_claimed), conf = rep.level_confirmed ? String(rep.level_confirmed) : null;
    var met = conf && claimed && conf === claimed;
    var gs = gate && gate.status, gword = gateWord(gs), nr = (gate && gate.reasons || []).length;
    var ps = rep.pointers || [], rs = ps.filter(function (x) { return x.status === "resolved"; }).length;
    // "Passed" means one thing on every screen, in the CSV, in the PDF and in the command line: the check ran and found nothing wrong.
    var passed = k.pass, nf = k.fail + k.warn + k.open, noted = (k.advisory ? ". " + k.advisory + " for information" : "") + (k["n/a-justified"] ? (k.advisory ? ", " : ". ") + k["n/a-justified"] + " not applicable" : "");

    // 2. result and required actions
    var ab = clear($("d-answer")), pl = lastPlain, rb = el("div", "res-box " + pl.cls);
    rb.appendChild(el("p", "h", pl.head)); rb.appendChild(el("p", "s", pl.say)); ab.appendChild(rb);
    ab.appendChild(el("p", "sub-band", "Required actions"));
    var ol = el("ol", "acts");
    pl.todo.forEach(function (a, i) {
      var li = el("li"); li.appendChild(el("span", "n", String(i + 1)));
      var tx = el("div"); tx.appendChild(el("b", null, a.t)); if (a.d) tx.appendChild(el("span", "d", a.d)); li.appendChild(tx);
      if (a.act) li.appendChild(btn(a.act[0], a.act[1], a.main ? "pri sa" : "sa", a.act[2]));
      ol.appendChild(li);
    });
    ab.appendChild(ol);

    // 3. level reached
    var cb = clear($("d-checks")), lv = el("ul", "lvls");
    LEVELS.forEach(function (L) {
      var cs = checks.filter(function (c) { return levelOf(c) === L; }); if (!cs.length) return;
      var kk = counts(cs), li = el("li"), nm = el("div", "nm", "Level " + L); nm.appendChild(el("span", null, LEVEL_SUB[L])); li.appendChild(nm);
      li.appendChild(sbar([["passed", kk.pass, "pass"], ["for information", kk.advisory, "info"], ["not applicable", kk["n/a-justified"], "na"], ["warnings", kk.warn, "warn"], ["failed", kk.fail, "fail"], ["waiting", kk.open, "open"], ["not run", kk["not-run"], "nr"]], "Level " + L));
      li.appendChild(el("span", "ct", kk.pass + " / " + cs.length));
      li.appendChild(conf && RANK[L] <= RANK[conf] ? el("span", "st pass", "Met") : kk.inScope ? el("span", "st warn", "Not met") : el("span", "st notrun", "Not claimed"));
      lv.appendChild(li);
    });
    cb.appendChild(lv);
    if (k.advisory || k["n/a-justified"]) cb.appendChild(el("p", "lv-note", "A level can be met when some of its checks are for information or do not apply."));

    // 4. summary of results
    kpis($("d-kpis"), [
      ["Level confirmed", conf ? "Level " + conf : "None", claimed ? "Level " + claimed + " claimed, " + (met ? "met" : "not met") : "No level claimed", met ? "ok" : conf ? "mid" : "bad"],
      ["AI use gate", gword, gs === "no_block_found" ? "No blocking rule. Not an approval." : gs === "no_ai_use_declared" ? "No AI use declared" : plural(nr, "reason") + " to solve", gs === "no_block_found" ? "ok" : gs === "no_ai_use_declared" ? "mid" : "bad"],
      ["Checks passed", passed + " / " + k.inScope, "In scope" + noted, k.fail ? "bad" : k.warn || k.open ? "mid" : "ok"],
      ["Need attention", String(nf), k.fail + " failed, " + plural(k.warn, "warning") + ", " + k.open + " waiting", k.fail ? "bad" : nf ? "mid" : "ok"],
      ["Evidence resolved", ps.length ? rs + " / " + ps.length : "None", ps.length ? "Found in the QMS index" : "No evidence pointers", !ps.length ? "none" : rs === ps.length ? "ok" : "mid"]]);

    // 5. level x status matrix
    $("d-mx-note").textContent = checks.length + " in LUSMID, " + k.inScope + " in scope";
    $("d-mx-p").textContent = "Splits the " + checks.length + " checks by level and status. Select a number to open those checks.";
    var mb = clear($("d-matrix")), bar = el("div", "mx-bar");
    bar.appendChild(sbar([["passed", k.pass, "pass"], ["for information", k.advisory, "info"], ["not applicable", k["n/a-justified"], "na"], ["warnings", k.warn, "warn"], ["failed", k.fail, "fail"], ["waiting", k.open, "open"], ["not run", k["not-run"], "nr"]], "All checks"));
    mb.appendChild(bar);
    var COLS = [["pass", "Passed", "c-pass"], ["advisory", "For information", "c-info"], ["n/a-justified", "Not applicable", "c-na"], ["warn", "Warning", "c-warn"],
      ["fail", "Failed", "c-fail"], ["open", "Waiting for input", "c-open"], ["not-run", "Not run", "c-nr"]];
    var t = el("table", "mx"), th = el("thead"), hr = el("tr"), h0 = el("th", null, "Level"); h0.scope = "col"; hr.appendChild(h0);
    COLS.forEach(function (c) { var h = el("th", c[2], c[1]); h.scope = "col"; hr.appendChild(h); }); th.appendChild(hr); t.appendChild(th);
    var tb = el("tbody");
    LEVELS.forEach(function (L) {
      var cs = checks.filter(function (c) { return levelOf(c) === L; }); if (!cs.length) return;
      var kk = counts(cs), tr = el("tr"), rh = el("th", null, "Level " + L); rh.scope = "row"; rh.appendChild(el("span", null, LEVEL_SUB[L])); tr.appendChild(rh);
      COLS.forEach(function (c) {
        var n = kk[c[0]] || 0, td = el("td", c[2] + (n && (c[0] === "warn" || c[0] === "open") ? " hot" : n && c[0] === "fail" ? " blk" : ""));
        td.appendChild(el("span", "lbl", c[1]));
        if (n) { var a = el("a", null, String(n)); a.href = "#/register"; a.setAttribute("aria-label", n + " " + c[1].toLowerCase() + ", Level " + L);
          a.addEventListener("click", function (e) { e.preventDefault(); openRegister(c[0], L, ""); }); td.appendChild(a); }
        else td.appendChild(el("span", null, "\u2013"));
        tr.appendChild(td);
      });
      tb.appendChild(tr);
    });
    t.appendChild(tb); var mw = el("div", "mx-wrap"); mw.appendChild(t); mb.appendChild(mw);

    // 6. findings, 7. gate, 8. evidence
    var fb = clear($("d-find")), items = findingItems(rep), m1 = el("div", "mini");
    if (items.length) {
      var x = items[0], top = el("div", "top"); top.appendChild(chip(x[0])); top.appendChild(el("code", null, x[1].id)); top.appendChild(el("span", "tip", "Level " + levelOf(x[1]))); m1.appendChild(top);
      m1.appendChild(el("p", null, shortReq(x[1], x[0])));
      if (items.length > 1) m1.appendChild(el("p", null, "and " + plural(items.length - 1, "more finding") + "."));
    } else { var t0 = el("div", "top"); t0.appendChild(el("span", "st pass", "Passed")); m1.appendChild(t0); m1.appendChild(el("p", null, "Nothing failed, there are no warnings, and every check in scope ran.")); }
    fb.appendChild(m1);
    var gb = clear($("d-gate")), m2 = el("div", "mini"), band = el("div", "gate-band" + (gs === "no_block_found" ? " ok" : ""));
    band.appendChild(el("span", "tag", gword)); band.appendChild(el("span", null, gs === "no_block_found" ? "No blocking rule found" : gs === "no_ai_use_declared" ? "No AI use declared" : "Do not connect AI yet")); m2.appendChild(band);
    var g1 = gate && (gate.reasons || [])[0];
    m2.appendChild(el("p", null, g1 ? (g1.gate === "UG-9" ? "The package was not compared with a fingerprint kept in your quality system." : firstSentence(hint(g1.message))) + (nr > 1 ? " And " + plural(nr - 1, "more reason") + "." : "") :
      gs === "no_block_found" ? "This is not an approval. Read the warnings and follow your own approval process." : "A package without a declared AI use cannot be cleared."));
    m2.style.display = "grid"; m2.style.gap = "10px"; gb.appendChild(m2);
    var eb = clear($("d-ev")), m3 = el("div", "mini"); $("d-ev-open").hidden = !ps.length;
    if (!ps.length) m3.appendChild(el("p", null, "This package has no evidence pointers to a quality system."));
    else {
      var bad = ps.filter(function (y) { return y.status === "mismatch" || y.status === "unresolved"; }).length, rest = ps.length - rs - bad;
      var d = el("div", "donut"), ring = el("div", "ring"), a1 = 360 * rs / ps.length, a2 = a1 + 360 * bad / ps.length;
      ring.style.background = "conic-gradient(var(--g) 0 " + a1 + "deg, var(--ink) " + a1 + "deg " + a2 + "deg, var(--na) " + a2 + "deg 360deg)";
      ring.setAttribute("role", "img"); ring.setAttribute("aria-label", rs + " resolved, " + bad + " not found or different, " + rest + " not looked up");
      ring.appendChild(el("b", null, String(ps.length))); d.appendChild(ring);
      var dl = el("dl"); [["Resolved", rs], ["Not found or differs", bad], ["Not looked up", rest]].forEach(function (z) { dl.appendChild(el("dt", null, z[0])); dl.appendChild(el("dd", null, String(z[1]))); });
      d.appendChild(dl); m3.appendChild(d);
    }
    eb.appendChild(m3);
  }
  function firstSentence(s) { s = sentence(s); var m = s.match(/^(.{20,}?[.;])\s/); return m ? m[1].replace(/;$/, ".") : s; }
  function shortReq(c, st) {
    if (st === "open" && /verify-release|release-verification/.test(c.reason || "")) return "The release record must point to a package release in your QMS and be bound to the package fingerprint.";
    var f = (c.findings || [])[0];
    return f ? firstSentence(hint(f.message)) : firstSentence(c.title);
  }

  /* ---------- findings: finding records ---------- */
  function findingItems(rep) {
    var items = [];
    ["fail", "warn"].forEach(function (st) {
      (rep.checks || []).filter(function (c) { return c.status === st && c._group === "in_scope"; }).forEach(function (c) { items.push([st, c]); });
    });
    (rep.checks || []).filter(isOpen).forEach(function (c) { items.push(["open", c]); });
    return items;
  }
  function refsOf(c) {
    var t = [c.title, c.reason].concat((c.findings || []).map(function (f) { return f.message; })).join(" "), m = t.match(/R\d+-\d+[a-z]?/g) || [], seen = {};
    return m.filter(function (x) { if (seen[x]) return false; seen[x] = 1; return true; }).slice(0, 6).join(", ");
  }
  function filesOf(c) {
    var seen = {}, out = [];
    (c.findings || []).forEach(function (f) { var w = String(f.where || "").split(/[#\s]/)[0]; if (w && !seen[w] && out.length < 3) { seen[w] = 1; out.push(w); } });
    if (!out.length) { var m = String(c.title).match(/[\w.\/-]+\.(json|jsonld|csv|md|yaml|parquet)\b/); if (m) out.push(m[0]); }
    return out.join(", ");
  }
  function isRelease(c) { return /verify-release|release-verification/.test(c.reason || ""); }
  function fObs(c, st) {
    if (st === "open") return isRelease(c) ? "The check has not run. The package is not released for GMP use yet." : "The check has not run: " + hint(c.reason || "more information is needed") + ".";
    var fs = c.findings && c.findings.length ? c.findings : [{ message: c.reason || "See the check in the register." }];
    if (st === "fail") fs = fs.filter(function (f) { return !f.severity || f.severity === "E"; }).concat(fs.filter(function (f) { return f.severity && f.severity !== "E"; }));
    return fs.map(function (f) { return (f.where ? f.where + ": " : "") + hint(f.message); });
  }
  function fEffect(c, st) {
    var L = levelOf(c);
    return st === "fail" ? "Level " + L + " cannot be confirmed until this is fixed." : st === "warn" ? "Allowed, but a reviewer should look at it. In strict mode it counts as a failure." :
      isRelease(c) ? "The package release cannot be confirmed." : "Level " + L + " cannot be confirmed until this check can run.";
  }
  function fAction(c, st) {
    return st === "fail" ? "Fix the item named under File in the package folder, then check the package again." :
      st === "warn" ? "Ask a reviewer to read the observation and decide. Record the decision in Review and sign-off." :
      isRelease(c) ? "After QA release, add the release record. Then run the release check with the LUSMID command-line tool." :
      /qms-index|QMS index/i.test(c.reason || "") ? "Add the QMS index under Additional QA information, then check again." : "Give the missing information under Additional QA information, then check again.";
  }
  function frec(st, c, full) {
    var d = el("div", "frec"), h = el("div", "frec-h"); h.appendChild(el("code", null, c.id)); h.appendChild(chip(st)); d.appendChild(h);
    var t = el("table", "kv"), tb = el("tbody"); t.appendChild(tb);
    var row = function (k, v, mono) {
      var tr = el("tr"), th = el("th", null, k); th.scope = "row"; tr.appendChild(th); var td = el("td", mono ? "mono" : null);
      if (Array.isArray(v)) v.slice(0, 30).forEach(function (x) { td.appendChild(el("div", null, x)); }); else td.textContent = v || "\u2013";
      if (Array.isArray(v) && v.length > 30) td.appendChild(el("div", null, (v.length - 30) + " more in the register and in the PDF report."));
      tr.appendChild(td); tb.appendChild(tr);
    };
    row("Requirement", c.title); row("LUSMID reference", refsOf(c)); row("Level", LEVEL_NAME[levelOf(c)]); row("File", filesOf(c), true);
    row("Observation", fObs(c, st));
    if (full) { row("Effect", fEffect(c, st)); row("Action required", fAction(c, st)); }
    d.appendChild(t);
    if (full) {
      var a = el("div", "frec-a");
      if (!(st === "open" && isRelease(c))) a.appendChild(btn("Check again", "again", "pri sa", checkAgain));
      var o = btn("Open in register", "arrow", "sa f-open", function () { openRows = {}; openRows[c.id] = true; openRegister("all", "", c.id); });
      a.appendChild(o); d.appendChild(a);
    }
    return d;
  }
  var fFilter = "all";
  function renderFindings(rep) {
    checkRec($("f-rec"), false);
    var items = findingItems(rep), seg = clear($("f-seg"));
    var defs = [["all", "All"], ["fail", "Failed"], ["warn", "Warnings"], ["open", "Waiting"]];
    fFilter = "all";
    defs.forEach(function (d) {
      var n = d[0] === "all" ? items.length : items.filter(function (x) { return x[0] === d[0]; }).length;
      var b = el("button", null, d[1] + " " + n); b.type = "button"; b.dataset.f = d[0]; b.setAttribute("aria-pressed", String(d[0] === fFilter));
      b.addEventListener("click", function () { fFilter = d[0]; Array.prototype.forEach.call(seg.children, function (x) { x.setAttribute("aria-pressed", String(x.dataset.f === fFilter)); }); fill(); });
      seg.appendChild(b);
    });
    function fill() {
      var box = clear($("r-fix")), sel = items.filter(function (x) { return fFilter === "all" || x[0] === fFilter; });
      sel.forEach(function (x) { box.appendChild(frec(x[0], x[1], true)); });
      if (!sel.length) box.appendChild(el("p", "empty-p", items.length ? "Nothing in this group." : "Nothing failed, there are no warnings, and every check in scope ran."));
    }
    fill();
    var ob = clear($("f-obs")), adv = (rep.checks || []).filter(function (c) { return c.status === "advisory" && c._group === "in_scope"; });
    adv.forEach(function (c) { ob.appendChild(frec("advisory", c, false)); });
    if (!adv.length) ob.appendChild(el("p", "empty-p", "No observations for information."));
  }
  $("f-csv").addEventListener("click", function (e) {
    if (previewOff(e) || !lastRep) return;
    var rows = findingItems(lastRep).map(function (x) { var c = x[1], o = fObs(c, x[0]); return [STATUS[x[0]][0], c.id, c.title, refsOf(c), LEVEL_NAME[levelOf(c)], filesOf(c), Array.isArray(o) ? o.join(" | ") : o, fEffect(c, x[0]), fAction(c, x[0])]; });
    (lastRep.checks || []).filter(function (c) { return c.status === "advisory" && c._group === "in_scope"; }).forEach(function (c) { rows.push(["For information", c.id, c.title, refsOf(c), LEVEL_NAME[levelOf(c)], filesOf(c), fObs(c, "advisory").join(" | "), "", ""]); });
    csvSave(["Status", "ID", "Requirement", "LUSMID reference", "Level", "File", "Observation", "Effect", "Action required"], rows, "lusmid_findings_" + pkgSlug() + ".csv");
  });
  $("f-again").addEventListener("click", checkAgain);

  /* ---------- checks register ---------- */
  var page = 0, PER = 25, openRows = {}, printing = false;
  var REG_ST = [["problems", "Needs attention"], ["all", "All statuses"], ["fail", "Failed"], ["warn", "Warning"], ["open", "Waiting for input"], ["advisory", "For information"],
    ["pass", "Passed"], ["n/a-justified", "Not applicable"], ["not-run", "Not run"]];
  function renderRegister(rep, k) {
    checkRec($("r-rec"), false);
    var n = (rep.checks || []).length;
    $("r-lead").textContent = "All " + n + " LUSMID checks for this package.";
    var cells = [["Passed", String(k.pass), "No action", "ok"], ["Failed", String(k.fail), "Must be fixed", k.fail ? "bad" : "none"]];
    if (k.warn) cells.push(["Warning", String(k.warn), "Reviewer to look at", "mid"]);
    if (k.advisory) cells.push(["For information", String(k.advisory), "Reviewer to read", ""]);
    if (k["n/a-justified"]) cells.push(["Not applicable", String(k["n/a-justified"]), "Reason given", ""]);
    if (k.open) cells.push(["Waiting for input", String(k.open), "Needs more information", "mid"]);
    if (k["not-run"]) cells.push(["Not run", String(k["not-run"]), "Out of scope or not claimed", "none"]);
    kpis($("r-tiles"), cells);
    var s = clear($("r-st")), nf = k.fail + k.warn + k.open;
    REG_ST.forEach(function (d) {
      var c = d[0] === "problems" ? nf : d[0] === "all" ? n : (k[d[0]] || 0);
      var o = el("option", null, d[1] + " (" + c + ")"); o.value = d[0]; s.appendChild(o);
    });
    s.value = "all"; $("r-lv").value = ""; $("r-q").value = ""; page = 0;
    list();
  }
  function openRegister(st, lv, q) { $("r-st").value = st || "all"; $("r-lv").value = lv || ""; $("r-q").value = q || ""; page = 0; list(); go("register"); }
  ["r-st", "r-lv"].forEach(function (id) { $(id).addEventListener("change", function () { page = 0; list(); }); });
  $("r-q").addEventListener("input", function () { page = 0; list(); });
  $("r-clear").addEventListener("click", function () { $("r-st").value = "all"; $("r-lv").value = ""; $("r-q").value = ""; openRows = {}; page = 0; list(); });
  function regRows() {
    var st = $("r-st").value, lv = $("r-lv").value, q = $("r-q").value.trim().toLowerCase();
    var o = { fail: 0, warn: 1, open: 2, advisory: 3, pass: 4, "n/a-justified": 5, "not-run": 6 };
    var rows = (lastRep.checks || []).filter(function (c) {
      var k = stKey(c);
      if (st === "problems" && ["fail", "warn", "open"].indexOf(k) < 0) return false;
      if (["problems", "all"].indexOf(st) < 0 && k !== st) return false;
      if (lv && levelOf(c) !== lv) return false;
      if (q && JSON.stringify(c).toLowerCase().indexOf(q) < 0) return false;
      return true;
    });
    // "All statuses" keeps the register order (level, then ID); a status filter puts the worst first
    return rows.sort(function (a, b) { return (st === "all" ? 0 : (o[stKey(a)] - o[stKey(b)])) || (RANK[levelOf(a)] - RANK[levelOf(b)]) || a.id.localeCompare(b.id); });
  }
  /* Export CSV: the rows the register shows, safe to open in Excel (no formulas run) */
  $("r-csv").addEventListener("click", function (e) {
    if (previewOff(e) || !lastRep) return;
    var rows = regRows().map(function (c, i) {
      var fs = (c.findings || []).map(function (f) { return (f.severity ? f.severity + " " : "") + (f.where ? f.where + ": " : "") + (f.message || ""); }).join(" | ");
      return [i + 1, c.id, (STATUS[stKey(c)] || [c.status])[0], c.title, levelOf(c), c._group === "in_scope" ? "In scope" : GROUP_NOTE[c._group] || c._group || "", fs || c.reason || ""];
    });
    csvSave(["Row", "ID", "Status", "Check", "Level", "Scope", "Findings"], rows, "lusmid_checks_" + pkgSlug() + ".csv");
  });
  function list() {
    if (!lastRep) return;
    var tb = clear($("r-all")), rows = regRows();
    var n = rows.length, pages = Math.max(1, Math.ceil(n / PER));
    if (page >= pages) page = pages - 1;
    var from = printing ? 0 : page * PER, to = printing ? n : Math.min(n, from + PER);
    rows.slice(from, to).forEach(function (c, i) { var op = printing || !!openRows[c.id]; tb.appendChild(trow(c, op, from + i + 1)); if (op) tb.appendChild(detail(c)); });
    if (!n) { var tr = el("tr"), td = el("td", "none", "No checks match."); td.colSpan = 6; tr.appendChild(td); tb.appendChild(tr); }
    $("r-count").textContent = n ? (from + 1) + " to " + to + " of " + plural(n, "check") : "No checks match";
    var pg = clear($("r-pages"));
    if (pages > 1 && !printing) {
      var mk = function (label, toP, dis) { var b = btn(label, null, "sa", function () { page = toP; list(); $("r-all").closest(".sec").scrollIntoView({ block: "start" }); }); b.disabled = !!dis; pg.appendChild(b); };
      mk("Previous", page - 1, page === 0);
      pg.appendChild(el("span", "pg", "Page " + (page + 1) + " of " + pages));
      mk("Next", page + 1, page === pages - 1);
    }
  }
  function trow(c, op, rn) {
    var tr = el("tr", "gr" + (op ? " open" : ""));
    tr.appendChild(el("td", "rn", String(rn)));
    var td = el("td", "id"), b = el("button", null, c.id); b.type = "button"; b.setAttribute("aria-expanded", String(op));
    b.setAttribute("aria-label", c.id + ", " + (op ? "hide" : "show") + " details"); td.appendChild(b); tr.appendChild(td);
    var t2 = el("td", "stc"); t2.appendChild(chip(stKey(c))); tr.appendChild(t2);
    tr.appendChild(el("td", "ttl", c.title));
    tr.appendChild(el("td", "lv", levelOf(c)));
    tr.appendChild(el("td", null, c.findings && c.findings.length ? String(c.findings.length) : (GROUP_NOTE[c._group] || "")));
    var tog = function () { openRows[c.id] = !openRows[c.id]; list(); var nb = document.querySelector('#r-all button[aria-label^="' + c.id + ',"]'); if (nb) nb.focus(); };
    b.addEventListener("click", function (e) { e.stopPropagation(); tog(); });
    tr.addEventListener("click", tog);
    return tr;
  }
  function detail(c) {
    var tr = el("tr", "det"), td = el("td"); td.colSpan = 6;
    var b = el("div", "body");
    if (c.reason) b.appendChild(el("p", null, "Reason: " + hint(c.reason)));
    if (c.findings && c.findings.length) {
      var ul = el("ul");
      c.findings.forEach(function (f) {
        var li = el("li"); li.appendChild(el("b", null, f.severity || ""));
        if (f.where) { li.appendChild(el("em", null, f.where)); li.appendChild(document.createTextNode(" ")); }
        li.appendChild(document.createTextNode(f.message)); ul.appendChild(li);
      });
      b.appendChild(ul);
      b.appendChild(el("p", null, "Severity: E = error, W = warning, A = for information."));
    }
    if (!b.children.length) b.appendChild(el("p", null, c.status === "pass" ? "Passed with no findings." : "No further detail."));
    td.appendChild(b); tr.appendChild(td);
    return tr;
  }

  /* ---------- AI use gate page ---------- */
  var GATE_TODO = { "UG-9": "Add the recorded fingerprint, or a QMS index that holds the release record of this package. Then check again." };
  function splitReason(m) {
    var s = hint(m), i = s.search(/\. Give |; give /);
    return i > 0 ? sentence(s.slice(0, i) + (s.match(/\((R\d+-\d+[a-z]?)\)\s*$/) ? " (" + s.match(/\((R\d+-\d+[a-z]?)\)\s*$/)[1] + ")" : "")) : sentence(s);
  }
  function tableOf(heads, rows, cls) {
    var w = el("div", "grid-wrap"), t = el("table", "grid" + (cls ? " " + cls : "")), th = el("thead"), hr = el("tr");
    heads.forEach(function (h) { var x = el("th", null, h); x.scope = "col"; hr.appendChild(x); }); th.appendChild(hr); t.appendChild(th);
    var tb = el("tbody"); rows.forEach(function (r) { var tr = el("tr"); r.forEach(function (v) { var td = el("td"); if (v && v.nodeType) td.appendChild(v); else td.textContent = v == null ? "" : v; tr.appendChild(td); }); tb.appendChild(tr); });
    t.appendChild(tb); w.appendChild(t); return w;
  }
  function renderGate(rep, g, isDraft) {
    var gs = g && g.status, reasons = g && g.reasons || [], warns = g && g.warnings || [], ug9 = reasons.some(function (r) { return r.gate === "UG-9"; });
    var band = clear($("g-band")); band.className = "gate-big" + (gs === "no_block_found" ? " ok" : "");
    band.appendChild(el("span", "tag", gateWord(gs)));
    var tx = el("div"); tx.appendChild(el("b", null, gs === "no_block_found" ? "No blocking rule was found" : gs === "no_ai_use_declared" ? "The package does not declare any AI use" : "Do not connect AI to this data yet"));
    tx.appendChild(el("span", "s", gs === "no_block_found" ? "This is not an approval. Read the warnings and follow your company's own approval process." :
      gs === "no_ai_use_declared" ? (isDraft ? "A fresh draft never declares an AI use, so the gate shows Not cleared. This is expected." : "Nothing can be cleared until the package declares its AI use.") :
      "Solve every reason below first, then check the package again.")); band.appendChild(tx);
    $("g-fp").hidden = !ug9 || isDraft;
    checkRec($("g-rec"), false);
    var rb = clear($("g-reasons"));
    $("g-reasons-h").textContent = gs === "do_not_use" || reasons.length ? "Reasons for closure" : "Reasons";
    if (reasons.length) rb.appendChild(tableOf(["Rule", "What is missing", "What to do"], reasons.map(function (r) {
      var c = el("code", null, r.gate || "\u2013"); return [c, splitReason(r.message), GATE_TODO[r.gate] || "Solve what the rule names, then check the package again. The rule text is in the LUSMID standard."];
    })));
    else rb.appendChild(el("p", "empty-p", gs === "no_ai_use_declared" ? "No AI use is declared, so there is nothing to clear." : "No rule blocks AI use."));
    // conditions the gate looked at, read from its reasons and warnings
    var rows = [], other = reasons.filter(function (r) { return r.gate !== "UG-9"; });
    var cell = function (cls, w) { return el("span", "st " + cls, w); };
    rows.push(["AI use declared in the package", gs === "no_ai_use_declared" ? cell("notrun", "Not declared") : other.length ? cell("fail", "Blocked") : cell("pass", "No block found"),
      gs === "no_ai_use_declared" ? "The package does not declare an AI use." : other.length ? plural(other.length, "rule") + " in what the package declares block AI use. See section 2." : "No blocking rule was found in what the package declares."]);
    if (ug9) rows.push(["Fingerprint compared with your quality system", cell("fail", "Not shown"), "Blocks AI use until it is compared (R6-62)."]);
    else if (lastOpts && lastOpts.expectHash) rows.push(["Fingerprint compared with your quality system", cell("pass", "Compared"), "The recorded fingerprint was compared with the files."]);
    var rel = warns.filter(function (w) { return /R6-14|released/i.test(w); }), ow = warns.filter(function (w) { return rel.indexOf(w) < 0; });
    if (rel.length) rows.push(["QA release verified", cell("warn", "Warning"), "The package is not shown to be released. No GMP use before then (R6-14)."]);
    ow.forEach(function (w) { rows.push(["Gate warning", cell("warn", "Warning"), sentence(hint(w))]); });
    clear($("g-cond")).appendChild(tableOf(["Condition", "Result", "Remark"], rows));
    var fb = clear($("g-fpb")), h = p(rep).canonical_hash;
    if (h) {
      fb.appendChild(el("p", null, "Record this code in your quality system when the package is released, from the release run."));
      var fp = el("div", "fp"); fp.style.marginTop = "12px"; fp.appendChild(el("code", null, h));
      var b = btn("Copy", null, "", null);
      b.addEventListener("click", function () { var ok = function () { b.lastChild.textContent = "Copied"; }, no = function () { b.lastChild.textContent = "Select and copy the code"; };
        if (navigator.clipboard) navigator.clipboard.writeText(h).then(ok, no); else no(); });
      fp.appendChild(b); fb.appendChild(fp);
      fb.appendChild(el("p", "tip", "To check a package later, give the recorded code under Additional QA information. Do not copy it from this page, or the comparison shows nothing."));
      fb.lastChild.style.marginTop = "12px";
    } else fb.appendChild(el("p", null, "Not computed: the files do not all match the descriptor."));
  }
  $("g-fp").addEventListener("click", addFingerprint);
  $("g-again").addEventListener("click", checkAgain);

  /* ---------- evidence page ---------- */
  var evShown = 20;
  function kindName(k) { k = String(k || ""); return k === "sop" ? "SOP" : k ? k.charAt(0).toUpperCase() + k.slice(1).replace(/_/g, " ") : "\u2013"; }
  function renderEvidence(rep) {
    checkRec($("e-rec"), false);
    var ps = rep.pointers || [];
    var rs = ps.filter(function (x) { return x.status === "resolved"; }).length, bad = ps.filter(function (x) { return x.status === "mismatch" || x.status === "unresolved"; }).length;
    kpis($("ev-sum"), [["Resolved", ps.length ? rs + " / " + ps.length : "0", "Found in the QMS index", !ps.length ? "none" : rs === ps.length ? "ok" : "mid"],
      ["Not found or differs", String(bad), "Check in your quality system", bad ? "bad" : "none"], ["Not looked up", String(ps.length - rs - bad), "Written correctly only", "none"]]);
    var kc = {}; ps.forEach(function (x) { kc[x.kind] = (kc[x.kind] || 0) + 1; });
    var kt = clear($("e-kinds"));
    Object.keys(kc).sort(function (a, b) { return kc[b] - kc[a] || a.localeCompare(b); }).forEach(function (k) { var tr = el("tr"); tr.appendChild(el("td", null, kindName(k))); tr.appendChild(el("td", null, String(kc[k]))); kt.appendChild(tr); });
    if (!ps.length) { var r0 = el("tr"), c0 = el("td", "none", "This package has no evidence pointers."); c0.colSpan = 2; r0.appendChild(c0); kt.appendChild(r0); }
    evShown = 20; evList();
  }
  function evList() {
    var ps = lastRep.pointers || [], tb = clear($("r-ptr")), n = Math.min(evShown, ps.length);
    ps.slice(0, n).forEach(function (x, i) {
      var tr = el("tr"); tr.appendChild(el("td", "rn", String(i + 1))); tr.appendChild(el("td", "mono", x.ref_id)); tr.appendChild(el("td", null, kindName(x.kind)));
      var t3 = el("td", "stc"); t3.appendChild(el("span", "st " + (PTR_CLS[x.status] || "notrun"), PTR_LABEL[x.status] || x.status)); tr.appendChild(t3);
      var ci = el("td", "cited"), cs = x.cited_at || [];
      cs.slice(0, 2).forEach(function (c) { ci.appendChild(el("div", null, c)); }); if (cs.length > 2) ci.appendChild(el("div", "more", "and " + (cs.length - 2) + " more"));
      tr.appendChild(ci); tb.appendChild(tr);
    });
    if (!ps.length) { var tr = el("tr"), td = el("td", "none", "This package has no evidence pointers."); td.colSpan = 5; tr.appendChild(td); tb.appendChild(tr); }
    $("e-count").textContent = ps.length ? "1 to " + n + " of " + plural(ps.length, "pointer") : "";
    $("e-more").hidden = n >= ps.length;
    $("e-more").lastChild.textContent = "Show the next " + Math.min(20, ps.length - n);
  }
  $("e-more").addEventListener("click", function () { evShown += 20; evList(); });
  function evCsv(e) {
    if (previewOff(e) || !lastRep) return;
    csvSave(["No.", "Pointer", "Record type", "Status", "Cited in"], (lastRep.pointers || []).map(function (x, i) { return [i + 1, x.ref_id, kindName(x.kind), PTR_LABEL[x.status] || x.status, (x.cited_at || []).join(" | ")]; }),
      "lusmid_evidence_" + pkgSlug() + ".csv");
  }
  $("e-csv").addEventListener("click", evCsv); $("e-csv2").addEventListener("click", evCsv);
  $("e-idx").addEventListener("click", function () { focusField("o-qms"); });

  /* ---------- draft: items to complete ---------- */
  var DRAFT_WHAT = { "P1-CARD-01": "Data card: the seven sections, the Not for list, author and reviewer roles", "P1-DP-03": "A description for every field",
    "P1-UNIT-01": "A unit or currency for every number field", "P1-LIC-01": "Licence, access, personal data and residency", "P1-ROLE-01": "A LUSMID role for every resource" };
  function makeDraftItems(rep, notes) {
    var out = [];
    (rep.checks || []).filter(function (c) { return (c.status === "fail" || c.status === "warn") && c._group === "in_scope"; }).forEach(function (c) {
      out.push({ file: filesOf(c) || "datapackage.json", what: DRAFT_WHAT[c.id] || firstSentence(c.title), check: c.id, st: "To complete" });
    });
    notes.forEach(function (n) {
      var m = String(n).match(/^((?:data\/)?[\w.\-]+\.(?:csv|md|json|xlsx|parquet))[:\s]\s*(.*)$/);
      out.push({ file: m ? m[1] : "\u2013", what: sentence(m ? m[2] : n), check: (String(n).match(/R\d+-\d+/) || [""])[0], st: "To check" });
    });
    if (!out.length) out.push({ file: "README.md", what: "Fill in README.md (the data card) and the descriptions in datapackage.json.", check: "", st: "To complete" });
    return out;
  }
  function renderDraft() {
    var tb = clear($("r-notes"));
    draftItems.forEach(function (x, i) {
      var tr = el("tr"); tr.appendChild(el("td", "rn", String(i + 1))); tr.appendChild(el("td", "mono", x.file)); tr.appendChild(el("td", null, x.what)); tr.appendChild(el("td", "mono nw", x.check || "\u2013"));
      var tc = el("td", "stc"); tc.appendChild(el("span", "st " + (x.st === "To complete" ? "open" : "advisory"), x.st)); tr.appendChild(tc); tb.appendChild(tr);
    });
  }
  $("dr-csv").addEventListener("click", function (e) { if (previewOff(e)) return; csvSave(["No.", "File", "What to fill in or check", "Check", "Status"], draftItems.map(function (x, i) { return [i + 1, x.file, x.what, x.check, x.st]; }), "lusmid_draft_items.csv"); });

  /* ---------- checker notes ---------- */
  function renderNotes(rep) {
    checkRec($("n-rec"), false);
    var a = clear($("r-stmts")); (rep.statements || []).forEach(function (n) { a.appendChild(el("li", null, n)); }); if (!a.children.length) a.appendChild(el("li", null, "No statements for this run."));
    var b = clear($("r-lnotes")); (rep.level_notes || []).forEach(function (n) { b.appendChild(el("li", null, n)); }); if (!b.children.length) b.appendChild(el("li", null, "No level notes for this run."));
    $("n-disc").textContent = rep.disclaimer || "";
  }

  /* ---------- result and required actions ---------- */
  function A(t, d, act, main) { return { t: t, d: d, act: act, main: !!main }; }
  function plainAnswer(rep, gate, isDraft) {
    var s = rep.summary || {}, checks = rep.checks || [], nOpen = checks.filter(isOpen).length;
    var claimed = rep.level_claimed == null ? null : String(rep.level_claimed), conf = rep.level_confirmed ? String(rep.level_confirmed) : null;
    var nf = s.fail || 0, nw = s.warn || 0, cls, head, say, todo;
    var toFind = ["Open findings", "arrow", function () { go("findings"); }];
    var ug9only = !isDraft && gate && (gate.reasons || []).length && gate.reasons.every(function (x) { return x.gate === "UG-9"; });
    var fpAct = A("Add the package fingerprint", "Use the one kept in your quality system, not the one on this page. The AI use gate stays closed without it.", ["Add fingerprint", "plus", addFingerprint], true);
    if (isDraft) {
      cls = "mid"; head = "A first draft was made. It is not ready yet.";
      say = "The checker turned your file into a draft package. A person must fill in some details before it can pass.";
      todo = [A("Download the draft ZIP", "Unzip it on your computer.", ["Draft ZIP", "box", saveZip], true), A("Fill in the items on the Draft: fill in page", "Mainly the README.md data card and the descriptions in datapackage.json.", ["Open draft list", "arrow", function () { go("draft"); }]),
        A("Check the completed folder", "Choose A LUSMID package on New check.", ["New check", "plus", function () { go("new"); }])];
    } else if (nf) {
      cls = "bad"; head = "Not ready: " + plural(nf, "check") + " failed.";
      say = "Something required is missing or wrong" + (conf ? ". Confirmed so far: Level " + conf + "." : ", so no level can be confirmed yet.");
      todo = [A("Open the findings", "Each item names the file and the requirement.", toFind, true), A("Fix the failed items first, then the warnings", "Work in the package folder on your computer."),
        A("Check the package again", null, ["Check again", "again", checkAgain])];
    } else if (conf && claimed && conf !== claimed || nOpen && !conf) {
      cls = "mid"; head = "Nothing failed, but the claimed level is not confirmed yet";
      var opn = checks.filter(isOpen), rel = opn.length && opn.every(isRelease);
      say = (nOpen && !rel ? plural(nOpen, "check") + (nOpen > 1 ? " need" : " needs") + " more information before " + (nOpen > 1 ? "they" : "it") + " can run. " : "") +
        (conf ? "Confirmed: Level " + conf + "." + (claimed ? " Claimed: Level " + claimed + "." : "") : "") +
        (rep.level3 && rep.level3.provisional && (claimed === "3" || claimed === "3+C") ? " Level 3 is provisional in this LUSMID version, so Level 2 is the most it can confirm today." : "");
      todo = [];
      if (ug9only) todo.push(fpAct);
      if (rel) todo.push(A("Run the release check after QA release", "Check " + opn.map(function (c) { return c.id; }).join(", ") + (opn.length > 1 ? " are" : " is") + " waiting. Use the LUSMID command-line tool.",
        ["Open finding", "arrow", function () { openRows = {}; openRows[opn[0].id] = true; go("findings"); }]));
      else todo.push(A("Open the findings to see what is missing", null, toFind, !ug9only), A("Add it under Additional QA information and check again", "For example the QMS index.", ["New check", "plus", function () { focusField("o-qms"); }]));
      ug9only = false;
    } else if (conf) {
      cls = "ok"; head = "Ready at Level " + conf + ": no check in scope failed.";
      say = nw ? plural(nw, "warning") + " for a reviewer to look at." : "No failures and no warnings.";
      todo = [A("Fill in Review and sign-off, then save the PDF report", "File it with your quality records.", ["Save PDF report", "down", printReport], true),
        A("Keep the package fingerprint in your quality system", "It is shown on the AI use gate page.", ["Open AI use gate", "shield", function () { go("gate"); }])];
      if (nw) todo.push(A("Ask a reviewer to read the warnings", null, toFind));
    } else {
      cls = "bad"; head = "No level could be confirmed."; say = "See Findings.";
      todo = [A("Open the findings", null, toFind, true), A("Fix the items listed, then check again", null, ["Check again", "again", checkAgain])];
    }
    var gs = gate && gate.status;
    var g = gs === "no_block_found" ? ["ok", "AI use: no blocking rule found. This is not an approval; read the warnings."] :
      gs === "no_ai_use_declared" ? ["mid", "AI use: not cleared. The package does not declare any AI use."] :
      ["bad", "AI use: closed. Do not connect AI to this data yet. The reasons are on the AI use gate page."];
    if (ug9only) todo.push(A("Only if you plan to use AI: add the package fingerprint", "Use the one recorded in your quality system at release, not the one on this page.", ["Add fingerprint", "plus", addFingerprint]));
    lastPlain = { cls: cls, head: head, say: say, todo: todo, g: g };
  }

  /* ---------- the printable LUSMID self-check report (Save PDF report) ---------- */
  function cell(tr, tag, text, cls) { var c = el(tag, cls || null, text); tr.appendChild(c); return c; }
  function kv(tb, k, v) { var tr = el("tr"); cell(tr, "th", k); cell(tr, "td", v); tb.appendChild(tr); }
  function rsec(box, n, title) { var s = el("section", "rp-sec"); s.appendChild(el("h2", null, n + ". " + title)); box.appendChild(s); return s; }
  function rtable(heads, cls) {
    var t = el("table", "rp-t" + (cls ? " " + cls : "")), th = el("thead"), tr = el("tr");
    heads.forEach(function (h) { cell(tr, "th", h); }); th.appendChild(tr); t.appendChild(th); t.appendChild(el("tbody")); return t;
  }
  function fmtDate(iso) {
    var d = iso ? new Date(iso) : null;
    return d && !isNaN(d) ? d.toLocaleString("en-GB", { day: "numeric", month: "long", year: "numeric", hour: "2-digit", minute: "2-digit" }) + " (" + iso + ")" : (iso || "");
  }
  function report() {
    var rep = lastRep, gate = lastGate, box = clear($("print-report"));
    if (!rep) return;
    var pk = p(rep), s = rep.summary || {}, checks = rep.checks || [], nOpen = checks.filter(isOpen).length;
    var name = lastIsDraft ? "Draft package" + (pk.name ? ": " + pk.name : "") : (pk.name || "Package without a name");
    var hd = el("header", "rp-head");
    var br = el("div", "rp-brand"); br.appendChild(el("span", "a", "Priya Life Science")); br.appendChild(el("span", "b", "LUSMID self-check report")); hd.appendChild(br);
    hd.appendChild(el("h1", null, name));
    hd.appendChild(el("p", "rp-sub", lastIsDraft ? "A first draft package made from your data file. It must be completed by a person before it can pass." :
      "Result of the LUSMID checks for this data package, run in a web browser on the user's own computer."));
    if (isDemo) hd.appendChild(el("p", "rp-sub", "DEMO: the fictional tablet plant example. Made-up data, not a real package."));
    var mt = el("table", "rp-kv"), mb = el("tbody"); mt.appendChild(mb);
    kv(mb, "Package", (pk.name || "(no name)") + (pk.dataset_version ? ", version " + pk.dataset_version : "") + (pk.record_class ? ", record class " + pk.record_class : ""));
    kv(mb, "Checked on", fmtDate(rep.run_at_utc));
    kv(mb, "Checked with", "LUSMID " + (rep.validator && rep.validator.version || "?") + ", specification " + (rep.specification && rep.specification.text_version || "?") + ", LUSMID checker web page (priyalifescience.com)");
    kv(mb, "What was checked", lastInput || "-");
    if (!lastIsDraft) {
      var o = lastOpts || {};
      kv(mb, "Options", [o.level ? "level checked: " + o.level : "level checked: the level the package claims", o.strict ? "strict (warnings count as failures)" : "not strict",
        o.qms ? "QMS index export given" : "no QMS index export", o.expectHash ? "recorded fingerprint given" : "no recorded fingerprint",
        o.family ? "AI to connect: " + o.family + ", " + (o.hosting || "") : "no AI connection asked"].join("; "));
    }
    kv(mb, "Package fingerprint (sha256)", pk.canonical_hash || "Not computed: the files do not all match the descriptor.");
    kv(mb, "Report ID (sha256 of " + (lastIsDraft ? "draft_check_report.json" : "conformance_report.json") + ")", lastRawHash || "Not available in this browser.");
    hd.appendChild(mt); box.appendChild(hd);

    var s1 = rsec(box, 1, "Result and required actions"), pl = lastPlain || {};
    var ans = el("div", "rp-answer " + (pl.cls || "")); ans.appendChild(el("p", "h", pl.head || "")); ans.appendChild(el("p", null, pl.say || ""));
    ans.appendChild(el("p", "g", pl.g ? pl.g[1] : "")); s1.appendChild(ans);
    var kt = rtable(["Level claimed", "Level confirmed", "AI use gate", "In scope", "Passed", "Failed", "Warnings", "For info", "Not applicable", "Waiting", "Not run"], "rp-num");
    var claimed = rep.level_claimed == null ? "none" : String(rep.level_claimed), conf = rep.level_confirmed ? String(rep.level_confirmed) : "none";
    var gs = gate && gate.status, gw = gs === "no_block_found" ? "No block found" : gs === "no_ai_use_declared" ? "Not cleared (no AI use declared)" : "Closed: do not use";
    var tr = el("tr"); [claimed, conf, gw, checks.filter(function (c) { return c._group === "in_scope"; }).length, s.pass || 0, s.fail || 0, s.warn || 0, s.advisory || 0, s["n/a-justified"] || 0, nOpen, (s["not-run"] || 0) - nOpen]
      .forEach(function (v) { cell(tr, "td", String(v)); });
    kt.tBodies[0].appendChild(tr); s1.appendChild(kt);
    if (pl.todo && pl.todo.length) { s1.appendChild(el("h3", null, "Required actions")); var ol = el("ol"); pl.todo.forEach(function (t) { ol.appendChild(el("li", null, t.t + (t.d ? ". " + t.d : ""))); }); s1.appendChild(ol); }

    var n = 2;
    if (lastIsDraft) {
      var sd = rsec(box, n++, "Items to complete"), dt = rtable(["File", "What to fill in or check", "Check", "Status"]);
      draftItems.forEach(function (x) { var r = el("tr"); [x.file, x.what, x.check, x.st].forEach(function (v) { cell(r, "td", v); }); dt.tBodies[0].appendChild(r); }); sd.appendChild(dt);
    }
    var sl = rsec(box, n++, "Checks per level"), lt = rtable(["Level", "Checks", "In scope", "Passed", "Failed", "Warnings", "For info", "Not applicable", "Waiting", "Not run"], "rp-num");
    LEVELS.forEach(function (L) {
      var cs = checks.filter(function (c) { return levelOf(c) === L; }); if (!cs.length) return;
      var ins = cs.filter(function (c) { return c._group === "in_scope"; });
      var r = el("tr"); [LEVEL_NAME[L], cs.length, ins.length,
        ins.filter(function (c) { return c.status === "pass"; }).length,
        ins.filter(function (c) { return c.status === "fail"; }).length, ins.filter(function (c) { return c.status === "warn"; }).length,
        ins.filter(function (c) { return c.status === "advisory"; }).length, ins.filter(function (c) { return c.status === "n/a-justified"; }).length,
        ins.filter(isOpen).length, cs.length - ins.length].forEach(function (v) { cell(r, "td", String(v)); });
      lt.tBodies[0].appendChild(r);
    });
    sl.appendChild(lt);
    sl.appendChild(el("p", "rp-small", "Passed = the check ran and found nothing wrong. For info = a reviewer should read it. Not applicable = the check does not apply, with a reason. These two do not stop a level. Not run = above the claimed level or out of scope."));

    var sf = rsec(box, n++, "Findings"), items = findingItems(rep);
    if (!items.length) sf.appendChild(el("p", null, "Nothing failed, there are no warnings, and every check in scope ran."));
    else {
      var ft = rtable(["Status", "Check", "What was found"], "rp-fx");
      items.forEach(function (x) {
        var c = x[1], r = el("tr"); cell(r, "td", STATUS[x[0]][0], "st-" + x[0]);
        var t = cell(r, "td", null); t.appendChild(el("b", null, c.id)); t.appendChild(el("span", null, " " + c.title));
        var w = cell(r, "td", null), fs = c.findings && c.findings.length ? c.findings : [{ message: c.reason || "" }];
        fs.forEach(function (f) { w.appendChild(el("div", null, (f.severity ? f.severity + "  " : "") + (f.where ? f.where + ": " : "") + hint(f.message || ""))); });
        w.appendChild(el("div", null, "Action required: " + fAction(c, x[0])));
        ft.tBodies[0].appendChild(r);
      });
      sf.appendChild(ft);
    }
    var sg = rsec(box, n++, "AI use gate");
    sg.appendChild(el("p", "rp-gate " + (gs === "no_block_found" ? "ok" : "bad"), (gate && gate.text) || gw));
    if (gate && ((gate.reasons || []).length || (gate.warnings || []).length)) {
      var gt = rtable(["Rule", "Reason"], "rp-g");
      (gate.reasons || []).forEach(function (r) { var x = el("tr"); cell(x, "td", r.gate || ""); cell(x, "td", hint(r.message || "")); gt.tBodies[0].appendChild(x); });
      (gate.warnings || []).forEach(function (w) { var x = el("tr"); cell(x, "td", "Warning"); cell(x, "td", hint(w)); gt.tBodies[0].appendChild(x); });
      sg.appendChild(gt);
    }
    sg.appendChild(el("p", "rp-small", "The gate only says whether a LUSMID rule blocks connecting AI to this data. It is not an approval."));
    var sa = rsec(box, n++, "All checks (" + checks.length + ")"), at = rtable(["ID", "Status", "Check", "Level", "Findings"], "rp-all");
    checks.slice().sort(function (a, b) { return (RANK[levelOf(a)] - RANK[levelOf(b)]) || a.id.localeCompare(b.id); }).forEach(function (c) {
      var r = el("tr"); cell(r, "td", c.id, "id"); cell(r, "td", (STATUS[stKey(c)] || [c.status])[0], "st-" + stKey(c).replace(/[^a-z]/g, ""));
      cell(r, "td", c.title); cell(r, "td", levelOf(c)); cell(r, "td", c.findings && c.findings.length ? String(c.findings.length) : (c._group !== "in_scope" ? GROUP_NOTE[c._group] || "" : ""));
      at.tBodies[0].appendChild(r);
      if (c.findings && c.findings.length && c.status !== "pass") {
        var fr = el("tr", "rp-f"), td = el("td"); td.colSpan = 5;
        c.findings.forEach(function (f) { td.appendChild(el("div", null, (f.severity ? f.severity + "  " : "") + (f.where ? f.where + ": " : "") + (f.message || ""))); });
        fr.appendChild(td); at.tBodies[0].appendChild(fr);
      }
    });
    sa.appendChild(at); sa.appendChild(el("p", "rp-small", "Severity: E = error, W = warning, A = for information."));
    var ps = rep.pointers || [];
    if (ps.length) {
      var sp = rsec(box, n++, "Evidence pointers (" + ps.length + ")"), pt = rtable(["Pointer", "Record type", "Status", "Cited in"], "rp-p");
      ps.forEach(function (x) { var r = el("tr"); cell(r, "td", x.ref_id); cell(r, "td", kindName(x.kind)); cell(r, "td", PTR_LABEL[x.status] || x.status); cell(r, "td", (x.cited_at || []).join(", ")); pt.tBodies[0].appendChild(r); });
      sp.appendChild(pt);
      sp.appendChild(el("p", "rp-small", "Resolved = found in the QMS index export given. Format only = written correctly, but not looked up."));
    }
    var notes = (rep.statements || []).concat(rep.level_notes || []);
    if (notes.length) { var sn = rsec(box, n++, "Checker notes"), nl = el("ul"); notes.forEach(function (x) { nl.appendChild(el("li", null, x)); }); sn.appendChild(nl); }
    if (lastFiles.length) {
      var sfl = rsec(box, n++, "Files checked (" + lastFiles.length + ")"), flt = rtable(["File", "Size", "SHA-256"], "rp-files");
      lastFiles.slice().sort(function (a, b) { return a.path.localeCompare(b.path); }).forEach(function (f) {
        var r = el("tr"); cell(r, "td", f.path); cell(r, "td", bytes(f.size)); cell(r, "td", f.sha || "not computed"); flt.tBodies[0].appendChild(r);
      });
      sfl.appendChild(flt);
      sfl.appendChild(el("p", "rp-small", "The SHA-256 fingerprint of each file exactly as this browser read it. Compute it again on the stored files (for example: certutil -hashfile <file> SHA256 on Windows, shasum -a 256 <file> on Mac or Linux) to show that the files kept are the files checked."));
    }
    var sv = signVals("so"), ss = rsec(box, n++, "Review and sign-off"); ss.className += " rp-sign";
    ss.appendChild(el("p", "rp-small", "For the user's own records. Completed by the reviewer in the user's organisation; not an approval by Priya Life Science. The entries typed on the screen are not an electronic signature."));
    var st = el("table", "rp-signt"), sb = el("tbody"); st.appendChild(sb);
    [[["Reviewed by", sv.by], ["Role", sv.role]], [["Date", sv.date], ["Signature", ""]]].forEach(function (row) { var r = el("tr"); row.forEach(function (k) { cell(r, "th", k[0]); cell(r, "td", k[1]); }); sb.appendChild(r); });
    ss.appendChild(st);
    var dec = el("p", "rp-dec"); ["Accepted", "Accepted with actions", "Not accepted"].forEach(function (k) { dec.appendChild(el("span", null, (sv.dec === k ? "\u2612 " : "\u2610 ") + k)); }); ss.appendChild(dec);
    ss.appendChild(el("div", "rp-comments", "Reviewer remarks: " + (sv.rem || "")));
    var sx = rsec(box, n++, "About this report");
    if (rep.disclaimer) sx.appendChild(el("p", null, rep.disclaimer));
    sx.appendChild(el("p", null, "LUSMID is a free, open self-check published by Priya Life Science. No authority has reviewed or endorsed it, and passing its checks is not evidence of compliance."));
    sx.appendChild(el("p", null, "The check ran inside the user's web browser; no data was uploaded. The machine-readable result is conformance_report.json (Data file)."));
    var css = "@page{size:A4;margin:16mm 14mm 18mm;@bottom-left{content:" + JSON.stringify("LUSMID self-check report \u00B7 " + (pk.name || "draft").slice(0, 60)) +
      ";font:9pt Segoe UI,Arial,sans-serif;color:#555}@bottom-right{content:\"Page \" counter(page) \" of \" counter(pages);font:9pt Segoe UI,Arial,sans-serif;color:#555}}";
    var ps_ = $("rp-page") || document.head.appendChild(Object.assign(document.createElement("style"), { id: "rp-page" }));
    ps_.textContent = "@media print{" + css + "}";
  }
  var oldTitle = document.title;
  window.addEventListener("beforeprint", function () {
    oldTitle = document.title;
    if (!document.body.dataset.print) document.body.dataset.print = curView === "guide" ? "guide" : (lastRep && RESULT_VIEWS[curView] ? "report" : "page");
    if (document.body.dataset.print === "report") {
      report();
      var pk = p(lastRep), d = (lastRep.run_at_utc || "").slice(0, 10);
      document.title = "LUSMID report - " + (pk.name || "draft") + (d ? " - " + d : "");
    } else if (document.body.dataset.print === "guide") {
      document.title = "LUSMID checker - user guide";
      Array.prototype.forEach.call(document.querySelectorAll("#v-guide details:not([open])"), function (d) { d.open = true; d.dataset.po = "1"; });
    }
  });
  window.addEventListener("afterprint", function () {
    delete document.body.dataset.print; document.title = oldTitle;
    Array.prototype.forEach.call(document.querySelectorAll("#v-guide details[data-po]"), function (d) { d.open = false; delete d.dataset.po; });
  });
  /* the claude.ai preview runs in a frame that may not open print windows: there the report opens in a new tab,
     where the browser's own Print (Ctrl+P) works */
  function openForPrint(html) {
    var w = null;
    try { w = window.open(URL.createObjectURL(new Blob([html], { type: "text/html" })), "_blank"); } catch (x) { w = null; }
    engine(w ? "The report opened in a new tab. Press Ctrl+P there (Cmd+P on a Mac) and choose Save as PDF." :
      "The browser blocked the new tab. Allow pop-ups for this page and press the key again.", 100, w ? "ok" : "err");
  }
  function reportDoc() {
    report();
    var css = [];
    Array.prototype.forEach.call(document.styleSheets, function (sh) {
      try { Array.prototype.forEach.call(sh.cssRules, function (r) { if (/\.(rp-|print)/.test(r.selectorText || "")) css.push(r.cssText); }); } catch (x) { /* another origin */ }
    });
    var pg = $("rp-page") ? $("rp-page").textContent.replace(/^@media print\{/, "").replace(/\}$/, "") : "";
    return "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><title>" + document.title.replace(/[<&]/g, "") + "</title><style>" + pg + css.join("") +
      ".print{display:block;max-width:190mm;margin:0 auto}</style></head><body>" + $("print-report").outerHTML + "</body></html>";
  }
  function printReport(e) {
    if (!lastRep) return;
    if (PREVIEW) { var t = document.title, pk = p(lastRep); document.title = "LUSMID report - " + (pk.name || "draft"); openForPrint(reportDoc()); document.title = t; return; }
    document.body.dataset.print = "report"; window.print();
  }
  function printPage(e) {
    if (PREVIEW) { engine("Printing a screen works in the full checker. In this preview, use Save PDF report or PDF report.", 100, ""); return; } document.body.dataset.print = "page"; window.print(); }
  function printGuide(e) {
    if (PREVIEW) { engine("Printing the guide works in the full checker.", 100, ""); return; } document.body.dataset.print = "guide"; window.print(); }
  ["a-json", "a-zip", "a-zip2"].forEach(function (id) { $(id).addEventListener("click", previewOff); });
  $("a-print").addEventListener("click", printReport);
  $("g-print").addEventListener("click", printGuide); $("g-pdf").addEventListener("click", printGuide);
  Array.prototype.forEach.call(document.querySelectorAll(".fk.pp"), function (b) { b.addEventListener("click", printPage); });
  $("a-sign").addEventListener("click", function () { var s = $("d-sign"); s.scrollIntoView({ block: "start" }); var f = $("so-by"); if (f) f.focus({ preventScroll: true }); });

  /* ---------- downloads ---------- */
  function save(blob, name) {
    var a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = name;
    document.body.appendChild(a); a.click(); setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 500);
  }
  $("a-json").addEventListener("click", function () { if (lastRaw) save(new Blob([lastRaw], { type: "application/json" }), lastIsDraft ? "draft_check_report.json" : "conformance_report.json"); });
  function saveZip(e) { if (previewOff(e)) return; if (lastZip) save(new Blob([lastZip], { type: "application/zip" }), lastZipName); }
  $("a-zip").addEventListener("click", saveZip); $("a-zip2").addEventListener("click", saveZip);

  window.addEventListener("beforeunload", function (e) {
    if ((lastRep && !isDemo) || (busy && runKind !== "demo")) { e.preventDefault(); e.returnValue = ""; }
  });

  /* ---------- start ---------- */
  signForm($("d-sign-b"), "so"); signForm($("t-sign-b"), "ts");
  step(1); navState();
  if (!/^#\/[a-z]+/.test(location.hash)) history.replaceState(null, "", "#/dashboard");
  route();
  start();
})();
