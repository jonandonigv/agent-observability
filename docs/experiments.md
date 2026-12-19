# Storage/query engine comparison

Dataset: 35 OpenCode sessions, 8001 spans, 2187 events (real local data).

| Engine   | Ingest (s) | Re-ingest (s) | Re-ingest skipped | list_runs (s) | spans 5 runs (s) | Ops |
|----------|-----------:|--------------:|------------------:|--------------:|-----------------:|-----|
| SQLite   | 1.43       | 0.84          | 35/35             | 0.0003        | 0.0178           | single file, zero deps |
| DuckDB   | 5.63       | 0.88          | 35/35             | 0.0019        | 0.0144           | single file, pip install |
| Postgres | 4.45       | 0.85          | 35/35             | 0.0022        | 0.0413           | server process, roles, backups |

Parse fidelity: all three engines stored identical counts (35 runs, 8001 spans,
2187 events) -> correctness equal.

Correctness of idempotency: all three re-ingest passes skipped 35/35 runs and
left counts unchanged.
EOF