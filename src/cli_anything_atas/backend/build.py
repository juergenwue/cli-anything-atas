"""Local `dotnet build` for ATAS indicator projects.

Thin adapter around `cli_anything_core.dotnet_build` that fills in the
ATAS-specific defaults (`config.INDICATORS_ROOT`, `JK-ATAS-` prefix,
`config.ATAS_BUILD_TIMEOUT`).
"""

from __future__ import annotations

from pathlib import Path

from cli_anything_core import dotnet_build as _core
from cli_anything_core.dotnet_build import BuildResult

from .. import config

_PREFIX = "JK-ATAS-"

__all__ = ["BuildResult", "find_csproj", "iter_project_dirs", "run_build", "config"]


def find_csproj(name: str) -> Path | None:
    """Find the .csproj for an ATAS indicator by short or full name."""
    return _core.find_csproj(name, root=config.INDICATORS_ROOT, prefix=_PREFIX)


def iter_project_dirs() -> list[Path]:
    """List ATAS indicator project directories under `config.INDICATORS_ROOT`."""
    return _core.iter_project_dirs(config.INDICATORS_ROOT, prefix=_PREFIX)


def run_build(csproj: Path, timeout: int | None = None) -> BuildResult:
    """Run `dotnet build -c Release` for `csproj`."""
    return _core.run_build(csproj, timeout=timeout or config.ATAS_BUILD_TIMEOUT)
