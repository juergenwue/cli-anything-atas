"""`cliatas sqlite-inspect` - dump schema + row counts of ``prevol.db``."""

from __future__ import annotations

import click

from .. import ssh
from ..backend import prevol
from ..output import emit_error, emit_ok
from ..sqlite import KNOWN_TABLES


@click.command("sqlite-inspect", help="Inspect ATAS's prevol.db (read-only).")
@click.option("--table", default=None, help="Restrict output to one table.")
@click.option("--json", "json_mode", is_flag=True)
def sqlite_inspect_cmd(table: str | None, json_mode: bool) -> None:
    try:
        db_path = prevol.fetch_db()
    except ssh.SshError as e:
        emit_error(code="scp_failed", message=str(e), json_mode=json_mode)
        return

    try:
        with prevol.open_readonly(db_path) as conn:
            tables = prevol.list_tables(conn)
            if table is not None:
                if table not in tables:
                    emit_error(
                        code="unknown_table",
                        message=f"Table not in DB: {table}",
                        json_mode=json_mode,
                        details={"available": tables},
                    )
                    return
                tables = [table]

            results = []
            for name in tables:
                results.append(
                    {
                        "name": name,
                        "known": name in KNOWN_TABLES,
                        "description": KNOWN_TABLES.get(name),
                        "row_count": prevol.row_count(conn, name),
                        "columns": prevol.describe_table(conn, name),
                    }
                )
    finally:
        db_path.unlink(missing_ok=True)

    emit_ok({"db": str(db_path.name), "tables": results}, json_mode=json_mode)
