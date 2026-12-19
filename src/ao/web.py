"""Read-only web dashboard (FastAPI)."""

from __future__ import annotations
from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse, JSONResponse
import time

def make_app(storage):
    app = FastAPI(title="agent-observability")

    @app.get("/api/runs")
    def runs(limit: int = 100):
        return [r.model_dump() for r in storage.list_runs(limit)]

    @app.get("/api/runs/{run_id}/spans")
    def spans(run_id: str):
        return [s.model_dump() for s in storage.spans_for_run(run_id)]

    @app.get("/", response_class=HTMLResponse)
    def index():
        return HTMLResponse(INDEX_HTML)

    return app

INDEX_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ao</title>
<style>
:root {
  --bg: #f7f8fa;
  --surface: #ffffff;
  --surface-2: #f0f2f5;
  --border: #e2e5ea;
  --text: #1a1d23;
  --text-muted: #6b7280;
  --accent: #2563eb;
  --accent-soft: #dbeafe;
  --err: #dc2626;
  --err-soft: #fee2e2;
  --warn: #d97706;
  --warn-soft: #fef3c7;
  --ok: #16a34a;
  --ok-soft: #dcfce7;
  --radius: 8px;
  --shadow: 0 1px 3px rgba(0,0,0,.06), 0 1px 2px rgba(0,0,0,.04);
  --font: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  --mono: ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, monospace;
  --gap: 1rem;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #0f1115;
    --surface: #181b22;
    --surface-2: #22262f;
    --border: #2e333d;
    --text: #e6e8ec;
    --text-muted: #9aa3b2;
    --accent: #60a5fa;
    --accent-soft: #1e3a5f;
    --err: #f87171;
    --err-soft: #3b1a1a;
    --warn: #fbbf24;
    --warn-soft: #3b2f14;
    --ok: #4ade80;
    --ok-soft: #1a3322;
  }
}
* { box-sizing: border-box; }
body { margin: 0; font-family: var(--font); background: var(--bg); color: var(--text); line-height: 1.5; }
.app { display: grid; grid-template-columns: 280px 1fr; min-height: 100vh; }
@media (max-width: 768px) { .app { grid-template-columns: 1fr; } .sidebar { border-right: none; border-bottom: 1px solid var(--border); } }
.sidebar { background: var(--surface); border-right: 1px solid var(--border); padding: var(--gap); overflow-y: auto; max-height: 100vh; }
.main { padding: var(--gap); overflow-x: auto; }
h1 { font-size: 1.1rem; margin: 0 0 var(--gap); font-weight: 600; }
h2 { font-size: 1rem; margin: 0 0 .5rem; font-weight: 600; color: var(--text-muted); }
.run-item { padding: .6rem .75rem; border-radius: var(--radius); cursor: pointer; margin-bottom: .25rem; border: 1px solid transparent; transition: background .12s, border-color .12s; }
.run-item:hover { background: var(--surface-2); }
.run-item.active { background: var(--accent-soft); border-color: var(--accent); }
.run-item .run-title { font-size: .85rem; font-weight: 500; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.run-item .run-meta { font-size: .7rem; color: var(--text-muted); margin-top: .15rem; }
.toolbar { display: flex; gap: .5rem; flex-wrap: wrap; margin-bottom: var(--gap); align-items: center; }
.toolbar input, .toolbar select { padding: .45rem .6rem; border: 1px solid var(--border); border-radius: var(--radius); background: var(--surface); color: var(--text); font-size: .85rem; }
.toolbar input { flex: 1; min-width: 180px; }
.badge { display: inline-block; padding: .15rem .45rem; border-radius: 999px; font-size: .7rem; font-weight: 600; }
.badge.ok { background: var(--ok-soft); color: var(--ok); }
.badge.err { background: var(--err-soft); color: var(--err); }
.badge.warn { background: var(--warn-soft); color: var(--warn); }
.badge.muted { background: var(--surface-2); color: var(--text-muted); }
table { width: 100%; border-collapse: collapse; font-size: .8rem; }
th, td { padding: .5rem .6rem; text-align: left; border-bottom: 1px solid var(--border); vertical-align: top; }
th { position: sticky; top: 0; background: var(--surface); font-weight: 600; color: var(--text-muted); font-size: .72rem; text-transform: uppercase; letter-spacing: .03em; }
tr { transition: background .1s; }
tr:hover { background: var(--surface-2); }
tr.fail { background: var(--err-soft); }
tr.fail:hover { background: var(--err-soft); filter: brightness(.97); }
.kind { font-family: var(--mono); font-size: .72rem; }
.name { max-width: 320px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.time { font-family: var(--mono); font-size: .7rem; color: var(--text-muted); white-space: nowrap; }
.empty { text-align: center; padding: 2rem; color: var(--text-muted); }
.stats { display: flex; gap: 1rem; margin-bottom: var(--gap); font-size: .8rem; flex-wrap: wrap; }
.stats span { color: var(--text-muted); }
.stats b { color: var(--text); }
</style>
</head>
<body>
<div class="app">
  <aside class="sidebar">
    <h1>agent-observability</h1>
    <input id="runFilter" placeholder="Filter runs…" style="width:100%;padding:.45rem .6rem;border:1px solid var(--border);border-radius:var(--radius);background:var(--surface);color:var(--text);font-size:.85rem;margin-bottom:.75rem;">
    <div id="runs"></div>
  </aside>
  <main class="main">
    <div class="stats" id="stats"></div>
    <div class="toolbar">
      <select id="kindFilter" aria-label="Filter by kind"><option value="">All kinds</option></select>
      <select id="statusFilter" aria-label="Filter by status"><option value="">All status</option><option value="fail">Failing (exit≠0)</option><option value="completed">Completed</option></select>
      <input id="search" placeholder="Search name / input…">
    </div>
    <div id="spans"></div>
  </main>
</div>
<script>
let allRuns=[], allSpans=[], activeRun=null;
async function loadRuns(){
  const r=await fetch('/api/runs?limit=1000'); allRuns=await r.json();
  renderRuns();
  if(allRuns.length) selectRun(allRuns[0].run_id);
}
function renderRuns(){
  const q=document.getElementById('runFilter').value.toLowerCase();
  const filtered=allRuns.filter(x=>(x.title||x.run_id).toLowerCase().includes(q));
  const d=document.getElementById('runs');
  d.innerHTML=filtered.map(x=>`<div class="run-item" data-id="${x.run_id}">
    <div class="run-title">${x.title||x.run_id}</div>
    <div class="run-meta">${x.source} · ${x.tool_calls} tools</div>
  </div>`).join('');
  d.querySelectorAll('.run-item').forEach(el=>{
    el.addEventListener('click',()=>selectRun(el.dataset.id));
  });
  if(activeRun) markActive();
}
function markActive(){
  document.querySelectorAll('.run-item').forEach(el=>{
    el.classList.toggle('active', el.dataset.id===activeRun);
  });
}
async function selectRun(id){
  activeRun=id;
  markActive();
  const t0=performance.now();
  const r=await fetch('/api/runs/'+encodeURIComponent(id)+'/spans');
  allSpans=await r.json();
  const fp=performance.now()-t0;
  const kinds=[...new Set(allSpans.map(s=>s.kind))].sort();
  const kf=document.getElementById('kindFilter');
  const cur=kf.value;
  kf.innerHTML='<option value="">All kinds</option>'+kinds.map(k=>`<option value="${k}">${k}</option>`).join('');
  kf.value=cur;
  renderSpans();
  const failing=allSpans.filter(s=>{const e=(s.attributes||{}).exit;return e!==null&&e!==undefined&&e!==0;}).length;
  document.getElementById('stats').innerHTML=`<span><b>${allSpans.length}</b> spans</span><span><b>${allSpans.filter(s=>s.kind==='tool_call').length}</b> tool calls</span><span><b style="color:var(--err)">${failing}</b> failing</span><span>first-paint <b>${fp.toFixed(1)}ms</b></span>`;
}
function isFail(s){ const e=(s.attributes||{}).exit; return s.kind==='tool_call' && e!==null && e!==undefined && e!==0; }
function renderSpans(){
  const kind=document.getElementById('kindFilter').value;
  const status=document.getElementById('statusFilter').value;
  const q=document.getElementById('search').value.toLowerCase();
  let filtered=allSpans.filter(s=>{
    if(kind && s.kind!==kind) return false;
    if(status==='fail' && !isFail(s)) return false;
    if(status==='completed' && s.status!=='completed') return false;
    if(q){ const hay=(s.name||'')+' '+JSON.stringify(s.input||'')+' '+JSON.stringify(s.output||''); if(!hay.toLowerCase().includes(q)) return false; }
    return true;
  });
  const tb=document.getElementById('spans');
  if(!filtered.length){ tb.innerHTML='<div class="empty">No spans match.</div>'; return; }
  tb.innerHTML='<table><thead><tr><th>Kind</th><th>Name</th><th>Status</th><th>Exit</th><th>Started</th></tr></thead><tbody>'+
    filtered.map(s=>{
      const fail=isFail(s);
      const exit=(s.attributes||{}).exit;
      return `<tr class="${fail?'fail':''}" data-span="${s.span_id}">
        <td class="kind">${s.kind}</td>
        <td class="name" title="${(s.name||'')}">${s.name||'—'}</td>
        <td><span class="badge ${s.status==='completed'?'ok':'muted'}">${s.status}</span></td>
        <td>${exit!==null&&exit!==undefined?`<span class="badge ${exit===0?'ok':'err'}">${exit}</span>`:'—'}</td>
        <td class="time">${s.started_at?new Date(s.started_at).toLocaleTimeString():'—'}</td>
      </tr>`;
    }).join('')+'</tbody></table>';
}
document.getElementById('runFilter').addEventListener('input',renderRuns);
document.getElementById('kindFilter').addEventListener('change',renderSpans);
document.getElementById('statusFilter').addEventListener('change',renderSpans);
document.getElementById('search').addEventListener('input',renderSpans);
loadRuns();
</script>
</body>
</html>
"""