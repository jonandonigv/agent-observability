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
<html><head><meta charset=utf-8><title>ao</title>
<style>body{font-family:system-ui;margin:2rem}table{border-collapse:collapse;width:100%}td,th{border:1px solid #ddd;padding:.4rem}tr.err{background:#fee}</style>
</head><body>
<h1>agent-observability</h1>
<div id=runs></div>
<div id=spans></div>
<script>
async function loadRuns(){
  const r=await fetch('/api/runs'); const runs=await r.json();
  const d=document.getElementById('runs');
  d.innerHTML='<h2>Runs</h2><ul>'+runs.map((x,i)=>'<li><a href="#" data-i="'+i+'">'+x.run_id+' - '+(x.title||'')+'</a></li>').join('')+'</ul>';
  d.querySelectorAll('a[data-i]').forEach(a=>{
    const x=runs[+a.dataset.i];
    a.addEventListener('click',e=>{e.preventDefault();loadSpans(x.run_id);});
  });
}
async function loadSpans(id){
  const t0=performance.now();
  const r=await fetch('/api/runs/'+encodeURIComponent(id)+'/spans'); const spans=await r.json();
  const fp=performance.now()-t0;
  const tb=document.getElementById('spans');
  tb.innerHTML='<h2>Spans ('+spans.length+') first-paint '+fp.toFixed(1)+'ms</h2><table><tr><th>kind</th><th>name</th><th>status</th><th>time</th></tr>'+
    spans.map(s=>'<tr class="'+(s.status==='error'?'err':'')+'"><td>'+s.kind+'</td><td>'+(s.name||'')+'</td><td>'+s.status+'</td><td>'+s.started_at+'</td></tr>').join('')+'</table>';
}
loadRuns();
</script></body></html>
"""
