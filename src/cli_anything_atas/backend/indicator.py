"""Indicator discovery + metadata (local filesystem)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .. import config


@dataclass
class IndicatorInfo:
    name: str
    path: str
    has_csproj: bool
    source_file: str | None
    dll_local: str | None
    dll_size_kb: float | None
    dll_built: str | None
    display_name: str | None = None

    def to_dict(self) -> dict:
        return self.__dict__.copy()


_DISPLAY_RE = re.compile(r'DisplayName\("([^"]+)"\)')


def find_indicator_dir(name: str) -> Path | None:
    root = config.INDICATORS_ROOT
    for candidate in (root / name, root / f"JK-ATAS-{name}"):
        if candidate.is_dir():
            return candidate
    return None


def find_cs_file(indicator_dir: Path) -> Path | None:
    files = list(indicator_dir.glob("*.cs"))
    if not files:
        return None
    # Prefer a file matching the directory name
    for f in files:
        if f.stem == indicator_dir.name:
            return f
    return files[0]


def find_local_dll(indicator_dir: Path) -> Path | None:
    release = indicator_dir / "bin" / "Release" / "net8.0-windows"
    if not release.is_dir():
        return None
    dlls = [d for d in release.glob("*.dll") if d.name.startswith("JK-")]
    return dlls[0] if dlls else None


def _extract_display_name(cs_file: Path) -> str | None:
    try:
        text = cs_file.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    m = _DISPLAY_RE.search(text)
    return m.group(1) if m else None


def describe(indicator_dir: Path) -> IndicatorInfo:
    csprojs = list(indicator_dir.glob("*.csproj"))
    cs_file = find_cs_file(indicator_dir)
    dll = find_local_dll(indicator_dir)

    dll_size = None
    dll_built = None
    if dll:
        st = dll.stat()
        dll_size = round(st.st_size / 1024, 1)
        dll_built = datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds")

    display = _extract_display_name(cs_file) if cs_file else None

    return IndicatorInfo(
        name=indicator_dir.name,
        path=str(indicator_dir),
        has_csproj=bool(csprojs),
        source_file=cs_file.name if cs_file else None,
        dll_local=dll.name if dll else None,
        dll_size_kb=dll_size,
        dll_built=dll_built,
        display_name=display,
    )


def iter_indicators() -> list[IndicatorInfo]:
    root = config.INDICATORS_ROOT
    if not root.is_dir():
        return []
    return [
        describe(d)
        for d in sorted(root.iterdir())
        if d.is_dir() and d.name.startswith("JK-ATAS-")
    ]
