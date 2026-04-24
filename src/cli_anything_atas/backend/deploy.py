"""SCP a compiled ATAS DLL to the Windows host (and optional cache clear)."""

from __future__ import annotations

from pathlib import Path

from .. import config, ssh


def deploy_dll(dll_path: Path) -> str:
    """Copy an already-built DLL to $APPDATA\\ATAS\\Indicators. Returns resolved remote dir."""
    remote_expr = (
        f"(Join-Path {config.ATAS_INDICATORS_DIR} '{dll_path.name}')"
    )
    return ssh.scp_to_vm(str(dll_path), remote_expr)


def clear_cache() -> str:
    """Empty the ATAS cache directory. Returns a status message."""
    script = (
        f"$cache = {config.ATAS_CACHE_DIR}; "
        "if (Test-Path $cache) { "
        "$files = Get-ChildItem $cache -Recurse -File -ErrorAction SilentlyContinue; "
        "$count = ($files | Measure-Object).Count; "
        "Remove-Item (Join-Path $cache '*') -Force -Recurse -ErrorAction SilentlyContinue; "
        "Write-Output \"cleared:$count\" "
        "} else { Write-Output 'missing' }"
    )
    return ssh.ssh_powershell(script)


def stat_remote_dll(dll_name: str) -> dict | None:
    """Return {size, mtime} for a deployed DLL or None."""
    script = (
        f'$f = Join-Path {config.ATAS_INDICATORS_DIR} "{dll_name}"; '
        "if (Test-Path $f) { "
        "$i = Get-Item $f; "
        "Write-Output (\"$($i.Length)`t$($i.LastWriteTime.ToString('o'))\") "
        "} else { Write-Output 'MISSING' }"
    )
    out = ssh.ssh_powershell(script)
    if out.strip() == "MISSING" or "\t" not in out:
        return None
    size, mtime = out.split("\t", 1)
    return {"size_bytes": int(size), "mtime": mtime}


def list_deployed(filter_prefix: str = "JK-") -> list[dict]:
    """Enumerate `<prefix>*.dll` in the ATAS Indicators directory."""
    script = (
        f"$dir = {config.ATAS_INDICATORS_DIR}; "
        "if (-not (Test-Path $dir)) { return }; "
        f"Get-ChildItem $dir -Filter '{filter_prefix}*.dll' -ErrorAction SilentlyContinue | "
        "ForEach-Object { "
        "Write-Output (\"$($_.Name)`t$($_.Length)`t$($_.LastWriteTime.ToString('o'))\") }"
    )
    out = ssh.ssh_powershell(script)
    entries: list[dict] = []
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) != 3:
            continue
        entries.append(
            {
                "name": parts[0],
                "size_bytes": int(parts[1]),
                "mtime": parts[2],
            }
        )
    return entries
