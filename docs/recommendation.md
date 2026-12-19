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

# Product choices (decided)

## Primary audience
Decision: solo developers using local coding agents.
Rationale: single-file SQLite, no auth/roles, self-hostable; teams/enterprise need
Postgres + auth, which is a later phase.
Default: solo dev. Multi-user is opt-in via the Postgres backend.

## Hosted vs self-host priority
Decision: self-host first.
Rationale: zero-ops single binary + SQLite file; hosted/multi-user requires
Postgres and is deferred (see "When to revisit").
Default: self-host. Hosted deployment is a future phase.

## UI scope
Decision: CLI + web dashboard (both shipped).
Rationale: `view`/`watch` for terminal, FastAPI dashboard for browser; IDE extension
has no precedent in the codebase and is deferred.
Default: CLI + web dashboard. IDE extension is out of scope for v1.

## Retention policy and redaction strictness
Decision: retain all data by default; redact strictly before storage.
Rationale: single file owned by the user, trivial backup/reset; secrets are stripped
in adapters before reaching storage (idempotent re-ingest safe).
Default: no automatic expiry (manual cleanup by deleting the db file); strict
redaction of tokens/secrets in all adapters.
EOF