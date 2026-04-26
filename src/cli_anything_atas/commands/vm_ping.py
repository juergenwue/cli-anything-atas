"""`cliatas vm-ping` - quick connectivity probe across one or more targets."""

from __future__ import annotations

from typing import Any

import click

from cli_anything_core.ssh_powershell import ssh_ok_powershell
from cli_anything_core.targets import Target

from ..multi import dispatch, resolve_targets


@click.command("vm-ping", help="TCP + SSH reachability probe against one or more ATAS targets.")
@click.option(
    "--target",
    "target_pattern",
    default=None,
    help="Target selector: name, glob, comma list, @group, or 'all'.",
)
@click.option("--sequential", is_flag=True, default=False)
@click.option("--json", "json_mode", is_flag=True)
def vm_ping(
    target_pattern: str | None,
    sequential: bool,
    json_mode: bool,
) -> None:
    targets = resolve_targets(target_pattern, platform="atas", json_mode=json_mode)

    def _runner(client, t: Target) -> dict[str, Any]:
        tcp = client.ping()
        ssh_ok = False
        if tcp:
            ssh_ok = ssh_ok_powershell(client) if t.os == "windows" else client.ok()
        return {"user": t.user, "tcp_reachable": tcp, "ssh_ok": ssh_ok}

    dispatch(targets, _runner, sequential=sequential, json_mode=json_mode)
