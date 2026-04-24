"""VM status helpers: ping, SSH, ATAS process inspection."""

from __future__ import annotations

import json

from .. import ssh


def probe() -> dict:
    """Full status probe — ping → SSH → ATAS process."""
    data: dict = {
        "host": ssh.config.ATAS_HOST,
        "user": ssh.config.ATAS_USER,
        "ping": ssh.ping_vm(),
    }
    if not data["ping"]:
        data["ssh"] = False
        data["atas_running"] = False
        return data

    data["ssh"] = ssh.ssh_ok()
    if not data["ssh"]:
        data["atas_running"] = False
        return data

    try:
        raw = ssh.ssh_powershell(
            "Get-Process -Name 'ATAS*' -ErrorAction SilentlyContinue "
            "| Select-Object Name, Id, "
            "@{N='MemoryMB';E={[math]::Round($_.WorkingSet64/1MB,0)}}, "
            "@{N='StartTime';E={$_.StartTime.ToString('yyyy-MM-dd HH:mm')}} "
            "| ConvertTo-Json"
        )
    except ssh.SshError:
        data["atas_running"] = False
        return data

    if not raw:
        data["atas_running"] = False
        return data

    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        parsed = None

    if parsed:
        if isinstance(parsed, dict):
            parsed = [parsed]
        data["atas_running"] = True
        data["atas_processes"] = parsed
    else:
        data["atas_running"] = False
    return data
