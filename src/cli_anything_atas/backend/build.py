"""Local `dotnet build` for ATAS indicator projects.

Extracted from mcp-atas/build_tools.py as plain, import-safe helpers.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from .. import config


@dataclass
class BuildResult:
    success: bool
    csproj: str
    directory: str | None = None
    dll_path: str | None = None
    warnings: int = 0
    errors: int = 0
    warning_details: list[str] = field(default_factory=list)
    error_details: list[str] = field(default_factory=list)
    output_tail: str | None = None
    error_message: str | None = None

    def to_dict(self) -> dict:
        return {
            "success": self.success,
            "csproj": self.csproj,
            "directory": self.directory,
            "dll_path": self.dll_path,
            "warnings": self.warnings,
            "errors": self.errors,
            "warning_details": self.warning_details,
            "error_details": self.error_details,
            "output_tail": self.output_tail,
            "error_message": self.error_message,
        }


def find_csproj(name: str) -> Path | None:
    """Find the .csproj for an indicator by short or full name."""
    root = config.INDICATORS_ROOT
    for candidate in (root / name, root / f"JK-ATAS-{name}"):
        if candidate.is_dir():
            csprojs = list(candidate.glob("*.csproj"))
            if csprojs:
                return csprojs[0]
    return None


def iter_project_dirs() -> list[Path]:
    root = config.INDICATORS_ROOT
    if not root.is_dir():
        return []
    return [
        d for d in sorted(root.iterdir())
        if d.is_dir() and d.name.startswith("JK-ATAS-") and list(d.glob("*.csproj"))
    ]


def run_build(csproj: Path, timeout: int | None = None) -> BuildResult:
    """Run `dotnet build -c Release` and parse the result."""
    timeout = timeout or config.ATAS_BUILD_TIMEOUT
    try:
        proc = subprocess.run(
            ["dotnet", "build", str(csproj), "-c", "Release"],
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=str(csproj.parent),
        )
    except subprocess.TimeoutExpired:
        return BuildResult(
            success=False,
            csproj=csproj.name,
            directory=str(csproj.parent),
            error_message=f"Build timeout (>{timeout}s)",
        )
    except OSError as e:
        return BuildResult(
            success=False,
            csproj=csproj.name,
            directory=str(csproj.parent),
            error_message=str(e),
        )

    output = proc.stdout + proc.stderr
    dll_path: str | None = None
    warnings: list[str] = []
    errors: list[str] = []

    for line in output.splitlines():
        line = line.strip()
        if " -> " in line and line.endswith(".dll"):
            dll_path = line.split(" -> ")[-1].strip()
        elif ": warning " in line:
            warnings.append(line)
        elif ": error " in line:
            errors.append(line)

    success = proc.returncode == 0
    return BuildResult(
        success=success,
        csproj=csproj.name,
        directory=str(csproj.parent),
        dll_path=dll_path,
        warnings=len(warnings),
        errors=len(errors),
        warning_details=warnings[:10],
        error_details=errors[:10],
        output_tail=(output[-2000:] if not success else None),
    )
