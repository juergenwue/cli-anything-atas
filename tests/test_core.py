"""Core test suite for cli-anything-atas.

These tests do NOT touch a real VM and do NOT invoke `dotnet build`.
E2E tests against the actual ATAS host live in `test_full_e2e.py`
and are opt-in via `ATAS_E2E=1`.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from click.testing import CliRunner

from cli_anything_atas import config as atas_config
from cli_anything_atas.backend import build as build_be
from cli_anything_atas.backend import indicator as ind_be
from cli_anything_atas.cli import cli
from cli_anything_atas.output import Envelope


# ---------------------------------------------------------------------------
# Click argparse surface
# ---------------------------------------------------------------------------

def test_help_lists_all_commands() -> None:
    runner = CliRunner()
    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    for cmd in (
        "vm-ping",
        "status",
        "build",
        "deploy",
        "list",
        "new",
        "sqlite-inspect",
        "sqlite-query",
        "cache-clear",
        "refs-update",
    ):
        assert cmd in result.output


@pytest.mark.parametrize(
    "cmd",
    [
        ["vm-ping", "--help"],
        ["status", "--help"],
        ["build", "--help"],
        ["deploy", "--help"],
        ["list", "--help"],
        ["new", "--help"],
        ["sqlite-inspect", "--help"],
        ["sqlite-query", "--help"],
        ["cache-clear", "--help"],
        ["refs-update", "--help"],
    ],
)
def test_subcommand_help(cmd: list[str]) -> None:
    runner = CliRunner()
    result = runner.invoke(cli, cmd)
    assert result.exit_code == 0


def test_build_without_name_or_all_errors(fake_ssh) -> None:
    runner = CliRunner()
    result = runner.invoke(cli, ["build", "--json"])
    assert result.exit_code != 0
    payload = json.loads(result.output.splitlines()[-1])
    assert payload["status"] == "error"
    assert payload["error"]["code"] in {"name_required", "no_projects"}


def test_deploy_requires_name() -> None:
    runner = CliRunner()
    result = runner.invoke(cli, ["deploy"])
    assert result.exit_code != 0


def test_new_requires_name() -> None:
    runner = CliRunner()
    result = runner.invoke(cli, ["new"])
    assert result.exit_code != 0


# ---------------------------------------------------------------------------
# Envelope contract
# ---------------------------------------------------------------------------

def test_envelope_ok_validates() -> None:
    env = Envelope(status="ok", data={"foo": 1})
    payload = env.model_dump(exclude_none=True)
    assert payload == {"status": "ok", "data": {"foo": 1}}


def test_envelope_error_validates() -> None:
    env = Envelope.model_validate(
        {"status": "error", "error": {"code": "x", "message": "boom"}}
    )
    assert env.error is not None


# ---------------------------------------------------------------------------
# vm-ping / status with fake SSH
# ---------------------------------------------------------------------------

def test_vm_ping_reports_reachable(fake_ssh) -> None:
    fake_ssh.on(r"Write-Output 'OK'", "OK")
    runner = CliRunner()
    result = runner.invoke(cli, ["vm-ping", "--json"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output.splitlines()[-1])
    assert payload["status"] == "ok"
    entry = payload["data"]["targets"][0]
    assert entry["tcp_reachable"] is True
    assert entry["ssh_ok"] is True


def test_status_with_atas_stopped(fake_ssh) -> None:
    fake_ssh.on(r"Write-Output 'OK'", "OK")
    fake_ssh.on(r"Get-Process -Name 'ATAS", "")  # no output -> not running
    fake_ssh.on(r"Get-ChildItem", "")  # empty deployed list
    runner = CliRunner()
    result = runner.invoke(cli, ["status", "--json"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output.splitlines()[-1])
    assert payload["status"] == "ok"
    entry = payload["data"]["targets"][0]
    assert entry["atas_running"] is False
    assert entry["deployed_dlls"] == []


def test_status_with_atas_running(fake_ssh) -> None:
    fake_ssh.on(r"Write-Output 'OK'", "OK")
    fake_ssh.on(
        r"Get-Process -Name 'ATAS",
        json.dumps({"Name": "ATAS", "Id": 1234, "MemoryMB": 512, "StartTime": "2026-04-24 09:00"}),
    )
    fake_ssh.on(
        r"Get-ChildItem",
        "JK-ATAS-Demo.dll\t45000\t2026-04-24T08:00:00+00:00",
    )
    runner = CliRunner()
    result = runner.invoke(cli, ["status", "--json"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output.splitlines()[-1])
    entry = payload["data"]["targets"][0]
    assert entry["atas_running"] is True
    assert entry["atas_processes"][0]["Id"] == 1234
    assert entry["deployed_dlls"][0]["name"] == "JK-ATAS-Demo.dll"


# ---------------------------------------------------------------------------
# deploy safety gate
# ---------------------------------------------------------------------------

def test_deploy_refuses_when_atas_running(fake_ssh) -> None:
    fake_ssh.atas_running = True
    runner = CliRunner()
    result = runner.invoke(cli, ["deploy", "SomeIndicator", "--json"])
    assert result.exit_code != 0
    payload = json.loads(result.output.splitlines()[-1])
    assert payload["error"]["code"] == "atas_running"


# ---------------------------------------------------------------------------
# list --deployed (VM side)
# ---------------------------------------------------------------------------

def test_list_deployed_parses_vm_entries(fake_ssh) -> None:
    fake_ssh.on(
        r"Get-ChildItem",
        "JK-ATAS-Alpha.dll\t10000\t2026-04-23T12:00:00+00:00\n"
        "JK-ATAS-Beta.dll\t20000\t2026-04-24T08:00:00+00:00",
    )
    runner = CliRunner()
    result = runner.invoke(cli, ["list", "--deployed", "--json"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output.splitlines()[-1])
    assert payload["status"] == "ok"
    entry = payload["data"]["targets"][0]
    assert entry["count"] == 2


def test_list_local_uses_indicators_root(tmp_path: Path, monkeypatch) -> None:
    root = tmp_path / "ind-root"
    (root / "JK-ATAS-Foo").mkdir(parents=True)
    (root / "JK-ATAS-Foo" / "JK-ATAS-Foo.csproj").write_text("<Project/>", encoding="utf-8")
    (root / "JK-ATAS-Foo" / "JK-ATAS-Foo.cs").write_text(
        '[DisplayName("JK-Foo v1.0")]\n', encoding="utf-8"
    )
    monkeypatch.setattr(atas_config, "INDICATORS_ROOT", root)

    runner = CliRunner()
    result = runner.invoke(cli, ["list", "--json"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output.splitlines()[-1])
    data = payload["data"]
    assert data["count"] == 1
    first = data["indicators"][0]
    assert first["name"] == "JK-ATAS-Foo"
    assert first["has_csproj"] is True
    assert first["display_name"] == "JK-Foo v1.0"


# ---------------------------------------------------------------------------
# backend helpers (pure, no SSH)
# ---------------------------------------------------------------------------

def test_find_csproj_matches_short_or_full_name(tmp_path: Path, monkeypatch) -> None:
    root = tmp_path / "ind"
    (root / "JK-ATAS-Demo").mkdir(parents=True)
    (root / "JK-ATAS-Demo" / "JK-ATAS-Demo.csproj").write_text("", encoding="utf-8")
    monkeypatch.setattr(atas_config, "INDICATORS_ROOT", root)

    assert build_be.find_csproj("Demo") is not None
    assert build_be.find_csproj("JK-ATAS-Demo") is not None
    assert build_be.find_csproj("Missing") is None


def test_indicator_describe_extracts_display_name(tmp_path: Path) -> None:
    d = tmp_path / "JK-ATAS-X"
    d.mkdir()
    (d / "JK-ATAS-X.csproj").write_text("<Project/>", encoding="utf-8")
    (d / "JK-ATAS-X.cs").write_text(
        'class X { [DisplayName("JK-X v2.3")] void M() {} }', encoding="utf-8"
    )
    info = ind_be.describe(d)
    assert info.name == "JK-ATAS-X"
    assert info.has_csproj is True
    assert info.display_name == "JK-X v2.3"


# ---------------------------------------------------------------------------
# `new` scaffold
# ---------------------------------------------------------------------------

def test_new_scaffolds_project(tmp_path: Path) -> None:
    runner = CliRunner()
    result = runner.invoke(
        cli,
        ["new", "Demo", "--root", str(tmp_path), "--json"],
    )
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output.splitlines()[-1])
    data = payload["data"]
    project = Path(data["path"])
    assert project.is_dir()
    assert (project / "JK-ATAS-Demo.csproj").is_file()
    assert (project / "JK-ATAS-Demo.cs").is_file()


def test_new_refuses_existing(tmp_path: Path) -> None:
    (tmp_path / "JK-ATAS-Exists").mkdir()
    runner = CliRunner()
    result = runner.invoke(
        cli,
        ["new", "Exists", "--root", str(tmp_path), "--json"],
    )
    assert result.exit_code != 0
    payload = json.loads(result.output.splitlines()[-1])
    assert payload["error"]["code"] == "already_exists"


# ---------------------------------------------------------------------------
# cache-clear
# ---------------------------------------------------------------------------


def test_cache_clear_refuses_when_atas_running(fake_ssh) -> None:
    fake_ssh.atas_running = True
    runner = CliRunner()
    result = runner.invoke(cli, ["cache-clear", "--json"])
    assert result.exit_code != 0
    payload = json.loads(result.output.splitlines()[-1])
    assert payload["error"]["code"] == "atas_running"


def test_cache_clear_runs_when_stopped(fake_ssh) -> None:
    fake_ssh.on(r"Remove-Item", "cleared:7")
    runner = CliRunner()
    result = runner.invoke(cli, ["cache-clear", "--json"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output.splitlines()[-1])
    assert payload["status"] == "ok"
    assert payload["data"]["cleared_files"] == 7


def test_cache_clear_force_bypass(fake_ssh) -> None:
    fake_ssh.atas_running = True
    fake_ssh.on(r"Remove-Item", "cleared:3")
    runner = CliRunner()
    result = runner.invoke(cli, ["cache-clear", "--force", "--json"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output.splitlines()[-1])
    assert payload["data"]["cleared_files"] == 3
    assert payload["data"]["atas_was_running"] is True


# ---------------------------------------------------------------------------
# refs-update
# ---------------------------------------------------------------------------


def test_refs_update_syncs_known_dlls(fake_ssh, tmp_path: Path) -> None:
    # find-remote script returns "path\tsize\tmtime"; scp captures the copy.
    fake_ssh.on(
        r"Get-ChildItem -Path \$root -Filter 'ATAS.Indicators.dll'",
        "C:\\Program Files\\ATAS\\ATAS.Indicators.dll\t123456\t2026-04-24T09:00:00+00:00",
    )
    # Remaining DLLs treated as missing.
    fake_ssh.on(r"Get-ChildItem -Path \$root -Filter '.*\.dll'", "MISSING")
    # scp_from_vm passes remote as single-quoted literal; dispatch key is scp:<expr>.
    fake_ssh.on(r"scp:'C:", "ok")

    dest = tmp_path / "References"
    runner = CliRunner()
    result = runner.invoke(
        cli,
        ["refs-update", "--dest", str(dest), "--name", "ATAS.Indicators.dll", "--json"],
    )
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output.splitlines()[-1])
    data = payload["data"]
    assert data["synced"][0]["name"] == "ATAS.Indicators.dll"
    assert data["synced"][0]["size_bytes"] == 123456
    assert dest.is_dir()


def test_refs_update_reports_missing(fake_ssh, tmp_path: Path) -> None:
    fake_ssh.on(r"Get-ChildItem -Path \$root -Filter", "MISSING")
    runner = CliRunner()
    result = runner.invoke(
        cli,
        [
            "refs-update",
            "--dest",
            str(tmp_path / "References"),
            "--name",
            "Nonexistent.dll",
            "--json",
        ],
    )
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output.splitlines()[-1])
    assert payload["data"]["missing"] == ["Nonexistent.dll"]
    assert payload["data"]["synced"] == []


# ---------------------------------------------------------------------------
# sqlite-inspect / sqlite-query (local DB after scp_from_vm)
# ---------------------------------------------------------------------------


@pytest.fixture
def fake_prevol_db(fake_ssh, tmp_path: Path, monkeypatch):
    """Create a tiny prevol.db and make scp_from_vm copy it to the tmp target."""
    import shutil
    import sqlite3

    src_db = tmp_path / "source_prevol.db"
    conn = sqlite3.connect(src_db)
    conn.executescript(
        """
        CREATE TABLE pre_volume (id INTEGER PRIMARY KEY, instrument TEXT, volume REAL);
        INSERT INTO pre_volume (instrument, volume) VALUES ('MNQ', 1000.5), ('ES', 2500.0);
        CREATE TABLE sessions (id INTEGER, day TEXT);
        INSERT INTO sessions VALUES (1, '2026-04-23');
        """
    )
    conn.commit()
    conn.close()

    # Patch prevol.fetch_db so it doesn't hit the fake_ssh (which would need scp rules).
    from cli_anything_atas.backend import prevol as prevol_be

    def fake_fetch_db(target_dir: Path | None = None) -> Path:
        target = tmp_path / "fetched_prevol.db"
        shutil.copy(src_db, target)
        return target

    monkeypatch.setattr(prevol_be, "fetch_db", fake_fetch_db)
    return src_db


def test_sqlite_inspect_lists_tables(fake_prevol_db) -> None:
    runner = CliRunner()
    result = runner.invoke(cli, ["sqlite-inspect", "--json"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output.splitlines()[-1])
    names = [t["name"] for t in payload["data"]["tables"]]
    assert "pre_volume" in names
    assert "sessions" in names
    pv = next(t for t in payload["data"]["tables"] if t["name"] == "pre_volume")
    assert pv["row_count"] == 2
    assert pv["known"] is True
    assert any(c["name"] == "instrument" for c in pv["columns"])


def test_sqlite_inspect_unknown_table_errors(fake_prevol_db) -> None:
    runner = CliRunner()
    result = runner.invoke(cli, ["sqlite-inspect", "--table", "nope", "--json"])
    assert result.exit_code != 0
    payload = json.loads(result.output.splitlines()[-1])
    assert payload["error"]["code"] == "unknown_table"


def test_sqlite_query_returns_rows(fake_prevol_db) -> None:
    runner = CliRunner()
    result = runner.invoke(
        cli,
        [
            "sqlite-query",
            "SELECT instrument, volume FROM pre_volume ORDER BY volume DESC",
            "--json",
        ],
    )
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output.splitlines()[-1])
    data = payload["data"]
    assert data["columns"] == ["instrument", "volume"]
    assert data["rows"][0] == ["ES", 2500.0]
    assert data["row_count"] == 2
    assert data["truncated"] is False


def test_sqlite_query_rejects_writes(fake_prevol_db) -> None:
    runner = CliRunner()
    result = runner.invoke(
        cli,
        ["sqlite-query", "DELETE FROM pre_volume", "--json"],
    )
    assert result.exit_code != 0
    payload = json.loads(result.output.splitlines()[-1])
    assert payload["error"]["code"] == "read_only"


def test_sqlite_query_truncates_beyond_limit(fake_prevol_db) -> None:
    runner = CliRunner()
    result = runner.invoke(
        cli,
        ["sqlite-query", "SELECT * FROM pre_volume", "--limit", "1", "--json"],
    )
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output.splitlines()[-1])
    assert payload["data"]["row_count"] == 1
    assert payload["data"]["truncated"] is True
