"""Multi-target deploy tests for cliatas."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from click.testing import CliRunner

from cli_anything_atas import config as atas_config
from cli_anything_atas.cli import cli


@pytest.fixture
def fake_dll(tmp_path: Path, monkeypatch) -> Path:
    """Create a fake JK-ATAS-Demo project tree with a pre-built DLL."""
    root = tmp_path / "ind-root"
    proj = root / "JK-ATAS-Demo"
    bin_dir = proj / "bin" / "Release" / "net8.0-windows"
    bin_dir.mkdir(parents=True)
    (proj / "JK-ATAS-Demo.csproj").write_text("<Project/>", encoding="utf-8")
    dll = bin_dir / "JK-ATAS-Demo.dll"
    dll.write_bytes(b"MZ\x90\x00")  # 4 bytes
    monkeypatch.setattr(atas_config, "INDICATORS_ROOT", root)
    return dll


def test_deploy_default_target_skip_build(fake_ssh, fake_dll: Path) -> None:
    fake_ssh.on(
        r"if \(Test-Path \$f\)",
        f"{fake_dll.stat().st_size}\t2026-04-26T00:00:00",
    )
    runner = CliRunner()
    result = runner.invoke(
        cli, ["deploy", "Demo", "--skip-build", "--json"]
    )
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output.splitlines()[-1])
    assert payload["status"] == "ok"
    targets = payload["data"]["targets"]
    assert len(targets) == 1
    assert targets[0]["target"] == "windowsvm"
    assert targets[0]["verified"] is True


def test_deploy_unknown_target_errors(fake_ssh, fake_dll: Path) -> None:
    runner = CliRunner()
    result = runner.invoke(
        cli, ["deploy", "Demo", "--target", "doesnotexist", "--skip-build", "--json"]
    )
    assert result.exit_code != 0
    payload = json.loads(result.output.splitlines()[-1])
    assert payload["status"] == "error"
    assert payload["error"]["code"] == "target_not_found"


def test_deploy_atas_running_blocks_without_force(fake_ssh, fake_dll: Path) -> None:
    fake_ssh.atas_running = True
    runner = CliRunner()
    result = runner.invoke(
        cli, ["deploy", "Demo", "--skip-build", "--json"]
    )
    assert result.exit_code != 0
    payload = json.loads(result.output.splitlines()[-1])
    assert payload["error"]["code"] == "atas_running"


def test_deploy_force_bypasses_atas_running(fake_ssh, fake_dll: Path) -> None:
    fake_ssh.atas_running = True
    fake_ssh.on(
        r"if \(Test-Path \$f\)",
        f"{fake_dll.stat().st_size}\t2026-04-26T00:00:00",
    )
    runner = CliRunner()
    result = runner.invoke(
        cli, ["deploy", "Demo", "--skip-build", "--force", "--json"]
    )
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output.splitlines()[-1])
    assert payload["status"] == "ok"
