"""Adapter for OpenCode's local file store (~/.local/share/opencode/storage)."""

from __future__ import annotations
import json, os, glob
from typing import Iterable, Tuple
from ..model import Run, Span, Event, Source, Status, SpanKind, ms
from ..redact import Redactor
from .base import Adapter

DEFAULT_ROOT = os.path.expanduser("~/.local/share/opencode/storage")

class OpenCodeAdapter(Adapter):
    source = "opencode"

    def __init__(self, root: str = DEFAULT_ROOT, redactor: Redactor | None = None):
        self.root = root
        self.redactor = redactor or Redactor()

    def discover(self) -> Iterable[str]:
        sess_dir = os.path.join(self.root, "session")
        if not os.path.isdir(sess_dir):
            return []
        for proj in os.listdir(sess_dir):
            p = os.path.join(sess_dir, proj)
            if not os.path.isdir(p):
                continue
            for f in os.listdir(p):
                if f.endswith(".json"):
                    yield f[:-5]

    def _read_json(self, path):
        with open(path) as fh:
            return json.load(fh)

    def parse(self, source_run_id: str) -> Tuple[Run, list[Span], list[Event]]:
        # find session file
        sess_path = None
        sess_dir = os.path.join(self.root, "session")
        for proj in os.listdir(sess_dir):
            cand = os.path.join(sess_dir, proj, source_run_id + ".json")
            if os.path.exists(cand):
                sess_path = cand
                break
        if sess_path is None:
            raise FileNotFoundError(source_run_id)
        s = self._read_json(sess_path)

        # project name
        project = s.get("directory")
        title = s.get("title")
        parent = s.get("parentID")
        created = ms(s.get("time", {}).get("created"))
        updated = ms(s.get("time", {}).get("updated"))

        # aggregate message data
        msg_dir = os.path.join(self.root, "message", source_run_id)
        messages = []
        if os.path.isdir(msg_dir):
            for f in sorted(os.listdir(msg_dir)):
                if f.endswith(".json"):
                    messages.append(self._read_json(os.path.join(msg_dir, f)))

        tokens_in = tokens_out = tokens_reason = cache_read = cache_write = 0
        cost = 0.0
        tool_calls = 0
        files_changed = 0
        additions = 0
        deletions = 0
        spans: list[Span] = []
        events: list[Event] = []
        status = Status.COMPLETED

        # model from first assistant msg
        model = None
        provider = None

        for m in messages:
            mid = m["id"]
            role = m.get("role")
            created_m = ms(m.get("time", {}).get("created"))
            # assistant summary tokens
            if role == "assistant":
                # step-finish parts carry tokens; sum later
                pass
            # parts
            part_dir = os.path.join(self.root, "part", mid)
            parts = []
            if os.path.isdir(part_dir):
                for f in sorted(os.listdir(part_dir)):
                    if f.endswith(".json"):
                        parts.append(self._read_json(os.path.join(part_dir, f)))

            if role == "user":
                # text parts
                text = ""
                for p in parts:
                    if p.get("type") == "text":
                        text += (p.get("text") or "") + "\n"
                text = text.strip()
                span = Span(
                    span_id=f"{source_run_id}:{mid}",
                    run_id=source_run_id,
                    kind=SpanKind.USER_MESSAGE,
                    name="user",
                    started_at=created_m,
                    ended_at=created_m,
                    status=Status.COMPLETED,
                    input=self.redactor.obj({"text": text}),
                    attributes={"agent": m.get("agent"), "model": m.get("model")},
                ).finalize()
                spans.append(span)
                events.append(Event(
                    event_id=f"{mid}:user",
                    run_id=source_run_id,
                    span_id=span.span_id,
                    type="user_message",
                    timestamp=created_m,
                    payload=self.redactor.obj({"text": text}),
                ).finalize())

            elif role == "assistant":
                mod = m.get("model") or {}
                if model is None:
                    model = mod.get("modelID")
                    provider = mod.get("providerID")
                # collect text/reasoning
                text_parts = []
                reasoning_parts = []
                for p in parts:
                    t = p.get("type")
                    if t == "text":
                        text_parts.append(p.get("text") or "")
                    elif t == "reasoning":
                        reasoning_parts.append(p.get("text") or "")
                    elif t == "tool":
                        tool_calls += 1
                        st = p.get("state", {})
                        inp = st.get("input")
                        out = st.get("output")
                        tstart = ms(st.get("time", {}).get("start"))
                        tend = ms(st.get("time", {}).get("end"))
                        tool_name = p.get("tool")
                        span = Span(
                            span_id=f"{source_run_id}:{p['id']}",
                            run_id=source_run_id,
                            kind=SpanKind.TOOL_CALL,
                            name=tool_name,
                            started_at=tstart or created_m,
                            ended_at=tend,
                            status=Status.COMPLETED if st.get("status") == "completed" else Status.UNKNOWN,
                            input=self.redactor.obj(inp),
                            output=self.redactor.obj(out),
                            attributes={
                                "tool": tool_name,
                                "callID": p.get("callID"),
                                "exit": (st.get("metadata") or {}).get("exit"),
                                "title": st.get("title"),
                            },
                        ).finalize()
                        spans.append(span)
                        events.append(Event(
                            event_id=f"{p['id']}:tool",
                            run_id=source_run_id,
                            span_id=span.span_id,
                            type="tool_call",
                            timestamp=tstart or created_m,
                            payload=self.redactor.obj({"tool": tool_name, "input": inp, "output": out}),
                        ).finalize())
                    elif t == "patch":
                        files_changed += len(p.get("files", []) or [])
                        span = Span(
                            span_id=f"{source_run_id}:{p['id']}",
                            run_id=source_run_id,
                            kind=SpanKind.PATCH,
                            name="patch",
                            started_at=created_m,
                            ended_at=created_m,
                            status=Status.COMPLETED,
                            attributes={"files": p.get("files")},
                        ).finalize()
                        spans.append(span)
                    elif t == "step-finish":
                        tok = p.get("tokens", {}) or {}
                        tokens_in += tok.get("input", 0) or 0
                        tokens_out += tok.get("output", 0) or 0
                        tokens_reason += tok.get("reasoning", 0) or 0
                        c = tok.get("cache", {}) or {}
                        cache_read += c.get("read", 0) or 0
                        cache_write += c.get("write", 0) or 0
                        cost += p.get("cost", 0) or 0
                    elif t == "step-start":
                        span = Span(
                            span_id=f"{source_run_id}:{p['id']}",
                            run_id=source_run_id,
                            kind=SpanKind.STEP,
                            name="step",
                            started_at=created_m,
                            ended_at=created_m,
                            status=Status.COMPLETED,
                        ).finalize()
                        spans.append(span)

                # assistant message span (aggregated text)
                full_text = "\n".join(text_parts).strip()
                if full_text or reasoning_parts:
                    span = Span(
                        span_id=f"{source_run_id}:{mid}:assistant",
                        run_id=source_run_id,
                        kind=SpanKind.ASSISTANT_MESSAGE,
                        name="assistant",
                        started_at=created_m,
                        ended_at=created_m,
                        status=Status.COMPLETED,
                        output=self.redactor.obj({"text": full_text}),
                        attributes={"model": model, "provider": provider},
                    ).finalize()
                    spans.append(span)
                    if reasoning_parts:
                        rspan = Span(
                            span_id=f"{source_run_id}:{mid}:reasoning",
                            run_id=source_run_id,
                            kind=SpanKind.REASONING,
                            name="reasoning",
                            started_at=created_m,
                            ended_at=created_m,
                            status=Status.COMPLETED,
                            output=self.redactor.obj({"text": "\n".join(reasoning_parts)}),
                        ).finalize()
                        spans.append(rspan)

        # summary from session
        summ = s.get("summary") or {}
        additions = summ.get("additions", additions) or additions
        deletions = summ.get("deletions", deletions) or deletions
        files_changed = summ.get("files", files_changed) or files_changed

        run = Run(
            run_id=f"opencode:{source_run_id}",
            source=Source.OPENCODE,
            source_run_id=source_run_id,
            project=project,
            title=title,
            started_at=created,
            ended_at=updated,
            status=status,
            parent_run_id=f"opencode:{parent}" if parent else None,
            model=model,
            provider=provider,
            tokens_input=tokens_in,
            tokens_output=tokens_out,
            tokens_reasoning=tokens_reason,
            tokens_cache_read=cache_read,
            tokens_cache_write=cache_write,
            cost=cost,
            tool_calls=tool_calls,
            files_changed=files_changed,
            additions=additions,
            deletions=deletions,
            metadata={"version": s.get("version"), "slug": s.get("slug")},
        ).finalize()

        # fix run_id references in spans/events (currently using source_run_id as run_id)
        for sp in spans:
            sp.run_id = run.run_id
        for ev in events:
            ev.run_id = run.run_id
        # span_ids already include source_run_id; make run-scoped not needed

        return run, spans, events
