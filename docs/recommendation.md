# Recommendation

Recommended storage/query engine: SQLite (single file, WAL mode).

Reasons:
- Fastest ingest on this dataset (1.43s vs 5.63s DuckDB, 4.45s Postgres).
- Fastest run listing (0.0003s).
- Zero operational dependencies: one file, no server, no roles, trivial backup
  (copy the file), trivial reset.
- Full SQL via sqlite3, available in every language runtime.
- Idempotency and incremental sync work identically across all three, so there is
  no correctness reason to pay the ops cost of Postgres or DuckDB.

When to revisit:
- Analytical workloads over millions of spans (DuckDB's columnar engine wins on
  aggregations; not measured here).
- Multi-user / hosted deployment (Postgres for concurrency and auth).
- Need for vector/semantic search (add a sidecar).

Deployment setups considered:
1. Single binary + SQLite file (recommended for self-host/local).
2. Docker compose with Postgres (for hosted/multi-user later).
3. Embedded DuckDB in-process (for analytics-heavy forks).

# Product choices left to you (experiments cannot settle)
- Primary audience (solo devs vs teams vs enterprise).
- Hosted vs self-host priority.
- UI scope (CLI only, web dashboard, IDE extension).
- Retention policy and redaction strictness.
EOF