"""`cliatas deploy` — build, SCP DLL to one or more ATAS targets.

Safety: refuses to touch a target while ATAS is running unless --force.
Build runs once locally; deploy + verify run per target (parallel by default).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import click

from cli_anything_core.ssh_powershell import (
    scp_to_powershell,
    ssh_powershell,
)
from cli_anything_core.targets import Target

from .. import config, ssh
from ..backend import build as build_be
from ..multi import dispatch, resolve_targets
from ..output import emit_error


def _stat_remote_dll(client, dir_expr: str, dll_name: str) -> dict[str, Any] | None:
    script = (
        f'$f = Join-Path {dir_expr} "{dll_name}"; '
        "if (Test-Path $f) { "
        "$i = Get-Item $f; "
        "Write-Output (\"$($i.Length)`t$($i.LastWriteTime.ToString('o'))\") "
        "} else { Write-Output 'MISSING' }"
    )
    out = ssh_powershell(client, script)
    if out.strip() == "MISSING" or "\t" not in out:
        return None
    size, mtime = out.split("\t", 1)
    return {"size_bytes": int(size), "mtime": mtime}


def _clear_cache(client) -> str:
    script = (
        '$cache = (Join-Path $env:LOCALAPPDATA "ATAS\\Cache"); '
        "if (Test-Path $cache) { "
        "$files = Get-ChildItem $cache -Recurse -File -ErrorAction SilentlyContinue; "
        "$count = ($files | Measure-Object).Count; "
        "Remove-Item (Join-Path $cache '*') -Force -Recurse -ErrorAction SilentlyContinue; "
        "Write-Output \"cleared:$count\" "
        "} else { Write-Output 'missing' }"
    )
    return ssh_powershell(client, script)


@click.command("deploy", help="Build + SCP an ATAS indicator DLL to one or more targets.")
@click.argument("name")
@click.option(
    "--target",
    "target_pattern",
    default=None,
    help="Target selector: name, glob, comma list, @group, or 'all'.",
)
@click.option(
    "--skip-build",
    is_flag=True,
    help="Deploy the existing bin/Release DLL without rebuilding.",
)
@click.option(
    "--clear-cache",
    is_flag=True,
    help="Empty $LOCALAPPDATA\\ATAS\\Cache after deploy (restart recommended).",
)
@click.option(
    "--force",
    is_flag=True,
    help="Proceed even if ATAS is running (dangerous: may crash charts).",
)
@click.option("--verify/--no-verify", default=True, help="Compare local vs remote size.")
@click.option("--sequential", is_flag=True, default=False)
@click.option("--json", "json_mode", is_flag=True)
def deploy_cmd(
    name: str,
    target_pattern: str | None,
    skip_build: bool,
    clear_cache: bool,
    force: bool,
    verify: bool,
    sequential: bool,
    json_mode: bool,
) -> None:
    targets = resolve_targets(target_pattern, platform="atas", json_mode=json_mode)

    # Pre-flight: ATAS-running gate per target (legacy single-target semantics
    # surface code="atas_running" if ANY target has ATAS running).
    if not force:
        running_targets: list[str] = []
        for t in targets:
            client = ssh.make_client(t)
            try:
                if ssh.atas_is_running(client):
                    running_targets.append(t.name)
            except ssh.SshError:
                # Probe failed — leave decision to the per-target runner.
                pass
        if running_targets:
            emit_error(
                code="atas_running",
                message=(
                    "ATAS is running on: "
                    f"{', '.join(running_targets)}. Pass --force to proceed anyway."
                ),
                json_mode=json_mode,
                details={"running_targets": running_targets},
            )

    csproj = build_be.find_csproj(name)
    if csproj is None:
        emit_error(
            code="not_found",
            message=f"No .csproj found for '{name}'.",
            json_mode=json_mode,
        )

    dll_path: Path
    build_info: dict | None = None

    if skip_build:
        from ..backend import indicator as ind

        found = ind.find_local_dll(csproj.parent)
        if found is None:
            emit_error(
                code="dll_missing",
                message="No DLL in bin/Release/net8.0-windows — run without --skip-build.",
                json_mode=json_mode,
            )
        dll_path = found
    else:
        result = build_be.run_build(csproj)
        build_info = result.to_dict()
        if not result.success:
            emit_error(
                code="build_failed",
                message="Build failed; aborting deploy.",
                json_mode=json_mode,
                details=build_info,
            )
        if not result.dll_path or not Path(result.dll_path).exists():
            emit_error(
                code="dll_missing",
                message=f"DLL not produced by build: {result.dll_path}",
                json_mode=json_mode,
                details=build_info,
            )
        dll_path = Path(result.dll_path)

    local_size = dll_path.stat().st_size
    tf = config.targets()
    subdirs = tf.platform_subdirs("atas")

    def _runner(client, t: Target) -> dict[str, Any]:
        if t.os != "windows":
            raise ssh.SshError(f"target {t.name!r} is not a Windows target (os={t.os!r})")

        dir_expr = t.remote_dir("atas", "indicator", subdirs)
        remote_expr = f"(Join-Path {dir_expr} '{dll_path.name}')"
        remote_dir = scp_to_powershell(client, dll_path, remote_expr)

        entry: dict[str, Any] = {
            "name": name,
            "dll": dll_path.name,
            "remote_dir": remote_dir,
            "verified": False,
            "local_size_bytes": local_size,
        }

        if verify:
            stat = _stat_remote_dll(client, dir_expr, dll_path.name)
            if stat is None:
                raise ssh.SshError("DLL not found on target after SCP.")
            entry["remote_stat"] = stat
            if stat["size_bytes"] != local_size:
                raise ssh.SshError(
                    f"Size mismatch: local {local_size} vs remote {stat['size_bytes']}."
                )
            entry["verified"] = True

        if clear_cache:
            entry["cache_cleared"] = _clear_cache(client)

        if build_info is not None:
            entry["build"] = build_info

        return entry

    dispatch(targets, _runner, sequential=sequential, json_mode=json_mode)
