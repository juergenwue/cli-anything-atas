"""`cliatas deploy` - build, SCP DLL, optional cache-bust.

Safety: refuses to touch the VM while ATAS is running unless --force is given.
"""

from __future__ import annotations

from pathlib import Path

import click

from .. import ssh
from ..backend import build as build_be
from ..backend import deploy as deploy_be
from ..output import emit_error, emit_ok


@click.command("deploy", help="Build + SCP an ATAS indicator DLL to the VM.")
@click.argument("name")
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
@click.option("--json", "json_mode", is_flag=True)
def deploy_cmd(
    name: str,
    skip_build: bool,
    clear_cache: bool,
    force: bool,
    verify: bool,
    json_mode: bool,
) -> None:
    running = ssh.atas_is_running()
    if running and not force:
        emit_error(
            code="atas_running",
            message=(
                "ATAS is running on the VM. Deploying a DLL can crash active "
                "indicators. Pass --force to proceed anyway."
            ),
            json_mode=json_mode,
            details={"atas_running": True},
        )

    csproj = build_be.find_csproj(name)
    if csproj is None:
        emit_error(
            code="not_found",
            message=f"No .csproj found for '{name}'.",
            json_mode=json_mode,
        )

    dll_path: Path | None = None
    build_info: dict | None = None

    if skip_build:
        # Locate the existing DLL without rebuilding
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

    try:
        remote_dir = deploy_be.deploy_dll(dll_path)
    except ssh.SshError as e:
        emit_error(code="scp_failed", message=str(e), json_mode=json_mode)

    data: dict = {
        "name": name,
        "dll": dll_path.name,
        "atas_was_running": running,
        "remote_dir": remote_dir,
        "verified": False,
    }
    if build_info is not None:
        data["build"] = build_info

    if verify:
        stat = deploy_be.stat_remote_dll(dll_path.name)
        if stat is None:
            emit_error(
                code="verify_failed",
                message="DLL not found on VM after SCP.",
                json_mode=json_mode,
                details=data,
            )
        data["remote_stat"] = stat
        local_size = dll_path.stat().st_size
        data["local_size_bytes"] = local_size
        if stat["size_bytes"] != local_size:
            emit_error(
                code="size_mismatch",
                message=(
                    f"Size mismatch: local {local_size} vs remote {stat['size_bytes']}."
                ),
                json_mode=json_mode,
                details=data,
            )
        data["verified"] = True

    if clear_cache:
        if running and not force:
            # Already gated above, but stay defensive.
            emit_error(
                code="atas_running",
                message="Refusing to clear cache while ATAS is running.",
                json_mode=json_mode,
                details=data,
            )
        try:
            data["cache_cleared"] = deploy_be.clear_cache()
        except ssh.SshError as e:
            data["cache_clear_error"] = str(e)

    emit_ok(data, json_mode=json_mode)
