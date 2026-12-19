"""Normalized observability model for agent runs.

A Run groups one agent session. Spans are nested units of work (messages,
tool calls, reasoning, patches, sub-agent invocations). Events are granular
timeline entries. Every record carries a content_hash so re-ingestion is
idempotent: same source state -> same hash -> upsert no-op.
"""

from __future__ import annotations
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional
from pydantic import BaseModel, Field
import hashlib, json


class Source(str, Enum):
    CLAUDE_CODE = "claude_code"
    CODEX = "codex"
    OPENCODE = "opencode"


class Status(str, Enum):
    RUNNING = "running"
    COMPLETED = "completed"
    ABORTED = "aborted"
    ERROR = "error"
    UNKNOWN = "unknown"


class SpanKind(str, Enum):
    USER_MESSAGE = "user_message"
    ASSISTANT_MESSAGE = "assistant_message"
    REASONING = "reasoning"
    TOOL_CALL = "tool_call"
    PATCH = "patch"
    STEP = "step"
    SUBAGENT = "subagent"
    OTHER = "other"


class Run(BaseModel):
    run_id: str
    source: Source
    source_run_id: str
    project: Optional[str] = None
    title: Optional[str] = None
    started_at: Optional[int] = None  # ms epoch
    ended_at: Optional[int] = None
    status: Status = Status.UNKNOWN
    parent_run_id: Optional[str] = None
    model: Optional[str] = None
    provider: Optional[str] = None
    tokens_input: int = 0
    tokens_output: int = 0
    tokens_reasoning: int = 0
    tokens_cache_read: int = 0
    tokens_cache_write: int = 0
    cost: float = 0.0
    tool_calls: int = 0
    files_changed: int = 0
    additions: int = 0
    deletions: int = 0
    metadata: dict[str, Any] = Field(default_factory=dict)
    content_hash: str = ""

    def compute_hash(self) -> str:
        d = self.model_dump(exclude={"content_hash"})
        return hashlib.sha256(json.dumps(d, sort_keys=True, default=str).encode()).hexdigest()

    def finalize(self) -> "Run":
        self.content_hash = self.compute_hash()
        return self


class Span(BaseModel):
    span_id: str
    run_id: str
    parent_span_id: Optional[str] = None
    kind: SpanKind = SpanKind.OTHER
    name: Optional[str] = None
    started_at: Optional[int] = None
    ended_at: Optional[int] = None
    status: Status = Status.UNKNOWN
    input: Optional[Any] = None
    output: Optional[Any] = None
    attributes: dict[str, Any] = Field(default_factory=dict)
    content_hash: str = ""

    def compute_hash(self) -> str:
        d = self.model_dump(exclude={"content_hash"})
        return hashlib.sha256(json.dumps(d, sort_keys=True, default=str).encode()).hexdigest()

    def finalize(self) -> "Span":
        self.content_hash = self.compute_hash()
        return self


class Event(BaseModel):
    event_id: str
    run_id: str
    span_id: Optional[str] = None
    type: str
    timestamp: Optional[int] = None
    payload: Optional[Any] = None
    content_hash: str = ""

    def compute_hash(self) -> str:
        d = self.model_dump(exclude={"content_hash"})
        return hashlib.sha256(json.dumps(d, sort_keys=True, default=str).encode()).hexdigest()

    def finalize(self) -> "Event":
        self.content_hash = self.compute_hash()
        return self


def ms(ts) -> Optional[int]:
    """Normalize a timestamp (ms, sec, iso string, or datetime) to ms epoch."""
    if ts is None:
        return None
    if isinstance(ts, bool):
        return None
    if isinstance(ts, (int, float)):
        # heuristic: seconds vs ms
        if ts < 10**12:
            return int(ts * 1000)
        return int(ts)
    if isinstance(ts, str):
        try:
            dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
            return int(dt.timestamp() * 1000)
        except ValueError:
            return None
    if isinstance(ts, datetime):
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        return int(ts.timestamp() * 1000)
    return None