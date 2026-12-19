import sqlite3, json
from typing import Iterable, List, Optional
from ..model import Run, Span, Event
from .base import Storage

class SQLiteStorage(Storage):
    def __init__(self, path: str):
        self.path = path
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.execute("PRAGMA journal_mode=WAL")

    def init(self):
        c = self.conn
        c.execute("""CREATE TABLE IF NOT EXISTS runs (
            run_id TEXT PRIMARY KEY, source TEXT, source_run_id TEXT, project TEXT, title TEXT,
            started_at INTEGER, ended_at INTEGER, status TEXT, parent_run_id TEXT, model TEXT, provider TEXT,
            tokens_input INTEGER, tokens_output INTEGER, tokens_reasoning INTEGER, tokens_cache_read INTEGER,
            tokens_cache_write INTEGER, cost REAL, tool_calls INTEGER, files_changed INTEGER, additions INTEGER,
            deletions INTEGER, metadata TEXT, content_hash TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS spans (
            span_id TEXT PRIMARY KEY, run_id TEXT, parent_span_id TEXT, kind TEXT, name TEXT,
            started_at INTEGER, ended_at INTEGER, status TEXT, input TEXT, output TEXT, attributes TEXT, content_hash TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS events (
            event_id TEXT PRIMARY KEY, run_id TEXT, span_id TEXT, type TEXT, timestamp INTEGER, payload TEXT, content_hash TEXT)""")
        c.commit()

    def _upsert(self, table, pk, obj_dict):
        cols = list(obj_dict.keys())
        placeholders = ",".join("?" for _ in cols)
        updates = ",".join(f"{c}=excluded.{c}" for c in cols if c != pk)
        sql = f"INSERT INTO {table} ({','.join(cols)}) VALUES ({placeholders}) ON CONFLICT({pk}) DO UPDATE SET {updates} WHERE excluded.content_hash != {table}.content_hash"
        self.conn.execute(sql, [obj_dict[c] for c in cols])
        self.conn.commit()

    def upsert_run(self, run: Run):
        d = run.model_dump()
        d["metadata"] = json.dumps(d["metadata"])
        self._upsert("runs", "run_id", d)

    def upsert_span(self, span: Span):
        d = span.model_dump()
        d["input"] = json.dumps(d["input"]) if d["input"] is not None else None
        d["output"] = json.dumps(d["output"]) if d["output"] is not None else None
        d["attributes"] = json.dumps(d["attributes"])
        self._upsert("spans", "span_id", d)

    def upsert_event(self, event: Event):
        d = event.model_dump()
        d["payload"] = json.dumps(d["payload"]) if d["payload"] is not None else None
        self._upsert("events", "event_id", d)

    def get_run(self, run_id: str) -> Optional[Run]:
        r = self.conn.execute("SELECT * FROM runs WHERE run_id=?", (run_id,)).fetchone()
        if not r: return None
        cols = [c[0] for c in self.conn.execute("SELECT * FROM runs LIMIT 0").description]
        d = dict(zip(cols, r))
        d["metadata"] = json.loads(d["metadata"]) if d["metadata"] else {}
        return Run(**d)

    def list_runs(self, limit: int = 100) -> List[Run]:
        rows = self.conn.execute("SELECT * FROM runs ORDER BY started_at DESC LIMIT ?", (limit,)).fetchall()
        cols = [c[0] for c in self.conn.execute("SELECT * FROM runs LIMIT 0").description]
        out = []
        for r in rows:
            d = dict(zip(cols, r))
            d["metadata"] = json.loads(d["metadata"]) if d["metadata"] else {}
            out.append(Run(**d))
        return out

    def spans_for_run(self, run_id: str) -> List[Span]:
        rows = self.conn.execute("SELECT * FROM spans WHERE run_id=? ORDER BY started_at", (run_id,)).fetchall()
        cols = [c[0] for c in self.conn.execute("SELECT * FROM spans LIMIT 0").description]
        out = []
        for r in rows:
            d = dict(zip(cols, r))
            for k in ("input","output"):
                if d[k] is not None:
                    d[k] = json.loads(d[k])
            d["attributes"] = json.loads(d["attributes"]) if d["attributes"] else {}
            out.append(Span(**d))
        return out

    def count(self) -> dict:
        return {
            "runs": self.conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0],
            "spans": self.conn.execute("SELECT COUNT(*) FROM spans").fetchone()[0],
            "events": self.conn.execute("SELECT COUNT(*) FROM events").fetchone()[0],
        }

    def close(self):
        self.conn.close()
