"""`cliatas cache-clear` - empty ``$LOCALAPPDATA\\ATAS\\Cache``.

Refuses to run while ATAS is live (cache entries may be locked or regenerated
mid-deletion) unless ``--force`` is given.
"""

from __future__ import annotations

import click

from .. import ssh
from ..backend import deploy as deploy_be
from ..output import emit_error, emit_ok


@click.command("cache-clear", help="Empty the ATAS cache directory on the VM.")
@click.option(
    "--force",
    is_flag=True,
    help="Run even if ATAS is running (files may be locked).",
)
@click.option("--json", "json_mode", is_flag=True)
def cache_clear_cmd(force: bool, json_mode: bool) -> None:
    try:
        running = ssh.atas_is_running()
    except ssh.SshError as e:
        emit_error(code="ssh_failed", message=str(e), json_mode=json_mode)
        return

    if running and not force:
        emit_error(
            code="atas_running",
            message="ATAS is running. Stop ATAS or pass --force.",
            json_mode=json_mode,
        )
        return

    try:
        status = deploy_be.clear_cache()
    except ssh.SshError as e:
        emit_error(code="cache_clear_failed", message=str(e), json_mode=json_mode)
        return

    cleared = 0
    if status.startswith("cleared:"):
        try:
            cleared = int(status.split(":", 1)[1])
        except ValueError:
            cleared = 0

    emit_ok(
        {
            "status": status,
            "cleared_files": cleared,
            "atas_was_running": running,
        },
        json_mode=json_mode,
    )
