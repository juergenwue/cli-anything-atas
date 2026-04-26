"""Configuration for cli-anything-atas.

Adapted from the mcp-atas FastMCP server (which uses the same conventions
for umlaut-safe PowerShell Join-Path expressions).
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

from cli_anything_core.targets import TargetsFile, load_targets

for candidate in (Path.cwd() / ".env", Path.home() / ".cli-anything-atas.env"):
    if candidate.exists():
        load_dotenv(candidate)
        break

ATAS_HOST: str = os.getenv("ATAS_HOST", "192.168.178.83")
ATAS_USER: str = os.getenv("ATAS_USER", "Juergen")

ATAS_SSH_TIMEOUT: int = int(os.getenv("ATAS_SSH_TIMEOUT", "30"))
ATAS_SCP_TIMEOUT: int = int(os.getenv("ATAS_SCP_TIMEOUT", "60"))
ATAS_BUILD_TIMEOUT: int = int(os.getenv("ATAS_BUILD_TIMEOUT", "120"))

# PowerShell path expressions (resolved on the Windows host)
ATAS_APPDATA = '(Join-Path $env:APPDATA "ATAS")'
ATAS_INDICATORS_DIR = '(Join-Path $env:APPDATA "ATAS\\Indicators")'
ATAS_WORKSPACE_DIR = '(Join-Path $env:APPDATA "ATAS\\Workspaces_v3")'
ATAS_TEMPLATE_DIR = '(Join-Path $env:APPDATA "ATAS\\Chart\\Templates")'
ATAS_DATA_DIR = '(Join-Path $env:APPDATA "ATAS\\Data")'
ATAS_CACHE_DIR = '(Join-Path $env:LOCALAPPDATA "ATAS\\Cache")'
ATAS_PREVOL_DB = '(Join-Path $env:APPDATA "ATAS\\Data\\prevol.db")'

# Local (Linux) paths
INDICATORS_ROOT: Path = Path(
    os.getenv(
        "ATAS_INDICATORS_ROOT",
        os.path.expanduser(
            "~/Dokumente/KI/TRADING_PROJEKTE/ATAS/ATAS-Indikatoren"
        ),
    )
).expanduser()


# --- Multi-target TOML loader ----------------------------------------------------

_targets_cache: TargetsFile | None = None


def targets() -> TargetsFile:
    """Lazy-load the cli-anything targets TOML."""
    global _targets_cache
    if _targets_cache is None:
        _targets_cache = load_targets()
    return _targets_cache


def default_target_name() -> str:
    """Return the default ATAS target name.

    Priority: ATAS_DEFAULT_TARGET env > first target with platforms=["atas"]
    > 'windowsvm' fallback.
    """
    env = os.getenv("ATAS_DEFAULT_TARGET")
    if env:
        return env
    try:
        tf = targets()
    except Exception:
        return "windowsvm"
    for name, t in tf.targets.items():
        if t.supports("atas"):
            return name
    return "windowsvm"
