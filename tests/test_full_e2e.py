"""Opt-in end-to-end tests against the real ATAS Windows host.

Enabled with::

    ATAS_E2E=1 pytest tests/test_full_e2e.py -v

Requires a populated `.env` and an actual reachable Windows host.
"""

from __future__ import annotations

import json
import os

import pytest
from click.testing import CliRunner

from cli_anything_atas.cli import cli

RUN_E2E = os.getenv("ATAS_E2E") == "1"
pytestmark = pytest.mark.skipif(not RUN_E2E, reason="set ATAS_E2E=1 to run")


def _json_payload(output: str) -> dict:
    return json.loads(output.splitlines()[-1])


def test_e2e_vm_ping_reachable() -> None:
    runner = CliRunner()
    result = runner.invoke(cli, ["vm-ping", "--json"])
    assert result.exit_code == 0, result.output
    payload = _json_payload(result.output)
    assert payload["status"] == "ok"
    assert payload["data"]["tcp_reachable"] is True
    assert payload["data"]["ssh_ok"] is True


def test_e2e_status_has_shape() -> None:
    runner = CliRunner()
    result = runner.invoke(cli, ["status", "--json"])
    assert result.exit_code == 0, result.output
    data = _json_payload(result.output)["data"]
    assert "atas_running" in data
    assert "deployed_dlls" in data


def test_e2e_list_deployed_returns_list() -> None:
    runner = CliRunner()
    result = runner.invoke(cli, ["list", "--deployed", "--json"])
    assert result.exit_code == 0, result.output
    data = _json_payload(result.output)["data"]
    assert "count" in data


def test_e2e_sqlite_inspect() -> None:
    """Only meaningful if prevol.db exists on the host."""
    runner = CliRunner()
    result = runner.invoke(cli, ["sqlite-inspect", "--json"])
    # Accept error for missing DB; assert structured output either way.
    payload = _json_payload(result.output)
    assert payload["status"] in {"ok", "error"}
