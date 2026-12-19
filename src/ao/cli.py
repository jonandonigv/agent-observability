import click, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ao.model import Source
from ao.adapters.opencode import OpenCodeAdapter
from ao.adapters.claude_code import ClaudeCodeAdapter
from ao.adapters.codex import CodexAdapter
from ao.storage.sqlite import SQLiteStorage
from ao.storage.duckdb import DuckDBStorage
from ao.storage.postgres import PostgresStorage
from ao.sync import SyncState, sync_adapter

ADAPTERS = {
    "opencode": OpenCodeAdapter,
    "claude_code": ClaudeCodeAdapter,
    "codex": CodexAdapter,
}

def make_storage(engine, path):
    if engine == "sqlite":
        s = SQLiteStorage(path); s.init(); return s
    if engine == "duckdb":
        s = DuckDBStorage(path); s.init(); return s
    if engine == "postgres":
        s = PostgresStorage({"host":"localhost","user":"jonandoni","database":"ao"}); s.init(); return s
    raise ValueError(engine)

@click.group()
def cli(): pass

@cli.command()
@click.option("--source", default="opencode")
@click.option("--engine", default="sqlite")
@click.option("--path", default="ao.db")
@click.option("--state", default="sync_state.json")
@click.option("--root", default=None)
@click.option("--full", is_flag=True)
def ingest(source, engine, path, state, root, full):
    cls = ADAPTERS[source]
    adapter = cls(root=root) if root else cls()
    storage = make_storage(engine, path)
    st = SyncState(state)
    t0 = time.time()
    stats = sync_adapter(adapter, storage, st, full=full)
    dt = time.time()-t0
    click.echo(json.dumps({"engine":engine,"stats":stats,"seconds":round(dt,3),"counts":storage.count()}, indent=2))
    storage.close()

@cli.command()
@click.option("--engine", default="sqlite")
@click.option("--path", default="ao.db")
@click.option("--limit", default=20)
def runs(engine, path, limit):
    storage = make_storage(engine, path)
    for r in storage.list_runs(limit):
        click.echo(f"{r.run_id}  {r.source}  {r.title}  spans?  tokens={r.tokens_input}+{r.tokens_output}")
    click.echo(json.dumps(storage.count()))
    storage.close()

@cli.command()
@click.option("--engine", default="sqlite")
@click.option("--path", default="ao.db")
@click.option("--run", required=True)
@click.option("--kind", default=None)
@click.option("--errors", is_flag=True)
def view(engine, path, run, kind, errors):
    from rich.console import Console
    from rich.tree import Tree
    storage = make_storage(engine, path)
    run_obj = storage.get_run(run)
    spans = storage.spans_for_run(run)
    if kind:
        spans = [s for s in spans if str(s.kind.value) == kind or str(s.kind) == kind]
    if errors:
        spans = [s for s in spans if s.status == "error"]
    console = Console()
    title = (run_obj.title if run_obj else run)
    tree = Tree(f"[bold]{title}[/bold] ({run})")
    # build parent map
    by_parent = {}
    for s in spans:
        by_parent.setdefault(s.parent_span_id, []).append(s)
    def add(parent_node, parent_id, depth=0):
        for s in by_parent.get(parent_id, []):
            label = f"[cyan]{s.kind.value}[/cyan] {s.name or ''} [dim]{s.started_at}[/dim]"
            if s.status == "error":
                label = "[red]" + label + "[/red]"
            node = parent_node.add(label)
            add(node, s.span_id, depth+1)
    # if no parent links, render flat under root
    if not any(s.parent_span_id for s in spans):
        for s in spans:
            label = f"[cyan]{s.kind.value}[/cyan] {s.name or ''} [dim]{s.started_at}[/dim]"
            if s.status == "error":
                label = "[red]" + label + "[/red]"
            tree.add(label)
    else:
        add(tree, None)
    console.print(tree)
    storage.close()

@cli.command()
@click.option("--engine", default="sqlite")
@click.option("--path", default="ao.db")
@click.option("--run", required=True)
@click.option("--seconds", default=5, type=int)
def watch(engine, path, run, seconds):
    import time
    from rich.console import Console
    from rich.live import Live
    from rich.table import Table
    storage = make_storage(engine, path)
    console = Console()
    seen = set()
    rows = []
    def build():
        t = Table(title=f"live: {run}")
        t.add_column("time"); t.add_column("kind"); t.add_column("name"); t.add_column("status")
        for r in rows[-40:]:
            t.add_row(str(r.started_at), r.kind, (r.name or ""), r.status)
        return t
    with Live(build(), refresh_per_second=4, console=console) as live:
        deadline = time.time() + seconds
        while time.time() < deadline:
            spans = storage.spans_for_run(run)
            new = [s for s in spans if s.span_id not in seen]
            for s in new:
                seen.add(s.span_id); rows.append(s)
            live.update(build())
            time.sleep(0.5)
    storage.close()

@cli.command()
@click.option("--engine", default="sqlite")
@click.option("--path", default="ao.db")
@click.option("--host", default="127.0.0.1")
@click.option("--port", default=8000, type=int)
def serve(engine, path, host, port):
    import uvicorn
    storage = make_storage(engine, path)
    from ao.web import make_app
    app = make_app(storage)
    uvicorn.run(app, host=host, port=port)

@cli.command()
@click.option("--engine", default="sqlite")
@click.option("--path", default="ao.db")
@click.option("--run", required=True)
@click.option("--out", default="export.json")
def export(engine, path, run, out):
    import json
    storage = make_storage(engine, path)
    data = {"run": storage.get_run(run).model_dump() if storage.get_run(run) else None,
            "spans": [s.model_dump() for s in storage.spans_for_run(run)]}
    with open(out, "w") as fh:
        json.dump(data, fh)
    click.echo(f"wrote {out} ({len(data['spans'])} spans)")

if __name__ == "__main__":
    cli()
