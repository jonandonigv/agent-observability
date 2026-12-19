"""Read-only web dashboard (FastAPI)."""

from __future__ import annotations
from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
import time
import os
import pathlib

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

    @app.get("/proto/a", response_class=HTMLResponse)
    def proto_a():
        p = pathlib.Path(__file__).resolve().parents[2] / "prototypes" / "a-tokens.html"
        return HTMLResponse(p.read_text())

    @app.get("/proto/b", response_class=HTMLResponse)
    def proto_b():
        p = pathlib.Path(__file__).resolve().parents[2] / "prototypes" / "b-pico.html"
        return HTMLResponse(p.read_text())

    return app

_proto_a = pathlib.Path(__file__).resolve().parents[2] / "prototypes" / "a-tokens.html"
INDEX_HTML = _proto_a.read_text() if _proto_a.exists() else "<h1>ao</h1>"
EOF