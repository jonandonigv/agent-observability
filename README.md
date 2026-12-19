# agent-observability

Open-source, self-hostable observability for local coding agents. Prototype stage:
stack undecided until experiments settle it.

## What's here

- `src/ao/model.py` - normalized Run / Span / Event model (pydantic).
- `src/ao/adapters/` - parsers for OpenCode (tested on real sessions), Claude Code, Codex.
- `src/ao/storage/` - SQLite, DuckDB, Postgres backends.
- `src/ao/sync.py` - incremental sync + idempotent re-ingestion + redaction.
- `experiments/bench.py` - storage/query engine comparison.
- `docs/` - model spec, adapter notes, experiment results, recommendation.

## Quick start

```
pip install duckdb pydantic click rich fastapi uvicorn pg8000
PYTHONPATH=src python -m ao.cli ingest --source opencode --engine sqlite --path ao.db
PYTHONPATH=src python -m ao.cli runs --engine sqlite --path ao.db
```

## Product choices left to you

Primary audience, hosted vs self-host priority, UI scope, retention policy. See docs/recommendation.md.
EOF