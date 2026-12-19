"""Redaction helpers applied to payloads before storage."""

from __future__ import annotations
import re
from typing import Any

DEFAULT_PATTERNS = [
    (re.compile(r"(?i)(api[_-]?key|secret|token|password|passwd|pwd)\s*[:=]\s*['\"]?([A-Za-z0-9_\-\.]{8,})"), r"\1=<REDACTED>"),
    (re.compile(r"sk-[A-Za-z0-9]{20,}"), "<REDACTED_OPENAI_KEY>"),
    (re.compile(r"ghp_[A-Za-z0-9]{30,}"), "<REDACTED_GH_TOKEN>"),
    (re.compile(r"AKIA[0-9A-Z]{16}"), "<REDACTED_AWS_KEY>"),
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "<REDACTED_EMAIL>"),
    (re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"), "<REDACTED_IP>"),
]

class Redactor:
    def __init__(self, patterns=None, extra=None):
        self.patterns = list(patterns or DEFAULT_PATTERNS)
        if extra:
            for p in extra:
                self.patterns.append((re.compile(p), "<REDACTED>"))

    def text(self, s: str) -> str:
        if not isinstance(s, str):
            return s
        out = s
        for rx, repl in self.patterns:
            out = rx.sub(repl, out)
        return out

    def obj(self, o: Any, depth: int = 0) -> Any:
        if depth > 20:
            return "<TRUNCATED>"
        if isinstance(o, str):
            return self.text(o)
        if isinstance(o, dict):
            return {k: self.obj(v, depth+1) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [self.obj(x, depth+1) for x in o]
        return o
