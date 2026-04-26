"""SSH/SCP layer for ATAS targets.

Two surfaces:
- Module-level shims (``ssh_cmd``, ``ssh_powershell``, ...) backed by a cached
  ``default_client()`` built from .env (legacy single-target).
- ``make_client(target)`` for per-target clients (multi-target).

ATAS-specific safety gate ``atas_is_running()`` is preserved.
"""

from __future__ import annotations

from pathlib import Path

from cli_anything_core.ssh import SshClient, SshError
from cli_anything_core.ssh_powershell import (
    resolve_powershell_path as _core_resolve,
)
from cli_anything_core.ssh_powershell import scp_from_powershell as _core_scp_from
from cli_anything_core.ssh_powershell import scp_to_powershell as _core_scp_to
from cli_anything_core.ssh_powershell import ssh_powershell as _core_ssh_ps
from cli_anything_core.targets import Target

from . import config

__all__ = [
    "SshClient",
    "SshError",
    "atas_is_running",
    "default_client",
    "make_client",
    "ping_vm",
    "resolve_powershell_path",
    "scp_from_vm",
    "scp_to_vm",
    "ssh_cmd",
    "ssh_ok",
    "ssh_powershell",
]

_default: SshClient | None = None


def default_client() -> SshClient:
    """Return a cached SshClient built from .env config (single-target legacy)."""
    global _default
    if _default is None:
        _default = SshClient(
            user=config.ATAS_USER,
            host=config.ATAS_HOST,
            port=22,
            ssh_timeout=config.ATAS_SSH_TIMEOUT,
            scp_timeout=config.ATAS_SCP_TIMEOUT,
        )
    return _default


def make_client(target: Target) -> SshClient:
    """Build an SshClient for a Target from the TOML targets file."""
    return SshClient(
        user=target.user,
        host=target.host,
        port=target.port,
        ssh_timeout=config.ATAS_SSH_TIMEOUT,
        scp_timeout=config.ATAS_SCP_TIMEOUT,
    )


# --- Legacy module-level shims --------------------------------------------------


def ssh_cmd(cmd: str, timeout: int | None = None) -> str:
    return default_client().ssh_cmd(cmd, timeout=timeout)


def ssh_powershell(script: str, timeout: int | None = None) -> str:
    return _core_ssh_ps(default_client(), script, timeout=timeout)


def resolve_powershell_path(expr: str) -> str:
    return _core_resolve(default_client(), expr)


def scp_to_vm(local_path: str | Path, remote_powershell_expr: str) -> str:
    return _core_scp_to(default_client(), local_path, remote_powershell_expr)


def scp_from_vm(remote_powershell_expr: str, local_path: str | Path) -> str:
    return _core_scp_from(default_client(), remote_powershell_expr, local_path)


def ping_vm(port: int = 22, timeout: float = 3.0) -> bool:
    return default_client().ping(timeout=timeout)


def ssh_ok() -> bool:
    return default_client().ok()


def atas_is_running(client: SshClient | None = None) -> bool:
    """Check if ATAS.exe is currently running on the Windows host.

    Critical safety gate: many operations (deploy, cache-clear) are unsafe
    while ATAS is running with live positions.
    """
    c = client or default_client()
    try:
        out = _core_ssh_ps(
            c,
            "if (Get-Process -Name 'ATAS*' -ErrorAction SilentlyContinue) "
            "{ Write-Output 'running' } else { Write-Output 'stopped' }",
            timeout=10,
        )
        return out.strip() == "running"
    except SshError:
        return False
