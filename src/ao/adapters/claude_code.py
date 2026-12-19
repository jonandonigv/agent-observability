"""Adapter for Claude Code session stores (~/.claude/projects).

Format reference: each session is a JSONL file where each line is an event:
  {"type":"user"|"assistant"|"system"|"summary", "uuid":..., "parentUuid":...,
   "sessionId":..., "timestamp":..., "cwd":..., "message":{...}, ...}
Assistant messages contain content blocks: text, tool_use, thinking.
Tool results arrive as tool_result blocks inside subsequent user messages.
"""

from __future__ import annotations
import json, os, glob
from typing import Iterable, Tuple, Dict, List
from ..model import Run, Span, Event, Source, Status, SpanKind, ms
from ..redact import Redactor
from .base import Adapter

DEFAULT_ROOT = os.path.expanduser("~/.claude/projects")

class ClaudeCodeAdapter(Adapter):
    source = "claude_code"

    def __init__(self, root: str = DEFAULT_ROOT, redactor: Redactor | None = None):
        self.root = root
        self.redactor = redactor or Redactor()

    def _session_files(self):
        if not os.path.isdir(self.root):
            return []
        out = []
        for dirpath, _, files in os.walk(self.root):
            for f in files:
                if f.endswith(".jsonl"):
                    out.append(os.path.join(dirpath, f))
        return out

    def discover(self) -> Iterable[str]:
        for p in self._session_files():
            yield os.path.splitext(os.path.basename(p))[0]

    def _find_file(self, source_run_id: str) -> str | None:
        for p in self._session_files():
            if os.path.splitext(os.path.basename(p))[0] == source_run_id:
                return p
        return None

    def parse(self, source_run_id: str) -> Tuple[Run, list[Span], list[Event]]:
        path = self._find_file(source_run_id)
        if path is None:
            raise FileNotFoundError(source_run_id)
        events_raw = []
        with open(path) as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    events_raw.append(json.loads(line))
                except json.JSONDecodeError:
                    continue

        project = None
        title = None
        started = None
        ended = None
        model = None
        provider = "anthropic"
        spans: list[Span] = []
        events: list[Event] = []
        tool_calls = 0
        tokens_in = tokens_out = 0
        cost = 0.0
        status = Status.COMPLETED

        # map tool_use id -> span id
        tool_span_ids: Dict[str, str] = {}

        for e in events_raw:
            ts = ms(e.get("timestamp"))
            if started is None or (ts is not None and ts < started):
                started = ts
            if ts is not None and (ended is None or ts > ended):
                ended = ts
            if project is None:
                project = e.get("cwd")
            etype = e.get("type")
            msg = e.get("message") or {}
            if etype == "summary":
                title = e.get("summary") or title
                continue
            if etype not in ("user", "assistant"):
                continue

            content = msg.get("content")
            blocks = content if isinstance(content, list) else ([{"type": "text", "text": content}] if isinstance(content, str) else [])

            if etype == "user":
                # text + tool_result
                text_parts = []
                for b in blocks:
                    if b.get("type") == "text":
                        text_parts.append(b.get("text", ""))
                    elif b.get("type") == "tool_result":
                        tool_use_id = b.get("tool_use_id")
                        out = b.get("content")
                        sid = tool_span_ids.get(tool_use_id)
                        if sid:
                            # attach output to existing tool span
                            for sp in spans:
                                if sp.span_id == sid:
                                    sp.output = self.redactor.obj(out)
                                    sp.status = Status.ERROR if b.get("is_error") else Status.COMPLETED
                                    sp.ended_at = ts or sp.ended_at
                        events.append(Event(
                            event_id=f"{e.get('uuid','')}:tool_result",
                            run_id=f"claude_code:{source_run_id}",
                            span_id=sid,
                            type="tool_result",
                            timestamp=ts,
                            payload=self.redactor.obj({"tool_use_id": tool_use_id, "content": out, "is_error": b.get("is_error")}),
                        ).finalize())
                text = "\n".join(text_parts).strip()
                if text:
                    span = Span(
                        span_id=f"{source_run_id}:{e.get('uuid','')}",
                        run_id=f"claude_code:{source_run_id}",
                        kind=SpanKind.USER_MESSAGE,
                        name="user",
                        started_at=ts,
                        ended_at=ts,
                        status=Status.COMPLETED,
                        input=self.redactor.obj({"text": text}),
                    ).finalize()
                    spans.append(span)
                    events.append(Event(
                        event_id=f"{e.get('uuid','')}:user",
                        run_id=f"claude_code:{source_run_id}",
                        span_id=span.span_id,
                        type="user_message",
                        timestamp=ts,
                        payload=self.redactor.obj({"text": text}),
                    ).finalize())

            elif etype == "assistant":
                m = msg.get("model")
                if m and model is None:
                    model = m
                usage = msg.get("usage") or {}
                tokens_in += usage.get("input_tokens", 0) or 0
                tokens_out += usage.get("output_tokens", 0) or 0
                text_parts = []
                thinking_parts = []
                for b in blocks:
                    if b.get("type") == "text":
                        text_parts.append(b.get("text", ""))
                    elif b.get("type") == "thinking":
                        thinking_parts.append(b.get("thinking", ""))
                    elif b.get("type") == "tool_use":
                        tool_calls += 1
                        tid = b.get("id")
                        sid = f"{source_run_id}:{tid}"
                        tool_span_ids[tid] = sid
                        span = Span(
                            span_id=sid,
                            run_id=f"claude_code:{source_run_id}",
                            kind=SpanKind.TOOL_CALL,
                            name=b.get("name"),
                            started_at=ts,
                            ended_at=ts,
                            status=Status.RUNNING,
                            input=self.redactor.obj(b.get("input")),
                            attributes={"tool": b.get("name"), "id": tid},
                        ).finalize()
                        spans.append(span)
                        events.append(Event(
                            event_id=f"{tid}:tool_use",
                            run_id=f"claude_code:{source_run_id}",
                            span_id=sid,
                            type="tool_call",
                            timestamp=ts,
                            payload=self.redactor.obj({"tool": b.get("name"), "input": b.get("input")}),
                        ).finalize())
                full_text = "\n".join(text_parts).strip()
                if full_text:
                    span = Span(
                        span_id=f"{source_run_id}:{e.get('uuid','')}:assistant",
                        run_id=f"claude_code:{source_run_id}",
                        kind=SpanKind.ASSISTANT_MESSAGE,
                        name="assistant",
                        started_at=ts,
                        ended_at=ts,
                        status=Status.COMPLETED,
                        output=self.redactor.obj({"text": full_text}),
                        attributes={"model": model},
                    ).finalize()
                    spans.append(span)
                if thinking_parts:
                    span = Span(
                        span_id=f"{source_run_id}:{e.get('uuid','')}:reasoning",
                        run_id=f"claude_code:{source_run_id}",
                        kind=SpanKind.REASONING,
                        name="thinking",
                        started_at=ts,
                        ended_at=ts,
                        status=Status.COMPLETED,
                        output=self.redactor.obj({"text": "\n".join(thinking_parts)}),
                    ).finalize()
                    spans.append(span)

        run_id = f"claude_code:{source_run_id}"
        for sp in spans:
            sp.run_id = run_id
        for ev in events:
            ev.run_id = run_id

        run = Run(
            run_id=run_id,
            source=Source.CLAUDE_CODE,
            source_run_id=source_run_id,
            project=project,
            title=title or os.path.basename(path),
            started_at=started,
            ended_at=ended,
            status=status,
            model=model,
            provider=provider,
            tokens_input=tokens_in,
            tokens_output=tokens_out,
            tool_calls=tool_calls,
            metadata={"path": path},
        ).finalize()
        return run, spans, events
