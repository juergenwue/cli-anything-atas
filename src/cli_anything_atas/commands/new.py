"""`cliatas new` - scaffold a minimal ATAS indicator project.

The goal is a compile-ready skeleton; users flesh out the logic. The skeleton
follows the conventions documented in the global CLAUDE.md (System.Drawing,
SubscribeToDrawingEvents, [DisplayName]).
"""

from __future__ import annotations

from pathlib import Path

import click

from .. import config
from ..output import emit_error, emit_ok

_CSPROJ = """<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <TargetFramework>net8.0-windows</TargetFramework>
    <EnableWindowsTargeting>true</EnableWindowsTargeting>
    <Nullable>enable</Nullable>
    <UseWindowsForms>false</UseWindowsForms>
    <AssemblyName>JK-ATAS-{name}</AssemblyName>
    <RootNamespace>ATAS.Indicators.Technical</RootNamespace>
  </PropertyGroup>
  <ItemGroup>
    <Reference Include="ATAS.Indicators">
      <HintPath>..\\References\\ATAS.Indicators.dll</HintPath>
      <Private>false</Private>
    </Reference>
    <Reference Include="OFT.Rendering">
      <HintPath>..\\References\\OFT.Rendering.dll</HintPath>
      <Private>false</Private>
    </Reference>
  </ItemGroup>
</Project>
"""

_INDICATOR_CS = """using System.ComponentModel;
using System.ComponentModel.DataAnnotations;
using System.Drawing;
using ATAS.Indicators;
using OFT.Rendering.Context;
using OFT.Rendering.Tools;

namespace ATAS.Indicators.Technical
{{
    [DisplayName(\"JK-{name} v0.1.0\")]
    [Category(\"Custom\")]
    public class JK_ATAS_{safe} : Indicator
    {{
        [Display(Name = \"Show label\", GroupName = \"1. General\", Order = 10)]
        public bool ShowLabel {{ get; set; }} = true;

        public JK_ATAS_{safe}() : base(true)
        {{
            DataSeries[0].IsHidden = true;
            EnableCustomDrawing = true;
            SubscribeToDrawingEvents(DrawingLayouts.Final);
        }}

        protected override void OnCalculate(int bar, decimal value)
        {{
            // TODO: implement indicator logic
        }}

        protected override void OnRender(RenderContext context, DrawingLayouts layout)
        {{
            if (layout != DrawingLayouts.Final || ChartInfo == null) return;
            if (!ShowLabel) return;
            var font = new RenderFont(\"Arial\", 10, FontStyle.Bold);
            context.DrawString(\"JK-{name}\", font, Color.White, 10, 10);
        }}
    }}
}}
"""


def _safe_ident(name: str) -> str:
    return "".join(ch if ch.isalnum() else "_" for ch in name).strip("_") or "Indicator"


@click.command("new", help="Scaffold a new JK-ATAS-<name> indicator project.")
@click.argument("name")
@click.option(
    "--root",
    type=click.Path(file_okay=False, path_type=Path),
    default=None,
    help="Override ATAS_INDICATORS_ROOT.",
)
@click.option("--json", "json_mode", is_flag=True)
def new_cmd(name: str, root: Path | None, json_mode: bool) -> None:
    if not name or name.startswith("-"):
        emit_error(code="invalid_name", message=f"Invalid name: {name!r}", json_mode=json_mode)

    base = (root or config.INDICATORS_ROOT).expanduser()
    project_dir = base / f"JK-ATAS-{name}"
    if project_dir.exists():
        emit_error(
            code="already_exists",
            message=f"Project directory already exists: {project_dir}",
            json_mode=json_mode,
        )

    project_dir.mkdir(parents=True)
    safe = _safe_ident(name)

    csproj_path = project_dir / f"JK-ATAS-{name}.csproj"
    cs_path = project_dir / f"JK-ATAS-{name}.cs"
    csproj_path.write_text(_CSPROJ.format(name=name), encoding="utf-8")
    cs_path.write_text(_INDICATOR_CS.format(name=name, safe=safe), encoding="utf-8")

    emit_ok(
        {
            "name": f"JK-ATAS-{name}",
            "path": str(project_dir),
            "csproj": csproj_path.name,
            "source": cs_path.name,
        },
        json_mode=json_mode,
    )
