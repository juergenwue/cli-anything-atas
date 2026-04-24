"""SSH/SCP layer for the Windows ATAS host.

Adapted verbatim from mcp-atas. All Windows paths are resolved server-side
through PowerShell to sidestep Umlaut-locale issues.
"""

from __future__ import annotations

import socket
import subprocess
from pathlib import Path

from . import config


class SshError(RuntimeError):
    """Raised when an SSH/SCP operation fails."""


def ssh_cmd(cmd: str, timeout: int | None = None) -> str:
    timeout = timeout or config.ATAS_SSH_TIMEOUT
    try:
        result = subprocess.run(
            ["ssh", f"{config.ATAS_USER}@{config.ATAS_HOST}", cmd],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as e:
        raise SshError(f"SSH timeout after {timeout}s: {cmd}") from e
    except OSError as e:
        raise SshError(f"SSH invocation failed: {e}") from e
    if result.returncode != 0:
        raise SshError(result.stderr.strip() or f"exit {result.returncode}")
    return result.stdout.strip()


def ssh_powershell(script: str, timeout: int | None = None) -> str:
    timeout = timeout or config.ATAS_SSH_TIMEOUT
    try:
        result = subprocess.run(
            [
                "ssh",
                f"{config.ATAS_USER}@{config.ATAS_HOST}",
                "powershell",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                "-",
            ],
            input=script,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as e:
        raise SshError(f"PowerShell timeout after {timeout}s") from e
    except OSError as e:
        raise SshError(f"PowerShell invocation failed: {e}") from e
    if result.returncode != 0:
        raise SshError(result.stderr.strip() or f"exit {result.returncode}")
    return result.stdout.strip()


def resolve_powershell_path(expr: str) -> str:
    return ssh_powershell(f"Write-Output ({expr})")


def scp_to_vm(local_path: str | Path, remote_powershell_expr: str) -> str:
    resolved = resolve_powershell_path(remote_powershell_expr)
    remote_path = resolved.replace("\\", "/")
    target = f"{config.ATAS_USER}@{config.ATAS_HOST}:{remote_path}"
    try:
        result = subprocess.run(
            ["scp", str(local_path), target],
            capture_output=True,
            text=True,
            timeout=config.ATAS_SCP_TIMEOUT,
        )
    except subprocess.TimeoutExpired as e:
        raise SshError(f"SCP timeout after {config.ATAS_SCP_TIMEOUT}s") from e
    if result.returncode != 0:
        raise SshError(result.stderr.strip() or "scp failed")
    return resolved


def scp_from_vm(remote_powershell_expr: str, local_path: str | Path) -> str:
    resolved = resolve_powershell_path(remote_powershell_expr)
    remote_path = resolved.replace("\\", "/")
    source = f"{config.ATAS_USER}@{config.ATAS_HOST}:{remote_path}"
    try:
        result = subprocess.run(
            ["scp", source, str(local_path)],
            capture_output=True,
            text=True,
            timeout=config.ATAS_SCP_TIMEOUT,
        )
    except subprocess.TimeoutExpired as e:
        raise SshError(f"SCP timeout after {config.ATAS_SCP_TIMEOUT}s") from e
    if result.returncode != 0:
        raise SshError(result.stderr.strip() or "scp failed")
    return resolved


def ping_vm(port: int = 22, timeout: float = 3.0) -> bool:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(timeout)
            return s.connect_ex((config.ATAS_HOST, port)) == 0
    except OSError:
        return False


def ssh_ok() -> bool:
    try:
        return ssh_powershell("Write-Output 'OK'", timeout=10) == "OK"
    except SshError:
        return False


def atas_is_running() -> bool:
    """Check if ATAS.exe is currently running on the Windows host.

    Critical safety gate: many operations (deploy, cache-clear) are unsafe
    while ATAS is running with live positions.
    """
    try:
        out = ssh_powershell(
            "if (Get-Process -Name 'ATAS*' -ErrorAction SilentlyContinue) "
            "{ Write-Output 'running' } else { Write-Output 'stopped' }",
            timeout=10,
        )
        return out.strip() == "running"
    except SshError:
        return False
