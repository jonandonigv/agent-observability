import json
import pg8000.dbapi as pg
from typing import List, Optional
from ..model import Run, Span, Event
from .base import Storage

class PostgresStorage(Storage):
    def __init__(self, dsn: dict):
        self.dsn = dsn
        self.conn = pg.connect(**dsn)

    def init(self):
        c = self.conn
        cur = c.cursor()
        cur.execute("""CREATE TABLE IF NOT EXISTS runs (
            run_id TEXT PRIMARY KEY, source TEXT, source_run_id TEXT, project TEXT, title TEXT,
            started_at BIGINT, ended_at BIGINT, status TEXT, parent_run_id TEXT, model TEXT, provider TEXT,
            tokens_input BIGINT, tokens_output BIGINT, tokens_reasoning BIGINT, tokens_cache_read BIGINT,
            tokens_cache_write BIGINT, cost DOUBLE PRECISION, tool_calls BIGINT, files_changed BIGINT, additions BIGINT,
            deletions BIGINT, metadata JSONB, content_hash TEXT)""")
        cur.execute("""CREATE TABLE IF NOT EXISTS spans (
            span_id TEXT PRIMARY KEY, run_id TEXT, parent_span_id TEXT, kind TEXT, name TEXT,
            started_at BIGINT, ended_at BIGINT, status TEXT, input JSONB, output JSONB, attributes JSONB, content_hash TEXT)""")
        cur.execute("""CREATE TABLE IF NOT EXISTS events (
            event_id TEXT PRIMARY KEY, run_id TEXT, span_id TEXT, type TEXT, timestamp BIGINT, payload JSONB, content_hash TEXT)""")
        c.commit()

    def _upsert(self, table, pk, d):
        cols = list(d.keys())
        # convert dicts to json strings for JSONB
        jsonb_cols = {"metadata", "input", "output", "attributes", "payload"}
        vals = []
        for c in cols:
            v = d[c]
            if c in jsonb_cols:
                if v is None:
                    v = None
                else:
                    v = json.dumps(v)
            vals.append(v)
        placeholders = ",".join(f"${i+1}" for i in range(len(cols)))  # pg8000 uses %s
        placeholders = ",".join("%s" for _ in cols)
        sql = f"INSERT INTO {table} ({','.join(cols)}) VALUES ({placeholders}) ON CONFLICT({pk}) DO UPDATE SET " + \
              ",".join(f"{c}=EXCLUDED.{c}" for c in cols if c != pk) + \
              f" WHERE EXCLUDED.content_hash IS DISTINCT FROM {table}.content_hash"
        cur = self.conn.cursor()
        cur.execute(sql, vals)
        self.conn.commit()

    def upsert_run(self, run: Run):
        d = run.model_dump()
        self._upsert("runs", "run_id", d)

    def upsert_span(self, span: Span):
        d = span.model_dump()
        self._upsert("spans", "span_id", d)

    def upsert_event(self, event: Event):
        d = event.model_dump()
        self._upsert("events", "event_id", d)

    def get_run(self, run_id: str) -> Optional[Run]:
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM runs WHERE run_id=%s", (run_id,))
        row = cur.fetchone()
        if not row: return None
        cols = [c[0] for c in cur.description]
        d = dict(zip(cols, row))
        if isinstance(d.get("metadata"), str):
            d["metadata"] = json.loads(d["metadata"]) if d["metadata"] else {}
        elif d.get("metadata") is None:
            d["metadata"] = {}
        return Run(**d)

    def list_runs(self, limit: int = 100) -> List[Run]:
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM runs ORDER BY started_at DESC LIMIT %s", (limit,))
        rows = cur.fetchall()
        cols = [c[0] for c in cur.description]
        out = []
        for r in rows:
            d = dict(zip(cols, r))
            if isinstance(d.get("metadata"), str):
                d["metadata"] = json.loads(d["metadata"]) if d["metadata"] else {}
            elif d.get("metadata") is None:
                d["metadata"] = {}
            out.append(Run(**d))
        return out

    def spans_for_run(self, run_id: str) -> List[Span]:
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM spans WHERE run_id=%s ORDER BY started_at", (run_id,))
        rows = cur.fetchall()
        cols = [c[0] for c in cur.description]
        out = []
        for r in rows:
            d = dict(zip(cols, r))
            for k in ("input","output","attributes"):
                v = d.get(k)
                if isinstance(v, str):
                    try: d[k] = json.loads(v)
                    except: pass
                elif v is None and k == "attributes":
                    d[k] = {}
            out.append(Span(**d))
        return out

    def count(self) -> dict:
        cur = self.conn.cursor()
        cur.execute("SELECT COUNT(*) FROM runs"); r = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM spans"); s = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM events"); e = cur.fetchone()[0]
        return {"runs": r, "spans": s, "events": e}

    def close(self):
        self.conn.close()
