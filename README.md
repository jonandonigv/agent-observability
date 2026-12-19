# agent-observability

[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)]()
[![License](https://img.shields.io/badge/license-TBD-lightgrey)]()

Open-source, self-hostable observability for local coding agents. Ingests
sessions from OpenCode, Claude Code, and Codex into a normalized
Run/Span/Event model, stores them in SQLite, and serves a read-only web
dashboard for inspecting what your agent actually did.

![Dashboard](docs/images/dashboard.png)

## Features

- **Normalized model:** Run / Span / Event with content-hash idempotency.
- **Adapters:** OpenCode (tested on real sessions), Claude Code, Codex.
- **Storage:** SQLite (default), DuckDB, Postgres. Selectable per command.
- **CLI:** `ingest`, `runs`, `view`, `watch`, `serve`, `export`.
- **Web dashboard:** sortable span table, filter by kind/status, search, dark mode.
- **Redaction:** secrets stripped in adapters before storage.
- **Incremental sync:** re-ingest is idempotent (content-hash dedup).

## Quick start

```bash
# 1. Clone and install
git clone https://github.com/jonandonigv/agent-observability.git
cd agent-observability
pip install -e ".[dev]"

# 2. Ingest your agent sessions
PYTHONPATH=src python -m ao.cli ingest --source opencode --engine sqlite --path ao.db

# 3. Serve the dashboard
PYTHONPATH=src python -m ao.cli serve --engine sqlite --path ao.db --port 8000
```

Open http://127.0.0.1:8000.

## CLI reference

| Command | Description |
|---------|-------------|
| `ingest` | Parse agent sessions and store spans |
| `runs` | List runs with token counts |
| `view` | Render a run as a tree |
| `watch` | Live-tail a run |
| `serve` | Start the web dashboard |
| `export` | Export one run as JSON |

## Architecture

```
src/ao/
  model.py          Normalized Run/Span/Event (pydantic)
  adapters/         OpenCode, Claude Code, Codex parsers
  storage/          SQLite, DuckDB, Postgres backends
  sync.py           Incremental sync + redaction
  cli.py            Click CLI
  web.py            FastAPI dashboard (single HTML page)
static/             Offline dashboard fallback
docs/               Model spec, adapter notes, experiments
```

## Storage

SQLite is the recommended default (fastest ingest and query, zero ops).
DuckDB and Postgres are available for analytics-heavy or multi-user setups.

## Docs

- [Model spec](docs/model.md)
- [Adapter notes](docs/adapters.md)
- [Experiment results](docs/experiments.md)
- [Storage recommendation](docs/recommendation.md)
- [Terminal interfaces](docs/terminal-interfaces.md)
- [Web dashboard](docs/web-dashboard.md)

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

License not yet chosen. See [LICENSE](LICENSE) (placeholder).