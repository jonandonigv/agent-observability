# Normalized model

## Run
One agent session. Fields: run_id (`source:source_run_id`), source, source_run_id,
project, title, started_at/ended_at (ms epoch), status, parent_run_id (sub-agents),
model, provider, token counts, cost, tool_calls, files_changed, additions, deletions,
metadata, content_hash.

## Span
Nested unit of work inside a run. Fields: span_id, run_id, parent_span_id, kind
(user_message, assistant_message, reasoning, tool_call, patch, step, subagent, other),
name, started_at/ended_at, status, input, output (redacted), attributes, content_hash.

## Event
Granular timeline entry. Fields: event_id, run_id, span_id, type, timestamp, payload
(redacted), content_hash.

## Idempotency
Every record carries `content_hash` = sha256 of all other fields. Storage upserts
skip writes when the stored hash matches, so re-ingesting identical source state is
a no-op. Sync state additionally tracks per-run hash + span count to skip parsing
work when nothing changed.
EOF