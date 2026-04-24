"""`cliatas build` - dotnet build one or all ATAS indicator projects."""

from __future__ import annotations

import click

from ..backend import build as build_be
from ..output import emit_error, emit_ok


@click.command("build", help="Build an ATAS indicator via `dotnet build -c Release`.")
@click.argument("name", required=False)
@click.option("--all", "build_all", is_flag=True, help="Build every JK-ATAS-* project.")
@click.option("--json", "json_mode", is_flag=True)
def build_cmd(name: str | None, build_all: bool, json_mode: bool) -> None:
    if build_all:
        projects = build_be.iter_project_dirs()
        if not projects:
            emit_error(
                code="no_projects",
                message="No JK-ATAS-* projects with .csproj found.",
                json_mode=json_mode,
                details={"root": str(build_be.config.INDICATORS_ROOT)},
            )

        results = []
        for d in projects:
            csproj = next(iter(d.glob("*.csproj")))
            r = build_be.run_build(csproj).to_dict()
            r["name"] = d.name
            results.append(r)

        succeeded = sum(1 for r in results if r["success"])
        failed = len(results) - succeeded
        payload = {
            "total": len(results),
            "succeeded": succeeded,
            "failed": failed,
            "results": results,
        }
        if failed:
            emit_error(
                code="build_errors",
                message=f"{failed} of {len(results)} project(s) failed.",
                json_mode=json_mode,
                details=payload,
            )
        emit_ok(payload, json_mode=json_mode)

    if not name:
        emit_error(
            code="name_required",
            message="Provide an indicator name or --all.",
            json_mode=json_mode,
        )

    csproj = build_be.find_csproj(name)
    if csproj is None:
        emit_error(
            code="not_found",
            message=f"No .csproj found for '{name}'.",
            json_mode=json_mode,
            details={"root": str(build_be.config.INDICATORS_ROOT)},
        )

    result = build_be.run_build(csproj).to_dict()
    result["name"] = name
    if not result["success"]:
        emit_error(
            code="build_failed",
            message=(
                result.get("error_message")
                or f"{result['errors']} error(s), {result['warnings']} warning(s)."
            ),
            json_mode=json_mode,
            details=result,
        )
    emit_ok(result, json_mode=json_mode)
