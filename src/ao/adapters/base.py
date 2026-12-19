"""Base adapter interface."""

from __future__ import annotations
from abc import ABC, abstractmethod
from typing import Iterable, Tuple
from ..model import Run, Span, Event

class Adapter(ABC):
    source: str

    @abstractmethod
    def discover(self) -> Iterable[str]:
        """Yield source run ids (or file paths) available locally."""

    @abstractmethod
    def parse(self, source_run_id: str) -> Tuple[Run, list[Span], list[Event]]:
        """Parse one source run into normalized records."""

    def sync_state_key(self, source_run_id: str) -> str:
        return f"{self.source}:{source_run_id}"
