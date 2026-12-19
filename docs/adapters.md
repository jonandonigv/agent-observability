# Adapters

## OpenCode (tested)
Reads `~/.local/share/opencode/storage/{session,message,part}`. Parses sessions,
messages, parts (text, reasoning, tool, patch, step-start, step-finish). Aggregates
tokens/cost from step-finish parts. Redacts payloads. 35 real sessions ingested
cleanly (8001 spans, 2187 events).

## Claude Code (synthetic fixture only)
Reads `~/.claude/projects/**/*.jsonl`. Handles user/assistant/summary events,
text/thinking/tool_use blocks, tool_result attachment, usage tokens. No real
session store present on this machine; validated on a synthetic fixture.

## Codex (synthetic fixture only)
Reads `~/.codex/sessions/**/*.jsonl`. Handles session_meta, turn_context,
response_item (message, function_call, function_call_output, reasoning), event_msg.
No real session store present on this machine; validated on a synthetic fixture.

## Redaction
`Redactor` applies regex patterns for API keys, tokens, emails, IPs, and AWS/GitHub
secrets. Applied in every adapter before records are returned, so storage never
sees raw secrets.

## Incremental sync
`SyncState` persists per-run hash + span count. `sync_adapter` discovers, parses,
and upserts; skips unchanged runs. Re-running is idempotent (verified: 35/35
skipped on second pass).
EOF