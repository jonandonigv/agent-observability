"""Smoke tests for agent-observability."""

import json
import os
import subprocess
import sys
import tempfile

import pytest

SRC = os.path.join(os.path.dirname(__file__), "..", "src")


def run_cli(*args):
    env = {**os.environ, "PYTHONPATH": SRC}
    return subprocess.run(
        [sys.executable, "-m", "ao.cli", *args],
        capture_output=True, text=True, env=env,
    )


def test_cli_help():
    r = run_cli("--help")
    assert r.returncode == 0
    assert "ingest" in r.stdout


def test_ingest_and_runs():
    with tempfile.TemporaryDirectory() as d:
        db = os.path.join(d, "test.db")
        r = run_cli("ingest", "--source", "opencode", "--engine", "sqlite",
                    "--path", db)
        assert r.returncode == 0
        r = run_cli("runs", "--engine", "sqlite", "--path", db)
        assert r.returncode == 0


def test_serve_starts():
    with tempfile.TemporaryDirectory() as d:
        db = os.path.join(d, "test.db")
        run_cli("ingest", "--source", "opencode", "--engine", "sqlite",
                "--path", db)
        proc = subprocess.Popen(
            [sys.executable, "-m", "ao.cli", "serve", "--engine", "sqlite",
             "--path", db, "--port", "8799"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            env={**os.environ, "PYTHONPATH": SRC},
        )
        import time
        time.sleep(2)
        import urllib.request
        try:
            resp = urllib.request.urlopen("http://127.0.0.1:8799/")
            assert resp.status == 200
        finally:
            proc.terminate()
            proc.wait()