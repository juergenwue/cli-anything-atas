"""`cliatas list` - enumerate local indicator projects or deployed DLLs."""

from __future__ import annotations

import click

from .. import ssh
from ..backend import deploy as deploy_be
from ..backend import indicator as ind
from ..output import emit_error, emit_ok


@click.command("list", help="List local .csproj projects or deployed VM DLLs.")
@click.option("--deployed", is_flag=True, help="List DLLs on the VM instead of local projects.")
@click.option(
    "--filter",
    "dll_prefix",
    default="JK-",
    show_default=True,
    help="DLL name prefix for --deployed.",
)
@click.option("--json", "json_mode", is_flag=True)
def list_cmd(deployed: bool, dll_prefix: str, json_mode: bool) -> None:
    if deployed:
        try:
            entries = deploy_be.list_deployed(dll_prefix)
        except ssh.SshError as e:
            emit_error(code="ssh_failed", message=str(e), json_mode=json_mode)
        emit_ok(
            {"count": len(entries), "filter": dll_prefix, "dlls": entries},
            json_mode=json_mode,
        )

    infos = ind.iter_indicators()
    emit_ok(
        {
            "count": len(infos),
            "root": str(ind.config.INDICATORS_ROOT),
            "indicators": [i.to_dict() for i in infos],
        },
        json_mode=json_mode,
    )
