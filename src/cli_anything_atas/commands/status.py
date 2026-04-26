"""`cliatas status` - VM + ATAS-process + deployed DLLs snapshot (multi-target)."""

from __future__ import annotations

import json as _json
from typing import Any

import click

from cli_anything_core.ssh import SshError
from cli_anything_core.ssh_powershell import ssh_ok_powershell, ssh_powershell
from cli_anything_core.targets import Target

from .. import config
from ..multi import dispatch, resolve_targets


def _atas_processes(client) -> dict[str, Any]:
    raw = ssh_powershell(
        client,
        "Get-Process -Name 'ATAS*' -ErrorAction SilentlyContinue "
        "| Select-Object Name, Id, "
        "@{N='MemoryMB';E={[math]::Round($_.WorkingSet64/1MB,0)}}, "
        "@{N='StartTime';E={$_.StartTime.ToString('yyyy-MM-dd HH:mm')}} "
        "| ConvertTo-Json",
    )
    if not raw:
        return {"atas_running": False}
    try:
        parsed = _json.loads(raw)
    except _json.JSONDecodeError:
        return {"atas_running": False}
    if isinstance(parsed, dict):
        parsed = [parsed]
    if parsed:
        return {"atas_running": True, "atas_processes": parsed}
    return {"atas_running": False}


def _list_deployed_dlls(client, t: Target, dll_prefix: str) -> list[dict[str, Any]]:
    tf = config.targets()
    subdirs = tf.platform_subdirs("atas")
    dir_expr = t.remote_dir("atas", "indicator", subdirs)
    script = (
        f"$dir = {dir_expr}; "
        "if (-not (Test-Path $dir)) { return }; "
        f"Get-ChildItem $dir -Filter '{dll_prefix}*.dll' -ErrorAction SilentlyContinue | "
        "ForEach-Object { "
        "Write-Output (\"$($_.Name)`t$($_.Length)`t$($_.LastWriteTime.ToString('o'))\") }"
    )
    out = ssh_powershell(client, script)
    entries: list[dict[str, Any]] = []
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) != 3:
            continue
        entries.append(
            {"name": parts[0], "size_bytes": int(parts[1]), "mtime": parts[2]}
        )
    return entries


@click.command("status", help="Combined VM + ATAS + deployed-DLL status across targets.")
@click.option(
    "--target",
    "target_pattern",
    default=None,
    help="Target selector: name, glob, comma list, @group, or 'all'.",
)
@click.option(
    "--filter",
    "dll_prefix",
    default="JK-",
    show_default=True,
    help="DLL name prefix for the deployed-list.",
)
@click.option("--sequential", is_flag=True, default=False)
@click.option("--json", "json_mode", is_flag=True)
def status(
    target_pattern: str | None,
    dll_prefix: str,
    sequential: bool,
    json_mode: bool,
) -> None:
    targets = resolve_targets(target_pattern, platform="atas", json_mode=json_mode)

    def _runner(client, t: Target) -> dict[str, Any]:
        if t.os != "windows":
            raise SshError(
                f"target {t.name!r} is not a Windows target (os={t.os!r}); "
                "ATAS status only supports Windows."
            )
        data: dict[str, Any] = {"user": t.user, "ping": client.ping()}
        if not data["ping"]:
            data["ssh"] = False
            data["atas_running"] = False
            return data
        data["ssh"] = ssh_ok_powershell(client)
        if not data["ssh"]:
            data["atas_running"] = False
            return data
        data.update(_atas_processes(client))
        data["deployed_dlls"] = _list_deployed_dlls(client, t, dll_prefix)
        return data

    dispatch(targets, _runner, sequential=sequential, json_mode=json_mode)
