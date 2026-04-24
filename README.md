# cli-anything-atas

Agent-friendly CLI harness for ATAS indicator development: scaffold, build,
deploy, and monitor custom indicators on a Windows ATAS host from Linux.

Part of the [CLI-Anything](https://github.com/HKUDS/CLI-Anything) ecosystem.

## Install

```bash
pip install cli-anything-atas
```

## Prerequisites

- Debian/Linux dev host with .NET 8 SDK (`dotnet build` runs locally)
- Windows host running ATAS, reachable via SSH
- Environment: `ATAS_HOST`, `ATAS_USER`, `ATAS_INDICATORS_ROOT`
  (copy `.env.example` as a starting point)

## Commands

| Command | Purpose |
|---|---|
| `cliatas vm-ping` | TCP + SSH reachability probe. |
| `cliatas status` | VM + ATAS process + deployed DLLs snapshot. |
| `cliatas new <name>` | Scaffold a compile-ready `JK-ATAS-<name>` project. |
| `cliatas list [--deployed]` | Local `.csproj` projects or remote VM DLLs. |
| `cliatas build [name] [--all]` | `dotnet build -c Release`. |
| `cliatas deploy <name>` | Build + SCP DLL, with `--clear-cache` and `--force`. |
| `cliatas cache-clear` | Empty `$LOCALAPPDATA\ATAS\Cache`. |
| `cliatas refs-update` | SCP ATAS reference DLLs from VM into local `References/`. |
| `cliatas sqlite-inspect` | Schema + row counts of `prevol.db` (read-only copy). |
| `cliatas sqlite-query "SELECT …"` | Read-only query against `prevol.db`. |

All commands accept `--json` for machine-readable output following the
envelope `{"status":"ok"|"error", …}`.

## Safety

`deploy`, `cache-clear` (and any operation that mutates the VM) refuse to
run while ATAS is live unless `--force` is given. Rationale: ATAS can hold
file-system locks on custom DLLs and cache entries; swapping them while
the process is alive tends to produce phantom indicators or crashes.

`sqlite-inspect` and `sqlite-query` avoid that entirely: they SCP
`prevol.db` to a local tmp copy and open it as `mode=ro&immutable=1`, so
they never compete with ATAS for the lock.

## Testing

```bash
pip install -e ".[dev]"
pytest tests/test_core.py -v            # 36 mocked-SSH tests, no VM required
ATAS_E2E=1 pytest tests/test_full_e2e.py # opt-in against a real VM
```

## Agent integration

See [`SKILL.md`](./SKILL.md) for the agent-facing contract: triggers,
decision tree, known failure modes, and the stable error-code taxonomy.
