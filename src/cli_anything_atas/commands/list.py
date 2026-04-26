"""`cliatas list` - enumerate local indicator projects or deployed DLLs (multi-target)."""

from __future__ import annotations

from typing import Any

import click

from cli_anything_core.ssh import SshError
from cli_anything_core.ssh_powershell import ssh_powershell
from cli_anything_core.targets import Target

from .. import config
from ..backend import indicator as ind
from ..multi import dispatch, resolve_targets
from ..output import emit_ok


def _list_remote_dlls(client, t: Target, dll_prefix: str) -> list[dict[str, Any]]:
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


@click.command("list", help="List local .csproj projects or deployed VM DLLs.")
@click.option("--deployed", is_flag=True, help="List DLLs on the VM(s) instead of local projects.")
@click.option(
    "--target",
    "target_pattern",
    default=None,
    help="Target selector for --deployed: name, glob, comma list, @group, or 'all'.",
)
@click.option(
    "--filter",
    "dll_prefix",
    default="JK-",
    show_default=True,
    help="DLL name prefix for --deployed.",
)
@click.option("--sequential", is_flag=True, default=False)
@click.option("--json", "json_mode", is_flag=True)
def list_cmd(
    deployed: bool,
    target_pattern: str | None,
    dll_prefix: str,
    sequential: bool,
    json_mode: bool,
) -> None:
    if deployed:
        targets = resolve_targets(target_pattern, platform="atas", json_mode=json_mode)

        def _runner(client, t: Target) -> dict[str, Any]:
            if t.os != "windows":
                raise SshError(
                    f"target {t.name!r} is not Windows (os={t.os!r}); "
                    "ATAS list --deployed only supports Windows."
                )
            entries = _list_remote_dlls(client, t, dll_prefix)
            return {"count": len(entries), "filter": dll_prefix, "dlls": entries}

        dispatch(targets, _runner, sequential=sequential, json_mode=json_mode)

    infos = ind.iter_indicators()
    emit_ok(
        {
            "count": len(infos),
            "root": str(ind.config.INDICATORS_ROOT),
            "indicators": [i.to_dict() for i in infos],
        },
        json_mode=json_mode,
    )
