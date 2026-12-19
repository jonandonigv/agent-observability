import time, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from ao.adapters.opencode import OpenCodeAdapter
from ao.storage.sqlite import SQLiteStorage
from ao.storage.duckdb import DuckDBStorage
from ao.storage.postgres import PostgresStorage
from ao.sync import SyncState, sync_adapter

engines = {
    "sqlite": (lambda p: SQLiteStorage(p)),
    "duckdb": (lambda p: DuckDBStorage(p)),
    "postgres": (lambda p: PostgresStorage({"host":"localhost","user":"jonandoni","database":"ao"})),
}

results = {}
for name, factory in engines.items():
    path = "/tmp/bench_" + name + (".db" if name!="postgres" else "")
    if name != "postgres" and os.path.exists(path):
        os.remove(path)
    # reset postgres tables
    if name == "postgres":
        import pg8000.dbapi as pg
        c = pg.connect(host="localhost", user="jonandoni", database="ao")
        cur = c.cursor()
        for t in ("runs","spans","events"):
            cur.execute(f"DROP TABLE IF EXISTS {t}")
        c.commit(); c.close()
    storage = factory(path); storage.init()
    adapter = OpenCodeAdapter()
    state = SyncState(f"/tmp/bench_state_{name}.json")
    # full ingest timing
    t0 = time.time()
    stats = sync_adapter(adapter, storage, state, full=True)
    ingest_s = time.time() - t0
    # idempotent re-ingest timing
    t0 = time.time()
    stats2 = sync_adapter(adapter, storage, state, full=False)
    reingest_s = time.time() - t0
    # query timings
    t0 = time.time()
    runs = storage.list_runs(1000)
    q_runs = time.time() - t0
    t0 = time.time()
    for r in runs[:5]:
        storage.spans_for_run(r.run_id)
    q_spans = time.time() - t0
    counts = storage.count()
    results[name] = {
        "ingest_seconds": round(ingest_s, 3),
        "reingest_seconds": round(reingest_s, 3),
        "reingest_skipped": stats2["skipped"],
        "query_list_runs_seconds": round(q_runs, 4),
        "query_spans_5runs_seconds": round(q_spans, 4),
        "counts": counts,
    }
    storage.close()

print(json.dumps(results, indent=2))
with open(os.path.join(os.path.dirname(__file__), "results.json"), "w") as fh:
    json.dump(results, fh, indent=2)
