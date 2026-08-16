"""Database layer: lifecycle of the PGlite Node sidecar and a single shared psycopg connection."""

from __future__ import annotations

import os
import shutil
import subprocess
import time
from contextlib import suppress
from pathlib import Path

import psycopg
from typing_extensions import Self

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
SIDECAR_PATH = PROJECT_ROOT / "sidecar" / "server.mjs"
DEFAULT_DATA_DIR = PROJECT_ROOT / "data" / "db"

STARTUP_TIMEOUT_SECONDS = 30


class PgDb:
    """Owns the PGlite Node sidecar and exposes a single shared psycopg connection."""

    def __init__(self, data_dir: str | Path | None = None, node_bin: str = "node") -> None:
        self.data_dir = Path(data_dir) if data_dir else DEFAULT_DATA_DIR
        self.node_bin = node_bin
        self._process: subprocess.Popen | None = None
        self._socket_path: str | None = None
        self._conn: psycopg.Connection | None = None

    @property
    def is_running(self) -> bool:
        return self._process is not None and self._process.poll() is None

    def _spawn(self) -> None:
        if self.is_running:
            return
        env = dict(os.environ)
        env["PGLITE_DATA_DIR"] = str(self.data_dir)
        # Spawns a fixed binary (node) with a fixed, bundled script; no user input.
        self._process = subprocess.Popen(  # noqa: S603
            [self.node_bin, str(SIDECAR_PATH)],
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        deadline = time.monotonic() + STARTUP_TIMEOUT_SECONDS
        ready_line = None
        while time.monotonic() < deadline:
            if self._process.poll() is not None:
                stderr = self._process.stderr.read() if self._process.stderr else ""
                raise RuntimeError(
                    f"Sidecar exited early (code {self._process.returncode}): {stderr}"
                )
            line = self._process.stdout.readline().strip()
            if line.startswith("READY "):
                ready_line = line.split(" ", 1)[1]
                break
            if line and not line.startswith("DATADIR"):
                print(f"[sidecar] {line}")
        if ready_line is None:
            self.close()
            raise RuntimeError("Sidecar did not report ready in time")
        self._socket_path = ready_line

    def connect(self) -> psycopg.Connection:
        if self._conn is not None and self._conn.closed == 0:
            return self._conn
        if not self._socket_path:
            self._spawn()
        sock_dir = os.path.dirname(self._socket_path)
        port = int(self._socket_path.rsplit(".PGSQL.", 1)[1])
        self._conn = psycopg.connect(
            f"dbname=postgres user=postgres password=postgres host={sock_dir} port={port} sslmode=disable",
            autocommit=True,
            prepare_threshold=None,
        )
        return self._conn

    def cursor(self) -> psycopg.Cursor:
        return self.connect().cursor()

    def execute(self, sql: str, params=None) -> None:
        with self.connect().cursor() as cur:
            cur.execute(sql, params)

    def query(self, sql: str, params=None) -> list[tuple]:
        with self.connect().cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()

    def close(self) -> None:
        """Tear down the connection, sidecar process, and socket directory."""
        if self._conn is not None:
            with suppress(Exception):
                self._conn.close()
            self._conn = None
        if self._process is not None and self._process.poll() is None:
            with suppress(Exception):
                self._process.terminate()
                self._process.wait(timeout=5)
            with suppress(Exception):
                self._process.kill()
        self._process = None
        if self._socket_path:
            shutil.rmtree(os.path.dirname(self._socket_path), ignore_errors=True)
            self._socket_path = None

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc) -> None:
        self.close()


def ensure_ready(db: PgDb) -> PgDb:
    db.connect()
    return db
