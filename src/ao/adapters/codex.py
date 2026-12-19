"""Adapter for Codex session stores (~/.codex/sessions).

Format reference: JSONL with records:
  {"type":"session_meta","payload":{"id":...,"timestamp":...,"cwd":...,"model":...}}
  {"type":"response_item","payload":{"type":"message"|"function_call"|"function_call_output"|"reasoning",...}}
  {"type":"event_msg","payload":{"type":"task_started"|"task_complete"|"agent_reasoning",...}}
  {"type":"turn_context","payload":{...}}
"""

from __future__ import annotations
import json, os
from typing import Iterable, Tuple
from ..model import Run, Span, Event, Source, Status, SpanKind, ms
from ..redact import Redactor
from .base import Adapter

DEFAULT_ROOT = os.path.expanduser("~/.codex/sessions")

class CodexAdapter(Adapter):
    source = "codex"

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
        raws = []
        with open(path) as fh:
            for line in fh:
                line=line.strip()
                if not line: continue
                try:
                    raws.append(json.loads(line))
                except json.JSONDecodeError:
                    continue

        project=None; title=None; started=None; ended=None; model=None
        provider="openai"
        session_id=source_run_id
        spans=[]; events=[]; tool_calls=0
        tokens_in=tokens_out=0; cost=0.0; status=Status.COMPLETED
        run_id=f"codex:{source_run_id}"
        tool_span_map={}

        for r in raws:
            ts = ms(r.get("timestamp"))
            if ts is not None:
                if started is None or ts<started: started=ts
                if ended is None or ts>ended: ended=ts
            t = r.get("type")
            payload = r.get("payload") or {}
            if t == "session_meta":
                session_id = payload.get("id", session_id)
                project = payload.get("cwd", project)
                model = payload.get("model", model)
                started = ms(payload.get("timestamp")) or started
                continue
            if t == "turn_context":
                if model is None:
                    model = payload.get("model")
                continue
            if t == "response_item":
                ptype = payload.get("type")
                if ptype == "message":
                    role = payload.get("role")
                    content = payload.get("content")
                    text = ""
                    if isinstance(content, list):
                        for c in content:
                            if isinstance(c, dict):
                                text += c.get("text", "") or c.get("output_text", "") or ""
                    elif isinstance(content, str):
                        text = content
                    text = text.strip()
                    kind = SpanKind.USER_MESSAGE if role in ("user","system") else SpanKind.ASSISTANT_MESSAGE
                    ek = "user_message" if role in ("user","system") else "assistant_message"
                    sid = f"{source_run_id}:{payload.get('id', r.get('id',''))}"
                    span = Span(
                        span_id=sid,
                        run_id=run_id,
                        kind=kind,
                        name=role,
                        started_at=ts,
                        ended_at=ts,
                        status=Status.COMPLETED,
                        input=self.redactor.obj({"text": text}) if role in ("user","system") else None,
                        output=self.redactor.obj({"text": text}) if role not in ("user","system") else None,
                        attributes={"model": model},
                    ).finalize()
                    spans.append(span)
                    events.append(Event(
                        event_id=f"{sid}:{ek}",
                        run_id=run_id,
                        span_id=sid,
                        type=ek,
                        timestamp=ts,
                        payload=self.redactor.obj({"role": role, "text": text}),
                    ).finalize())
                elif ptype == "function_call":
                    tool_calls += 1
                    cid = payload.get("call_id") or payload.get("id")
                    sid = f"{source_run_id}:{cid}"
                    tool_span_map[cid] = sid
                    args = payload.get("arguments")
                    try:
                        args = json.loads(args) if isinstance(args, str) else args
                    except Exception:
                        pass
                    span = Span(
                        span_id=sid,
                        run_id=run_id,
                        kind=SpanKind.TOOL_CALL,
                        name=payload.get("name"),
                        started_at=ts,
                        ended_at=ts,
                        status=Status.RUNNING,
                        input=self.redactor.obj(args),
                        attributes={"tool": payload.get("name"), "call_id": cid},
                    ).finalize()
                    spans.append(span)
                    events.append(Event(
                        event_id=f"{sid}:call",
                        run_id=run_id,
                        span_id=sid,
                        type="tool_call",
                        timestamp=ts,
                        payload=self.redactor.obj({"tool": payload.get("name"), "arguments": args}),
                    ).finalize())
                elif ptype == "function_call_output":
                    cid = payload.get("call_id")
                    sid = tool_span_map.get(cid, f"{source_run_id}:{cid}")
                    out = payload.get("output")
                    for sp in spans:
                        if sp.span_id == sid:
                            sp.output = self.redactor.obj(out)
                            sp.status = Status.COMPLETED
                            sp.ended_at = ts or sp.ended_at
                elif ptype == "reasoning":
                    text = payload.get("text") or payload.get("summary") or ""
                    if isinstance(text, list):
                        text = "\n".join(str(x) for x in text)
                    span = Span(
                        span_id=f"{source_run_id}:{payload.get('id', '')}",
                        run_id=run_id,
                        kind=SpanKind.REASONING,
                        name="reasoning",
                        started_at=ts,
                        ended_at=ts,
                        status=Status.COMPLETED,
                        output=self.redactor.obj({"text": text}),
                    ).finalize()
                    spans.append(span)
            elif t == "event_msg":
                et = payload.get("type")
                if et == "task_complete":
                    status = Status.COMPLETED
                elif et == "task_started":
                    status = Status.RUNNING

        run = Run(
            run_id=run_id,
            source=Source.CODEX,
            source_run_id=session_id,
            project=project,
            title=title or os.path.basename(path),
            started_at=started,
            ended_at=ended,
            status=status,
            model=model,
            provider=provider,
            tool_calls=tool_calls,
            tokens_input=tokens_in,
            tokens_output=tokens_out,
            metadata={"path": path},
        ).finalize()
        for sp in spans:
            sp.run_id = run.run_id
        for ev in events:
            ev.run_id = run.run_id
        return run, spans, events
