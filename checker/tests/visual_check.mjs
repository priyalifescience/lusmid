// Visual check of the v9 UI: on 15 screens at 1440, 1280, 1024, 820 and 390 px, finds text wider than its box, text cut off,
// text sticking out of its box or past the screen edge, and lists tables that scroll sideways. SHOTS=1 saves full-page screenshots.
// usage: node tests/visual_check.mjs <url of the built page> <folder> x
// with the REAL engine in headless Edge: demo autoload, every page, matrix -> register,
// the 22 Dec bug-fix cases, sizes (PC, laptop, tablet landscape/portrait, phone) and the PDF report.
// usage: node tests/app_check.mjs <url of the built page> <folder for screenshots> <a CSV file for the draft test>
// Needs Microsoft Edge (or set EDGE to the path of another Chromium browser). Port 9358 must be free. The PDF checks use
// Python with PyMuPDF when it is installed.
import { spawn, execFileSync } from "node:child_process";
import { writeFileSync, readFileSync, mkdtempSync, existsSync, mkdirSync } from "node:fs";
import { tmpdir } from "node:os"; import { join, dirname, resolve } from "node:path";
const [url, dir, csvPath] = process.argv.slice(2);
mkdirSync(dir, { recursive: true });
const prof = mkdtempSync(join(tmpdir(), "lusmid-app-"));
const br = spawn(process.env.EDGE || "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", ["--headless=new", "--remote-debugging-port=9358", `--user-data-dir=${prof}`, "--no-first-run", "--disable-extensions", "--window-size=1440,900", "about:blank"], { stdio: "ignore" });
const guard = setTimeout(() => { console.log("TIMEOUT"); br.kill(); process.exit(2); }, 560000);
const sleep = ms => new Promise(r => setTimeout(r, ms));
let ws;
for (let i = 0; i < 100 && !ws; i++) { try { const pg = (await (await fetch("http://127.0.0.1:9358/json/list")).json()).find(x => x.type === "page"); if (pg) ws = new WebSocket(pg.webSocketDebuggerUrl); } catch {} if (!ws) await sleep(200); }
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
const SCAN = `
const out=[];const vw=document.documentElement.clientWidth;
const boxes='.sec,.kpi,.rc,td,th,.btn,.fk,.choice,.tkey,.goto,.fbtn,.mini,.acts li,.lvls li,.side,.topbar,.toolbar,.sec-h,.frec-h,.steps li,.dec,.demo,.t-verdict,.gate-big,.panel,.sec-foot,.msgs li,.info-box,.chk-note,.picked,.st,.seg button,label,.page-h,.view';
const all=[...document.querySelectorAll('.shell *')].filter(e=>[...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim()));
for(const e of all){
  if(!e.getClientRects().length||e.closest('[hidden]')||e.closest('.sr'))continue;
  const cs=getComputedStyle(e);if(cs.visibility==='hidden'||cs.display==='none')continue;
  const r=e.getBoundingClientRect(); if(!r.width||!r.height)continue;
  const name=(typeof e.className==='string'&&e.className?e.className.split(' ')[0]:e.tagName.toLowerCase())+(e.id?'#'+e.id:'');
  const txt=[...e.childNodes].filter(n=>n.nodeType===3).map(n=>n.textContent).join('').trim().replace(/\\s+/g,' ').slice(0,50);
  const scroller=e.closest('.grid-wrap,.mx-wrap,.t-cbs');
  const ow=['auto','scroll'].includes(cs.overflowX);
  if(!ow&&e.scrollWidth>e.clientWidth+1&&cs.display!=='inline') out.push(['text wider than its box',name,txt,e.scrollWidth+'>'+e.clientWidth]);
  if(['hidden','clip'].includes(cs.overflowY)&&e.scrollHeight>e.clientHeight+2) out.push(['text cut off',name,txt,e.scrollHeight+'>'+e.clientHeight]);
  let c=e.parentElement&&e.parentElement.closest(boxes);
  if(c&&!(scroller&&c.contains(scroller))){const q=c.getBoundingClientRect();
    if(r.right>q.right+1.5||r.left<q.left-1.5) out.push(['sticks out of its box',name+' in '+(typeof c.className==='string'&&c.className?c.className.split(' ')[0]:c.tagName.toLowerCase()),txt,Math.round(r.left)+'-'+Math.round(r.right)+' vs '+Math.round(q.left)+'-'+Math.round(q.right)]);}
  if(!scroller&&r.right>vw+1) out.push(['past the screen edge',name,txt,Math.round(r.right)+'>'+vw]);
}
for(const w of document.querySelectorAll('.grid-wrap,.mx-wrap')){ if(!w.getClientRects().length||w.closest('[hidden]'))continue; if(w.scrollWidth>w.clientWidth+2){const h=w.closest('.sec');out.push(['table scrolls sideways',h&&h.querySelector('h2')?h.querySelector('h2').textContent:'?','',w.scrollWidth+'>'+w.clientWidth]);}}
const seen=new Set();return out.filter(x=>{const k=x.slice(0,3).join('|');if(seen.has(k))return false;seen.add(k);return true;});`;
try {
  await cmd("Page.enable"); await cmd("Runtime.enable"); await size(1440, 900);
  const l = new Promise(r => loaded = r); await cmd("Page.navigate", { url }); await l;
  await ev(`for(let i=0;i<360&&$('dash').hidden;i++)await W(250);return 1`);
  // fill the tool pages and the QMS result with the sample files so every screen has content
  await ev(`for(const v of ['reconcile','audit','testdata','exchange','qualify']){location.hash='#/'+v;await W(400);const b=$('t-verdict').textContent;$('t-sample').click();for(let i=0;i<300&&$('t-verdict').textContent===b;i++)await W(200);await W(300);}
    location.hash='#/qms';await W(300);$('q-sample').click();for(let i=0;i<200&&$('q-s2').hidden;i++)await W(100);await W(300);return 1`);
  const views = ["dashboard","new","findings","register","gate","evidence","notes","guide","qms","qmsres","reconcile","audit","testdata","exchange","qualify"];
  const all = {};
  for (const [n, w, h] of [["pc", 1440, 900], ["laptop", 1280, 800], ["tab_land", 1024, 768], ["tab_port", 820, 1180], ["phone", 390, 844]]) {
    await size(w, h);
    for (const v of views) {
      if (v === "qms") await ev(`location.hash='#/qms';await W(250);$('q-back')&&!$('q-keys').hidden&&$('q-back').click();await W(200);return 1`);
      else if (v === "qmsres") await ev(`location.hash='#/qms';await W(200);if($('q-res').hidden){$('q-go').click();for(let i=0;i<200&&$('q-res').hidden;i++)await W(100);}await W(300);return 1`);
      else await ev(`location.hash='#/${v}';await W(300);return 1`);
      if (v === "new") await ev(`Q('.choice[data-path=pkg]').click();await W(150);return 1`);
      const r = await ev(SCAN);
      all[n + ":" + v] = r;
      if (process.env.SHOTS && (n === "pc" || n === "tab_port" || n === "phone")) {
        await ev("window.scrollTo(0,0)");
        const m = await cmd("Page.getLayoutMetrics"); const H = Math.min(Math.ceil(m.cssContentSize.height), 9000);
        writeFileSync(join(dir, `vis_${n}_${v}.png`), Buffer.from((await cmd("Page.captureScreenshot", { format: "png", captureBeyondViewport: true, clip: { x: 0, y: 0, width: w, height: H, scale: 1 } })).data, "base64"));
      }
    }
  }
  writeFileSync(join(dir, "visual_issues.json"), JSON.stringify(all, null, 1));
  let tot = 0, spill = 0; for (const v of Object.values(all)) spill += v.filter(x => x[0] !== "table scrolls sideways").length;
  for (const [k, v] of Object.entries(all)) { if (v.length) { tot += v.length; console.log(k + ": " + v.length); v.slice(0, 40).forEach(x => console.log("   " + x.join(" | "))); } }
  console.log("TOTAL " + tot + " (" + spill + " text outside its box; the rest are wide tables that scroll inside their box, as DESIGN.md allows)"); code = spill ? 1 : 0;
} catch (e) { console.log("FAILED:", e.message, errors.slice(0, 3)); }
finally { clearTimeout(guard); try { await cmd("Browser.close"); } catch {} br.kill(); process.exit(code); }
