import duckdb, json
from typing import List, Optional
from ..model import Run, Span, Event
from .base import Storage

class DuckDBStorage(Storage):
    def __init__(self, path: str):
        self.path = path
        self.conn = duckdb.connect(path)

    def init(self):
        c = self.conn
        c.execute("""CREATE TABLE IF NOT EXISTS runs (
            run_id VARCHAR PRIMARY KEY, source VARCHAR, source_run_id VARCHAR, project VARCHAR, title VARCHAR,
            started_at BIGINT, ended_at BIGINT, status VARCHAR, parent_run_id VARCHAR, model VARCHAR, provider VARCHAR,
            tokens_input BIGINT, tokens_output BIGINT, tokens_reasoning BIGINT, tokens_cache_read BIGINT,
            tokens_cache_write BIGINT, cost DOUBLE, tool_calls BIGINT, files_changed BIGINT, additions BIGINT,
            deletions BIGINT, metadata VARCHAR, content_hash VARCHAR)""")
        c.execute("""CREATE TABLE IF NOT EXISTS spans (
            span_id VARCHAR PRIMARY KEY, run_id VARCHAR, parent_span_id VARCHAR, kind VARCHAR, name VARCHAR,
            started_at BIGINT, ended_at BIGINT, status VARCHAR, input VARCHAR, output VARCHAR, attributes VARCHAR, content_hash VARCHAR)""")
        c.execute("""CREATE TABLE IF NOT EXISTS events (
            event_id VARCHAR PRIMARY KEY, run_id VARCHAR, span_id VARCHAR, type VARCHAR, timestamp BIGINT, payload VARCHAR, content_hash VARCHAR)""")

    def _upsert(self, table, pk, cols, vals):
        # DuckDB: delete then insert (idempotent by pk+hash check)
        pass

    def upsert_run(self, run: Run):
        d = run.model_dump()
        d["metadata"] = json.dumps(d["metadata"])
        existing = self.conn.execute("SELECT content_hash FROM runs WHERE run_id=?", (d["run_id"],)).fetchone()
        if existing and existing[0] == d["content_hash"]:
            return
        self.conn.execute("DELETE FROM runs WHERE run_id=?", (d["run_id"],))
        cols = list(d.keys())
        self.conn.execute(f"INSERT INTO runs ({','.join(cols)}) VALUES ({','.join('?' for _ in cols)})", [d[c] for c in cols])

    def upsert_span(self, span: Span):
        d = span.model_dump()
        d["input"] = json.dumps(d["input"]) if d["input"] is not None else None
        d["output"] = json.dumps(d["output"]) if d["output"] is not None else None
        d["attributes"] = json.dumps(d["attributes"])
        existing = self.conn.execute("SELECT content_hash FROM spans WHERE span_id=?", (d["span_id"],)).fetchone()
        if existing and existing[0] == d["content_hash"]:
            return
        self.conn.execute("DELETE FROM spans WHERE span_id=?", (d["span_id"],))
        cols = list(d.keys())
        self.conn.execute(f"INSERT INTO spans ({','.join(cols)}) VALUES ({','.join('?' for _ in cols)})", [d[c] for c in cols])

    def upsert_event(self, event: Event):
        d = event.model_dump()
        d["payload"] = json.dumps(d["payload"]) if d["payload"] is not None else None
        existing = self.conn.execute("SELECT content_hash FROM events WHERE event_id=?", (d["event_id"],)).fetchone()
        if existing and existing[0] == d["content_hash"]:
            return
        self.conn.execute("DELETE FROM events WHERE event_id=?", (d["event_id"],))
        cols = list(d.keys())
        self.conn.execute(f"INSERT INTO events ({','.join(cols)}) VALUES ({','.join('?' for _ in cols)})", [d[c] for c in cols])

    def get_run(self, run_id: str) -> Optional[Run]:
        r = self.conn.execute("SELECT * FROM runs WHERE run_id=?", (run_id,)).fetchone()
        if not r: return None
        cols = [c[0] for c in self.conn.description]
        d = dict(zip(cols, r))
        d["metadata"] = json.loads(d["metadata"]) if d["metadata"] else {}
        return Run(**d)

    def list_runs(self, limit: int = 100) -> List[Run]:
        rows = self.conn.execute("SELECT * FROM runs ORDER BY started_at DESC LIMIT ?", (limit,)).fetchall()
        cols = [c[0] for c in self.conn.description]
        out=[]
        for r in rows:
            d=dict(zip(cols,r))
            d["metadata"]=json.loads(d["metadata"]) if d["metadata"] else {}
            out.append(Run(**d))
        return out

    def spans_for_run(self, run_id: str) -> List[Span]:
        rows = self.conn.execute("SELECT * FROM spans WHERE run_id=? ORDER BY started_at", (run_id,)).fetchall()
        cols = [c[0] for c in self.conn.description]
        out=[]
        for r in rows:
            d=dict(zip(cols,r))
            for k in ("input","output"):
                if d[k] is not None: d[k]=json.loads(d[k])
            d["attributes"]=json.loads(d["attributes"]) if d["attributes"] else {}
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
