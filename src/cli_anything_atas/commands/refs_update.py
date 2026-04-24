"""`cliatas refs-update` - sync ATAS reference DLLs from the VM to local References/.

ATAS ships its public API (ATAS.Indicators.dll, OFT.Rendering.dll, …) as
installed DLLs. A fresh Linux clone needs those to compile indicators
against the exact platform version running on the VM. This command walks
``$env:APPDATA\\ATAS`` on the Windows host, locates the requested DLLs, and
SCPs the newest copy of each into the local ``References/`` directory.
"""

from __future__ import annotations

from pathlib import Path

import click

from .. import ssh
from ..output import emit_error, emit_ok

DEFAULT_DLLS: tuple[str, ...] = (
    "ATAS.Indicators.dll",
    "ATAS.DataFeedsCore.dll",
    "ATAS.Types.dll",
    "OFT.Rendering.dll",
    "Utils.Common.dll",
)


def _find_remote_dll(dll_name: str) -> tuple[str, int, str] | None:
    """Return (remote_path, size, mtime) for the newest match, or None."""
    script = (
        f"$root = (Join-Path $env:APPDATA 'ATAS'); "
        f"$match = Get-ChildItem -Path $root -Filter '{dll_name}' "
        "-Recurse -File -ErrorAction SilentlyContinue | "
        "Sort-Object LastWriteTime -Descending | Select-Object -First 1; "
        "if ($match) { "
        "Write-Output (\"$($match.FullName)`t$($match.Length)`t$($match.LastWriteTime.ToString('o'))\") "
        "} else { Write-Output 'MISSING' }"
    )
    out = ssh.ssh_powershell(script).strip()
    if not out or out == "MISSING" or "\t" not in out:
        return None
    parts = out.split("\t")
    if len(parts) != 3:
        return None
    return parts[0], int(parts[1]), parts[2]


@click.command(
    "refs-update", help="SCP ATAS reference DLLs from the VM into local References/."
)
@click.option(
    "--dest",
    type=click.Path(file_okay=False, path_type=Path),
    default=Path("References"),
    show_default=True,
)
@click.option(
    "--name",
    "names",
    multiple=True,
    help="Override DLL names (repeatable). Defaults to the standard ATAS set.",
)
@click.option("--json", "json_mode", is_flag=True)
def refs_update_cmd(dest: Path, names: tuple[str, ...], json_mode: bool) -> None:
    dll_names = names if names else DEFAULT_DLLS
    dest.mkdir(parents=True, exist_ok=True)

    synced: list[dict] = []
    missing: list[str] = []
    for dll in dll_names:
        try:
            found = _find_remote_dll(dll)
        except ssh.SshError as e:
            emit_error(code="ssh_failed", message=str(e), json_mode=json_mode)
            return
        if found is None:
            missing.append(dll)
            continue
        remote_path, size, mtime = found
        # Quote the remote path as a literal PS string for scp_from_vm
        local_target = dest / dll
        try:
            ssh.scp_from_vm(f"'{remote_path}'", local_target)
        except ssh.SshError as e:
            emit_error(
                code="scp_failed",
                message=str(e),
                json_mode=json_mode,
                details={"dll": dll, "remote": remote_path},
            )
            return
        synced.append(
            {
                "name": dll,
                "remote_path": remote_path,
                "local_path": str(local_target),
                "size_bytes": size,
                "mtime": mtime,
            }
        )

    emit_ok(
        {"dest": str(dest), "synced": synced, "missing": missing},
        json_mode=json_mode,
    )
