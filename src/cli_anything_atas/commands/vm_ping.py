"""`cliatas vm-ping` - quick connectivity probe."""

from __future__ import annotations

import click

from .. import ssh
from ..output import emit_ok


@click.command("vm-ping", help="TCP + SSH reachability probe against the ATAS host.")
@click.option("--json", "json_mode", is_flag=True)
def vm_ping(json_mode: bool) -> None:
    data = {
        "host": ssh.config.ATAS_HOST,
        "user": ssh.config.ATAS_USER,
        "tcp_reachable": ssh.ping_vm(),
        "ssh_ok": False,
    }
    if data["tcp_reachable"]:
        data["ssh_ok"] = ssh.ssh_ok()
    emit_ok(data, json_mode=json_mode)
