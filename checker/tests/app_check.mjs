// Test of the v9 app UI with the REAL engine in headless Edge: demo autoload, every page, matrix -> register,
// the 22 Dec bug-fix cases, sizes (PC, laptop, tablet landscape/portrait, phone) and the PDF report.
// usage: node tests/app_check.mjs <url of the built page> <folder for screenshots> <a CSV file for the draft test>
// Needs Microsoft Edge (or set EDGE to the path of another Chromium browser). Port 9338 must be free. The PDF checks use
// Python with PyMuPDF when it is installed.
import { spawn, execFileSync } from "node:child_process";
import { writeFileSync, readFileSync, mkdtempSync, existsSync, mkdirSync } from "node:fs";
import { tmpdir } from "node:os"; import { join, dirname, resolve } from "node:path";
const [url, dir, csvPath] = process.argv.slice(2);
mkdirSync(dir, { recursive: true });
const prof = mkdtempSync(join(tmpdir(), "lusmid-app-"));
const br = spawn(process.env.EDGE || "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", ["--headless=new", "--remote-debugging-port=9338", `--user-data-dir=${prof}`, "--no-first-run", "--disable-extensions", "--window-size=1440,900", "about:blank"], { stdio: "ignore" });
const guard = setTimeout(() => { console.log("TIMEOUT"); br.kill(); process.exit(2); }, 560000);
const sleep = ms => new Promise(r => setTimeout(r, ms));
let ws;
for (let i = 0; i < 100 && !ws; i++) { try { const pg = (await (await fetch("http://127.0.0.1:9338/json/list")).json()).find(x => x.type === "page"); if (pg) ws = new WebSocket(pg.webSocketDebuggerUrl); } catch {} if (!ws) await sleep(200); }
await new Promise(r => ws.onopen = r);
let id = 0; const wait = {}, errors = []; let loaded;
ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id) { wait[m.id]?.(m); delete wait[m.id]; }
  if (m.method === "Runtime.exceptionThrown") errors.push(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text);
  if (m.method === "Page.loadEventFired") loaded?.(); };
const cmd = (method, params = {}) => new Promise((r, j) => { const i = ++id; wait[i] = m => m.error ? j(new Error(method + ": " + m.error.message)) : r(m.result); ws.send(JSON.stringify({ id: i, method, params })); });
const ev = async x => { const r = await cmd("Runtime.evaluate", { expression: `(async()=>{const $=i=>document.getElementById(i),W=m=>new Promise(r=>setTimeout(r,m)),Q=s=>document.querySelector(s),QA=s=>[...document.querySelectorAll(s)];${x}})()`, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result.value; };
const shot = async n => writeFileSync(join(dir, n), Buffer.from((await cmd("Page.captureScreenshot", { format: "png" })).data, "base64"));
const res = []; const ok = (n, pass, info) => { res.push(pass); console.log((pass ? "PASS " : "FAIL ") + n + (info ? "  [" + info + "]" : "")); };
const idleJS = `for(let i=0;i<480&&$('go').textContent!=='Start the check';i++)await W(250);await W(300);`;
const setFile = (inputId, name, b64) => `const b=Uint8Array.from(atob('${b64}'),c=>c.charCodeAt(0));const dt=new DataTransfer();dt.items.add(new File([b],${JSON.stringify(name)}));const inp=$('${inputId}');inp.files=dt.files;inp.dispatchEvent(new Event('change'));`;
const size = (w, h) => cmd("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: 1, mobile: w < 600 });
const over = () => ev("return document.documentElement.scrollWidth-innerWidth");
let code = 1;
try {
  await cmd("Page.enable"); await cmd("Runtime.enable");
  await cmd("Page.addScriptToEvaluateOnNewDocument", { source: `window.__sent=[];const _pm=Worker.prototype.postMessage;Worker.prototype.postMessage=function(m,t){window.__sent.push(m.type);return _pm.call(this,m,t)};` });
  await size(1440, 900);
  const l = new Promise(r => loaded = r); await cmd("Page.navigate", { url }); await l;
  await sleep(1500); await shot("v9_loading.png");
  // 1. demo loads by itself
  const d = await ev(`for(let i=0;i<360&&$('dash').hidden;i++)await W(250);return [!$('dash').hidden,!$('demo').hidden,$('d-name').textContent,QA('#d-kpis .kpi').length,$('crumb').textContent,location.hash]`);
  ok("Demo data loads by itself on the dashboard", d[0] && d[1] && /fictional/i.test(d[2]) && d[3] === 5 && d[4] === "Dashboard", d.slice(2).join(" | "));
  await ev("window.scrollTo(0,0)"); await shot("v9_pc_dashboard.png");
  await ev("$('d-matrix').scrollIntoView()"); await sleep(200); await shot("v9_pc_dashboard2.png");
  // 2. every page opens from the side menu
  const pages = await ev(`const out=[];for(const v of ['findings','register','gate','evidence','notes','guide','new','dashboard']){Q('.side-nav a[data-v='+v+']').click();await W(150);out.push(v+':'+(!$('v-'+v).hidden&&Q('.side-nav a.on')?.dataset.v===v))}return out`);
  ok("Every page opens from the side menu", pages.every(x => x.endsWith("true")), pages.filter(x => !x.endsWith("true")).join(","));
  for (const v of ["findings", "register", "gate", "evidence", "new", "guide"]) { await ev(`location.hash='#/${v}';await W(250);window.scrollTo(0,0)`); await shot(`v9_pc_${v}.png`); }
  // 3. matrix number opens the register filtered
  const mx = await ev(`location.hash='#/dashboard';await W(200);const a=Q('#d-matrix td a');const lab=a.getAttribute('aria-label');a.click();await W(250);return [lab,location.hash,$('r-count').textContent,$('r-st').value,$('r-lv').value]`);
  ok("Matrix number opens the matching checks in the register", mx[1] === "#/register" && new RegExp("^" + mx[0].split(" ")[0] + " ").test(mx[0]) && mx[2].endsWith(" of " + mx[0].split(" ")[0] + (mx[0].split(" ")[0] === "1" ? " check" : " checks")), mx.join(" | "));
  // 4. register: search, row expand, pages
  const rg = await ev(`$('r-st').value='all';$('r-st').dispatchEvent(new Event('change'));$('r-lv').value='';$('r-lv').dispatchEvent(new Event('change'));await W(100);const c1=$('r-count').textContent;const pages=QA('#r-pages button').length;Q('#r-all tr.gr').click();await W(100);const det=!!Q('#r-all tr.det');$('r-q').value='P2-REL';$('r-q').dispatchEvent(new Event('input'));await W(100);return [c1,pages,det,$('r-count').textContent]`);
  ok("Register: 96 rows in pages, row opens, search filters", /^1 to 25 of 96 checks$/.test(rg[0]) && rg[1] === 2 && rg[2] && /of 1 check$/.test(rg[3]), rg.join(" | "));
  // 5. finding title opens the register on that check
  const ft = await ev(`location.hash='#/findings';await W(200);const a=Q('#r-fix .f-open');a.click();await W(250);return [location.hash,$('r-q').value,!!Q('#r-all tr.det')]`);
  ok("Finding opens its check in the register", ft[0] === "#/register" && ft[1] && ft[2], ft.join(" | "));
  // 6. PDF report
  await ev("location.hash='#/dashboard';await W(200);document.body.dataset.print='report';window.dispatchEvent(new Event('beforeprint'))");
  const pdf = await cmd("Page.printToPDF", { printBackground: true, preferCSSPageSize: true }); writeFileSync(join(dir, "v9_report.pdf"), Buffer.from(pdf.data, "base64"));
  const sec = await ev("const n=QA('#print-report .rp-sec').length,nums=t=>[...t.tBodies[0].rows].map(r=>[...r.cells].map(c=>+c.textContent)),ts=QA('#print-report table.rp-num'),a=nums(ts[0])[0].slice(3),b=nums(ts[1]).map(r=>r.slice(2));window.dispatchEvent(new Event('afterprint'));return {n,a,b,tile:QA('#d-kpis .kpi').map(k=>k.textContent).find(x=>/Checks passed/.test(x)),lv:QA('#d-checks .ct').map(x=>+x.textContent.split('/')[0]),mx:QA('#d-matrix td.c-pass').map(x=>+(x.querySelector('a')||{}).textContent||0),reg:+$('r-tiles').querySelector('.big').textContent}");
  // "Passed" is the same number on the dashboard, in the register and in the PDF, and the counts of the PDF add up to the checks in scope
  const add = x => x.reduce((s, v) => s + v, 0), P = sec.a[1], seen = [add(sec.lv), add(sec.mx), sec.reg, add(sec.b.map(r => r[1])), +/(\d+) \/ \d+/.exec(sec.tile)[1]];
  ok("PDF report builds, with the same counts as the screens", sec.n >= 8 && seen.every(v => v === P) && add(sec.a.slice(1, 7)) === sec.a[0] && sec.b.every(r => add(r.slice(1, 7)) === r[0]), "passed " + P + " of " + sec.a[0] + " | " + seen.join(",") + " | " + sec.n + " sections, " + Math.round(pdf.data.length * 0.75 / 1024) + " KB");
  // 6b. data integrity record: files checked with SHA-256, report ID = SHA-256 of the JSON download; CSV export
  const rec = await ev(`document.body.dataset.print='report';window.dispatchEvent(new Event('beforeprint'));
    const sec=QA('#print-report .rp-sec').find(s=>/Files checked/.test(s.querySelector('h2').textContent));
    const rows=sec?[...sec.querySelectorAll('tbody tr')].map(r=>[...r.cells].map(c=>c.textContent)):[];
    window.dispatchEvent(new Event('afterprint'));
    const m=await (await fetch('manifest.json')).json();const zb=await (await fetch(m.example_zip)).arrayBuffer();
    const zh=[...new Uint8Array(await crypto.subtle.digest('SHA-256',zb))].map(b=>b.toString(16).padStart(2,'0')).join('');
    const zr=rows.find(r=>r[0]===m.example_zip);return [rows.length,!!zr&&zr[2]===zh,rows.map(r=>r[0]).join(';')]`);
  ok("PDF lists the files checked with their SHA-256", rec[0] === 3 && rec[1], rec.join(" | "));
  const ex = await ev(`const caps=[];const oc=URL.createObjectURL;URL.createObjectURL=b=>{caps.push(b);return oc.call(URL,b)};
    const ac=HTMLAnchorElement.prototype.click;const dl=[];HTMLAnchorElement.prototype.click=function(){if(this.download){dl.push(this.download);return;}return ac.call(this)};
    location.hash='#/register';await W(150);$('r-q').value='';$('r-lv').value='';$('r-st').value='all';$('r-st').dispatchEvent(new Event('change'));await W(100);
    $('r-csv').click();$('a-json').click();await W(100);URL.createObjectURL=oc;HTMLAnchorElement.prototype.click=ac;
    const cb=new Uint8Array(await caps[0].arrayBuffer());const csvT=new TextDecoder().decode(cb);
    const jh=[...new Uint8Array(await crypto.subtle.digest('SHA-256',await caps[1].arrayBuffer()))].map(b=>b.toString(16).padStart(2,'0')).join('');
    document.body.dataset.print='report';window.dispatchEvent(new Event('beforeprint'));
    const rid=[...QA('#print-report .rp-kv tr')].find(r=>/Report ID/.test(r.cells[0].textContent))?.cells[1].textContent||'';
    window.dispatchEvent(new Event('afterprint'));
    const lines=csvT.trim().split('\\r\\n');
    return [lines.length-1,lines[0],dl.join(','),jh===rid,cb[0]===0xEF&&cb[1]===0xBB,rid.slice(0,12)]`);
  ok("Export to CSV: 96 rows, Excel-ready; report ID matches the JSON file", ex[0] === 96 && /^"Row","ID","Status"/.test(ex[1]) && /^lusmid_checks_.*\.csv,conformance_report\.json$/.test(ex[2]) && ex[3] && ex[4], ex.join(" | "));
  // 7. bug-fix cases on the new screens
  const dbl = await ev(`location.hash='#/new';await W(200);Q('.choice[data-path=ex]').click();await W(100);const b=window.__sent.filter(t=>t==='check').length;$('go').click();$('go').click();$('go').click();${idleJS}return [window.__sent.filter(t=>t==='check').length-b,location.hash,!$('dash').hidden]`);
  ok("Start pressed 3 times sends one check, result opens the dashboard", dbl[0] === 1 && dbl[1] === "#/dashboard" && dbl[2], dbl.join(" | "));
  const fp = await ev(`location.hash='#/new';await W(200);Q('.choice[data-path=ex]').click();await W(100);$('o-hash').value='abc';const b=window.__sent.length;$('go').click();await W(400);return [window.__sent.length-b,$('engine-text').textContent,$('go').textContent]`);
  ok("Bad fingerprint: plain message, nothing sent", fp[0] === 0 && /64 letters/.test(fp[1]) && fp[2] === "Start the check", fp[1].slice(0, 50));
  const xl = await ev(`$('restart').click();Q('.choice[data-path=csv]').click();await W(100);${setFile("in-csv", "bad.xlsx", Buffer.from("not a workbook").toString("base64"))}await W(100);$('go').click();${idleJS}return [!$('dash-err').hidden,$('dash-err').textContent.slice(0,90),document.activeElement.id,location.hash]`);
  ok("Broken Excel: Excel message on the dashboard", xl[0] && /Excel file could not be opened/.test(xl[1]) && xl[3] === "#/dashboard", xl[1].slice(26, 80) + " | focus " + xl[2]);
  await shot("v9_pc_error.png");
  const nav = await ev(`return QA('.side-nav a.rv').every(a=>a.getAttribute('aria-disabled')==='true')`);
  ok("After an error the result pages are disabled", nav);
  const csv = readFileSync(csvPath).toString("base64");
  const dr = await ev(`location.hash='#/new';await W(200);$('restart').click();Q('.choice[data-path=csv]').click();await W(100);${setFile("in-csv", "laboratory.csv", csv)}await W(100);$('go').click();${idleJS}return [$('d-name').textContent,!$('a-zip').hidden,!$('nav-draft').hidden,$('c-draft').textContent,$('demo').hidden]`);
  ok("CSV makes a draft: draft page, ZIP button, no demo strip", /Draft package/.test(dr[0]) && dr[1] && dr[2] && dr[4], dr.join(" | "));
  await ev("location.hash='#/draft';await W(200)"); await shot("v9_pc_draft.png");
  // 7b. Stop: ends a check, the checker restarts, the next check works
  const sp = await ev(`location.hash='#/new';await W(150);$('restart').click();Q('.choice[data-path=ex]').click();await W(100);
    $('go').click();for(let i=0;i<80&&$('stop').hidden;i++)await W(25);const vis=!$('stop').hidden;$('stop').click();await W(50);await W(1500);const t1=$('engine-text').textContent;
    for(let i=0;i<480&&$('go').disabled;i++)await W(250);
    $('go').click();await W(100);${idleJS}
    return [vis,/stopped/i.test(t1),window.__sent.filter(t=>t==='boot').length,$('stop').hidden,location.hash,$('d-name').textContent]`);
  ok("Stop ends a check; the checker restarts and the next check works", sp[0] && sp[1] && sp[2] >= 2 && sp[3] && sp[4] === "#/dashboard" && /fictional/.test(sp[5]), sp.join(" | "));
  // 7c. QMS import: sample export -> mapping -> convert -> use in the next check; a bad export makes nothing
  const qm = await ev(`location.hash='#/qms';await W(150);$('q-sample').click();
    for(let i=0;i<200&&$('q-s2').hidden;i++)await W(100);await W(200);
    const sel=f=>Q('#q-map select[data-f='+f+']').value;
    const words=QA('#q-words tr[data-w]').map(tr=>tr.dataset.w+'='+tr.querySelector('select').value).join(';');
    return [sel('document_id'),sel('version'),sel('status'),sel('effective_from'),sel('approved_at'),sel('title'),words,$('q-found').textContent.slice(0,40)]`);
  ok("QMS import: sample export read, columns suggested, Approved read as not yet effective",
    qm[0] === "Doc No" && qm[1] === "Revision" && qm[2] === "Status" && qm[3] === "Effective Date" && qm[4] === "Approved On" && qm[5] === "Title" &&
    /Approved=pending_effective/.test(qm[6]) && /Effective=effective/.test(qm[6]), qm.join(" | "));
  await ev("window.scrollTo(0,0)"); await shot("v9_pc_qms_mapping.png");
  const qr = await ev(`$('q-go').click();for(let i=0;i<200&&$('q-res').hidden&&$('q-err').hidden;i++)await W(100);await W(150);
    return [!$('q-res').hidden,$('q-sum').textContent,$('q-dl-meta').disabled,QA('#q-out tr').length,Q('#q-out tr td:nth-child(2)').textContent,$('q-shown').textContent,$('h-qms').textContent,QA('#q-tiles .kpi').map(k=>k.querySelector('.big').textContent).join('/')]`);
  ok("QMS import: converts 48 documents with a ready export record", qr[0] && /^48 documents: /.test(qr[1]) && /43 effective/.test(qr[1]) && /1 pending effective/.test(qr[1]) && !qr[2] && qr[3] === 15 && /of 48 documents/.test(qr[5]) && qr[6] === "QMS import: result" && /^48\/43\/1\/2\/2$/.test(qr[7]), qr.join(" | "));
  await ev("$('q-res').scrollIntoView()"); await sleep(150); await shot("v9_pc_qms_result.png");
  const qu = await ev(`$('q-use').click();await W(200);const inuse=!$('q-inuse').hidden&&location.hash==='#/new';
    $('restart').click();Q('.choice[data-path=ex]').click();await W(100);$('go').click();${idleJS}
    document.body.dataset.print='report';window.dispatchEvent(new Event('beforeprint'));
    const sec=QA('#print-report .rp-sec').find(s=>/Files checked/.test(s.querySelector('h2').textContent));
    const names=sec?[...sec.querySelectorAll('tbody tr td:first-child')].map(td=>td.textContent):[];
    window.dispatchEvent(new Event('afterprint'));
    location.hash='#/new';await W(150);$('q-inuse-x').click();await W(50);
    return [inuse,names.join(';'),$('q-inuse').hidden]`);
  ok("QMS import: 'Use in the next check' feeds the next check (listed in the PDF record)", qu[0] && /qms_index\.csv \(made on the QMS import page\)/.test(qu[1]) && /meta\.json \(made on the QMS import page\)/.test(qu[1]) && qu[2], qu.join(" | "));
  const badq = Buffer.from("Document Number,Version,Status\r\nSOP-1,1,Effective\r\nSOP-1,1,Effective\r\n").toString("base64");
  const qb = await ev(`location.hash='#/qms';await W(150);${setFile("q-file", "bad_export.csv", badq)}
    for(let i=0;i<200&&$('q-found').textContent.indexOf('row 1')<0;i++)await W(100);await W(150);
    $('q-system').value='eqms:T';$('q-go').click();for(let i=0;i<200&&$('q-err').hidden;i++)await W(100);
    return [!$('q-err').hidden,$('q-res').hidden,$('q-err').textContent.slice(0,160)]`);
  ok("QMS import: a duplicate document makes nothing and names the row", qb[0] && qb[1] && /Nothing was made/.test(qb[2]) && /row 3/.test(qb[2]), qb[2]);
  // 7d. review tools: every sample runs on the real engine with the expected verdict; a manual run works
  const tools = await ev(`const out=[];for(const [v,m] of [['reconcile','reconcile'],['audit','audit_review'],['testdata','testdata'],['exchange','exchange'],['qualify','qualify']]){
      location.hash='#/'+v;await W(300);const before=$('t-verdict').textContent;$('t-sample').click();
      for(let i=0;i<600&&($('t-res').hidden||$('t-verdict').textContent===before||$('go').textContent!=='Start the check'||!$('t-go').disabled&&false);i++)await W(200);
      for(let i=0;i<600&&$('t-verdict').textContent===before;i++)await W(200);
      out.push([v,$('t-verdict').className.replace('t-verdict st-',''),$('t-verdict').textContent.slice(0,80),QA('#t-tiles .kpi').length,QA('#t-sections .t-sec').length,!$('t-err').hidden?$('t-err').textContent.slice(0,120):'']);}
    return out`);
  const want = { reconcile: "fail", audit: "warn", testdata: "fail", exchange: "pass", qualify: "pass" };
  for (const t of tools) ok(`Review tool ${t[0]}: sample runs, verdict ${want[t[0]]}`, t[1] === want[t[0]] && t[3] > 0 && t[4] > 0 && !t[5], t.join(" | "));
  await ev("location.hash='#/reconcile';await W(300);window.scrollTo(0,0)"); await shot("v9_pc_tool_reconcile.png");
  await ev("location.hash='#/audit';await W(300);$('t-res').scrollIntoView()"); await sleep(150); await shot("v9_pc_tool_audit.png");
  const recT = await ev(`location.hash='#/reconcile';await W(200);
    const tiles=QA('#t-tiles .kpi').map(k=>k.querySelector('.lab').textContent+'='+k.querySelector('.big').textContent).join(';');return tiles`);
  ok("Data move check sample: 1 missing, 1 added, 1 changed, reviewer column now empty", /missing[^;]*=1/i.test(recT) && /added[^;]*=1/i.test(recT) && /changed[^;]*=1/i.test(recT) && /empty[^;]*=1/i.test(recT), recT);
  const before = readFileSync(new URL("../src/tool_samples/reconcile/batches_before_migration.csv", import.meta.url)).toString("base64");
  const same = before;
  const man = await ev(`location.hash='#/reconcile';await W(300);
    const ins=QA('#t-inputs input[type=file]');
    const put=async(inp,name,b64)=>{const b=Uint8Array.from(atob(b64),c=>c.charCodeAt(0));const dt=new DataTransfer();dt.items.add(new File([b],name));inp.files=dt.files;inp.dispatchEvent(new Event('change'));for(let i=0;i<200&&$('go').textContent!=='Start the check'||i<3;i++)await W(100);await W(400);};
    await put(ins[0],'before.csv','${before}');await put(ins[1],'after.csv','${same}');
    const key=[...QA('#t-opts .t-cbs input')].filter(i=>i.checked).map(i=>i.value).join(',');
    $('t-go').click();for(let i=0;i<300&&!/PASS/.test($('t-verdict').textContent);i++)await W(200);
    return [key,$('t-verdict').textContent.slice(0,90),QA('#t-res .t-sec').length]`);
  ok("Manual run: files chosen by hand, key column suggested, identical exports pass", man[0] === "Batch" && /^PASS/.test(man[1]), man.join(" | "));
  // 7e. v9 design rules: sections numbered from 1, sign-off on screen goes into the PDF, release check has no browser button
  const v9 = await ev(`location.hash='#/dashboard';await W(250);
    const nums=QA('#v-dashboard .sec-n').map(n=>n.textContent).join(',');
    $('so-by').value='U-201';$('so-role').value='QA reviewer';Q('input[name=so-dec][value="Accepted with actions"]').checked=true;$('so-rem').value='Ref CC-0042';
    document.body.dataset.print='report';window.dispatchEvent(new Event('beforeprint'));
    const sg=QA('#print-report .rp-sec').find(s=>/Review and sign-off/.test(s.querySelector('h2').textContent));
    const t=sg?sg.textContent:'';window.dispatchEvent(new Event('afterprint'));
    location.hash='#/findings';await W(250);
    const rel=QA('#r-fix .frec').filter(f=>/P2-REL-01/.test(f.textContent));
    const relBtns=rel.map(f=>[...f.querySelectorAll('.frec-a button')].map(b=>b.textContent).join('+')).join(';');
    const radius=getComputedStyle(Q('#v-findings .st')).borderRadius, br=getComputedStyle(Q('#f-again')).borderRadius;
    location.hash='#/gate';await W(250);
    return [nums,/U-201/.test(t)&&/QA reviewer/.test(t)&&/\u2612 Accepted with actions/.test(t)&&/CC-0042/.test(t),relBtns,radius,br,QA('#g-cond tbody tr').length,!$('g-fp').hidden]`);
  ok("v9: dashboard sections 1-10, sign-off entries in the PDF, no browser release-check button, square status / rounded keys, gate conditions",
    v9[0] === "1,2,3,4,5,6,7,8,9,10" && v9[1] && v9[2] === "Open in register" && v9[3] === "0px" && v9[4] === "5px" && v9[5] >= 2 && v9[6], v9.join(" | "));
  await shot("v9_pc_gate.png");
  const goto = await ev(`location.hash='#/audit';await W(300);const g=QA('#t-goto a').map(a=>a.textContent);const n=QA('#v-tool .sec:not([hidden]) .sec-n').map(x=>x.textContent);
    return [g.length,g[0],g[g.length-1],n.join(','),!$('demo').hidden,$('t-keys').children.length]`);
  ok("v9: review tool page numbered from 1 with a Go to section bar, demo strip for sample files, function keys", goto[0] >= 6 && /^1Record details/.test(goto[1]) && /Review and sign-off$/.test(goto[2]) && goto[3].startsWith("1,2,3") && goto[4] && goto[5] >= 4, goto.join(" | "));
  // 7f. PDF export: the tool report carries the reviewer's entries, prints on A4 with page numbers; the check report too
  const BROWSER = process.env.EDGE || "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
  const th = await ev(`location.hash='#/audit';await W(300);$('ts-by').value='U-305';$('ts-role').value='QA reviewer';$('ts-date').value='2026-12-23';
    Q('input[name=ts-dec][value="Accepted with actions"]').checked=true;$('ts-rem').value='Ref DEV-0042';
    [...QA('#t-keys .fk')].find(b=>/PDF report/.test(b.textContent)).click();await W(400);const f=$('t-print-frame');
    return [f?f.srcdoc:'',f?f.offsetWidth+'x'+f.offsetHeight:'']`);
  const thtml = resolve(dir, "tool_audit_report.html"), tpdf = resolve(dir, "tool_audit_report.pdf");
  writeFileSync(thtml, th[0]);
  try { execFileSync(BROWSER, ["--headless=new", "--disable-gpu", "--no-pdf-header-footer", "--user-data-dir=" + mkdtempSync(join(tmpdir(), "lusmid-pdf-")), "--print-to-pdf=" + tpdf, "file:///" + thtml.replace(/\\/g, "/")], { stdio: "ignore", timeout: 60000 }); } catch {}
  const pdfInfo = f => { if (!existsSync(f)) return "PDF missing"; try { execFileSync("python", ["-c", "import pymupdf"], { stdio: "ignore" }); } catch { return "no pymupdf"; } try { return execFileSync("python", ["-W", "ignore", "-c", "import sys,pymupdf as m;d=m.open(sys.argv[1]);t=''.join(p.get_text() for p in d);print(d.page_count,round(d[0].rect.width),round(d[0].rect.height),'Page 1 of' in t,'U-305' in t,'\\u2612 Accepted with actions' in t,'DEV-0042' in t)", f]).toString().trim(); } catch (e) { return "PDF unreadable"; } };
  const ti = pdfInfo(tpdf);
  ok("PDF: tool report filled with the sign-off, A4 frame, prints on A4 with page numbers",
    /data-f="by">U-305</.test(th[0]) && /\u2612 Accepted with actions/.test(th[0]) && th[1] === "794x1123" && (/^\d+ 595 842 True True True True$/.test(ti) || ti === "no pymupdf"), ti + " | frame " + th[1]);
  const ri = pdfInfo(join(dir, "v9_report.pdf"));
  ok("PDF: check report on A4 with page numbers", /^\d+ 595 842 True/.test(ri) || ri === "no pymupdf", ri);
  // 8. sizes
  for (const [n, w, h] of [["laptop", 1280, 800], ["tablet_land", 1024, 768], ["tablet_port", 820, 1180], ["phone", 390, 844]]) {
    await size(w, h);
    const o = [];
    for (const v of ["dashboard", "register", "new", "qms", "reconcile", "audit", "findings", "guide"]) { await ev(`location.hash='#/${v}';await W(200);window.scrollTo(0,0)`); o.push(v + ":" + await over()); if (v !== "guide") await shot(`v9_${n}_${v}.png`); }
    ok(`${n} ${w}x${h}: no sideways scrolling`, o.every(x => +x.split(":")[1] <= 0), o.join(" "));
  }
  ok("No script errors", errors.length === 0, errors.slice(0, 2).join(" / "));
  code = res.every(Boolean) ? 0 : 1;
} catch (e) { console.log("FAILED:", e.message, errors.slice(0, 3)); }
finally { clearTimeout(guard); try { await cmd("Browser.close"); } catch {} br.kill(); process.exit(code); }
