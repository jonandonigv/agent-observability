"""Incremental sync orchestration."""

from __future__ import annotations
import json, os, time
from typing import Callable
from .model import Run, Span, Event
from .adapters.base import Adapter
from .storage.base import Storage

class SyncState:
    def __init__(self, path: str):
        self.path = path
        self.data = {}
        if os.path.exists(path):
            try:
                self.data = json.load(open(path))
            except Exception:
                self.data = {}

    def get(self, key):
        return self.data.get(key)

    def set(self, key, val):
        self.data[key] = val

    def save(self):
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        with open(self.path, "w") as fh:
            json.dump(self.data, fh, indent=2)

def sync_adapter(adapter: Adapter, storage: Storage, state: SyncState, full: bool = False) -> dict:
    stats = {"discovered": 0, "parsed": 0, "upserted_runs": 0, "upserted_spans": 0, "upserted_events": 0, "skipped": 0, "errors": []}
    for sid in adapter.discover():
        stats["discovered"] += 1
        key = adapter.sync_state_key(sid)
        try:
            run, spans, events = adapter.parse(sid)
        except Exception as e:
            stats["errors"].append(f"{sid}: {e}")
            continue
        stats["parsed"] += 1
        # idempotency check via content hash
        prev = state.get(key)
        if not full and prev and prev.get("run_hash") == run.content_hash and prev.get("span_count") == len(spans):
            stats["skipped"] += 1
            continue
        storage.upsert_run(run)
        stats["upserted_runs"] += 1
        for sp in spans:
            storage.upsert_span(sp)
            stats["upserted_spans"] += 1
        for ev in events:
            storage.upsert_event(ev)
            stats["upserted_events"] += 1
        state.set(key, {"run_hash": run.content_hash, "span_count": len(spans), "synced_at": int(time.time()*1000)})
    state.save()
    return stats
