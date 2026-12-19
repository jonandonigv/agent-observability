# agent-observability

Open-source, self-hostable observability for local coding agents. Prototype stage:
storage engine settled on SQLite by experiment; product choices remain open (see
[docs/recommendation.md](docs/recommendation.md)).

## What's here

- `src/ao/model.py` - normalized Run / Span / Event model (pydantic).
- `src/ao/adapters/` - parsers for OpenCode (tested on real sessions), Claude Code, Codex.
- `src/ao/storage/` - SQLite, DuckDB, Postgres backends.
- `src/ao/sync.py` - incremental sync + idempotent re-ingestion + redaction.
- `src/ao/cli.py` - `ingest`, `runs`, `view`, `watch`, `serve`, `export`.
- `src/ao/web.py` - FastAPI read-only dashboard (`serve`).
- `experiments/bench.py` - storage/query engine comparison.
- `docs/` - model spec, adapter notes, experiment results, recommendation, terminal/UI notes.
- `static/index.html` - offline/air-gapped dashboard fallback (`export`).

## Requirements

Python 3.11+ and the runtime deps:

```
pip install duckdb pydantic click rich fastapi uvicorn pg8000
```

## Quick start

```
PYTHONPATH=src python -m ao.cli ingest --source opencode --engine sqlite --path ao.db
PYTHONPATH=src python -m ao.cli runs --engine sqlite --path ao.db
```

Inspect one run as a tree:

```
PYTHONPATH=src python -m ao.cli view --engine sqlite --path ao.db --run <run_id>
```

Live-tail a run for a few seconds:

```
PYTHONPATH=src python -m ao.cli watch --engine sqlite --path ao.db --run <run_id> --seconds 5
```

Serve the read-only web dashboard (FastAPI):

```
PYTHONPATH=src python -m ao.cli serve --engine sqlite --path ao.db --port 8000
```

Export one run for the offline static dashboard:

```
PYTHONPATH=src python -m ao.cli export --engine sqlite --path ao.db --run <run_id> --out export.json
```

Storage engine is selectable per command via `--engine {sqlite,duckdb,postgres}` and
`--path`. SQLite is the recommended default (see docs/experiments.md and
docs/recommendation.md).

## Docs

- [docs/model.md](docs/model.md) - normalized model spec.
- [docs/adapters.md](docs/adapters.md) - adapter notes.
- [docs/experiments.md](docs/experiments.md) - storage/query benchmark.
- [docs/recommendation.md](docs/recommendation.md) - engine + deployment recommendation.
- [docs/terminal-interfaces.md](docs/terminal-interfaces.md) - terminal UI notes.
- [docs/web-dashboard.md](docs/web-dashboard.md) - web dashboard comparison.

## Branching & contributions

Current flow, reconstructed from the merged PRs:

- Feature branches `pr/*` carry one change each.
- They merge into `master` through pull requests (squash/merge commits as in PRs #1-#3).
- `master` is the integration and release line and is protected: direct pushes,
  force-pushes, and deletions are blocked; changes must land via PR with at least
  one approving review.
- `main` is a legacy long-lived branch kept for compatibility and is protected
  the same way.

`master` is the default branch. Open PRs against `master`.

## Product choices left to you

Primary audience, hosted vs self-host priority, UI scope, retention policy.
See [docs/recommendation.md](docs/recommendation.md).
EOF