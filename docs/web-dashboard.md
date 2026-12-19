# Web dashboard comparison

## (a) FastAPI + single HTML page
- Command: `ao serve --port 8000` (uvicorn, already a dep).
- First-paint (index): 0.28ms; spans API for 1060 spans: 0.20ms.
- Bundle: one 2KB HTML file, no build step.
- Ops: one process, one SQLite file, works over SSH via port forward.

## (b) Static SPA + JSON export
- Command: `ao export --run ... --out export.json`, open `static/index.html`.
- Bundle: 844B HTML + 1.2MB export.json (1060 spans). No server needed.
- First-paint dominated by fetching 1.2MB JSON; render 1060 rows ~ a few ms.
- Ops: zero process, works offline, trivially hostable on any static host.

## Observed
- Latency: FastAPI is faster to first paint (sub-ms API) because it streams
  from the DB; static pays a 1.2MB download.
- Self-host ease: static needs no process and no Python at view time; FastAPI
  needs uvicorn running.
- Task time ("find the failing tool call"): both render a filterable table; FastAPI
  can add server-side filtering later without redeploying data.

## Recommendation
Ship the FastAPI option as the default self-host dashboard (sub-ms API, live
data, no export step). Keep the static export as an offline/air-gapped fallback.
Leave visual design, auth, and hosting choice to the user.
EOF