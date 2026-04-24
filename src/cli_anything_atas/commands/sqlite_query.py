"""`cliatas sqlite-query` - run a read-only SELECT against ``prevol.db``."""

from __future__ import annotations

import click

from .. import ssh
from ..backend import prevol
from ..output import emit_error, emit_ok


@click.command("sqlite-query", help="Run a read-only SELECT against prevol.db.")
@click.argument("sql")
@click.option("--limit", type=int, default=100, show_default=True)
@click.option("--json", "json_mode", is_flag=True)
def sqlite_query_cmd(sql: str, limit: int, json_mode: bool) -> None:
    stripped = sql.strip().rstrip(";").strip()
    if not stripped.lower().startswith("select") and not stripped.lower().startswith(
        "with"
    ):
        emit_error(
            code="read_only",
            message="Only SELECT/WITH queries are allowed.",
            json_mode=json_mode,
        )
        return

    try:
        db_path = prevol.fetch_db()
    except ssh.SshError as e:
        emit_error(code="scp_failed", message=str(e), json_mode=json_mode)
        return

    try:
        with prevol.open_readonly(db_path) as conn:
            try:
                cur = conn.execute(stripped)
            except Exception as e:  # noqa: BLE001 — surface any sqlite error verbatim
                emit_error(
                    code="query_failed",
                    message=str(e),
                    json_mode=json_mode,
                )
                return
            columns = [c[0] for c in (cur.description or [])]
            rows = cur.fetchmany(limit)
            truncated = cur.fetchone() is not None
    finally:
        db_path.unlink(missing_ok=True)

    emit_ok(
        {
            "columns": columns,
            "rows": [list(r) for r in rows],
            "row_count": len(rows),
            "truncated": truncated,
            "limit": limit,
        },
        json_mode=json_mode,
    )
