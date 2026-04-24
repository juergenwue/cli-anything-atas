"""`cliatas status` - VM + ATAS-process + deployed DLLs snapshot."""

from __future__ import annotations

import click

from .. import ssh
from ..backend import deploy as deploy_be
from ..backend import vm as vm_be
from ..output import emit_error, emit_ok


@click.command("status", help="Combined VM + ATAS + deployed-DLL status.")
@click.option(
    "--filter",
    "dll_prefix",
    default="JK-",
    show_default=True,
    help="DLL name prefix for the deployed-list.",
)
@click.option("--json", "json_mode", is_flag=True)
def status(dll_prefix: str, json_mode: bool) -> None:
    data = vm_be.probe()
    if not data.get("ssh"):
        emit_ok(data, json_mode=json_mode)

    try:
        data["deployed_dlls"] = deploy_be.list_deployed(dll_prefix)
    except ssh.SshError as e:
        emit_error(
            code="list_failed",
            message=str(e),
            json_mode=json_mode,
            details=data,
        )
    emit_ok(data, json_mode=json_mode)
