"""Fetch and read ``prevol.db`` without interfering with a running ATAS.

Strategy:
  1. SCP the DB to a local tmp path (ATAS may hold a lock on the original).
  2. Open the local copy read-only (``mode=ro&immutable=1``) so sqlite never
     writes a ``-journal`` sibling file.

Callers are responsible for unlinking the tmp file after use.
"""

from __future__ import annotations

import sqlite3
import tempfile
from contextlib import contextmanager
from pathlib import Path

from .. import config, ssh


def fetch_db(target_dir: Path | None = None) -> Path:
    target_dir = target_dir or Path(tempfile.mkdtemp(prefix="climt5-atas-"))
    target_dir.mkdir(parents=True, exist_ok=True)
    local = target_dir / "prevol.db"
    ssh.scp_from_vm(config.ATAS_PREVOL_DB, local)
    return local


@contextmanager
def open_readonly(db_path: Path):
    uri = f"file:{db_path}?mode=ro&immutable=1"
    conn = sqlite3.connect(uri, uri=True)
    try:
        yield conn
    finally:
        conn.close()


def list_tables(conn: sqlite3.Connection) -> list[str]:
    cur = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' "
        "AND name NOT LIKE 'sqlite_%' ORDER BY name"
    )
    return [row[0] for row in cur.fetchall()]


def describe_table(conn: sqlite3.Connection, table: str) -> list[dict]:
    # PRAGMA doesn't accept parameters; safe because `table` is validated by caller.
    cur = conn.execute(f"PRAGMA table_info({_quote_ident(table)})")
    cols: list[dict] = []
    for _cid, name, ctype, notnull, dflt, pk in cur.fetchall():
        cols.append(
            {
                "name": name,
                "type": ctype,
                "not_null": bool(notnull),
                "default": dflt,
                "pk": bool(pk),
            }
        )
    return cols


def row_count(conn: sqlite3.Connection, table: str) -> int:
    cur = conn.execute(f"SELECT COUNT(*) FROM {_quote_ident(table)}")
    return int(cur.fetchone()[0])


def _quote_ident(name: str) -> str:
    if not name or any(c in name for c in '"\x00'):
        raise ValueError(f"Illegal identifier: {name!r}")
    return '"' + name.replace('"', '""') + '"'
