---
name: cli-anything-atas
description: Scaffold, build, deploy, and introspect ATAS custom indicators from Linux over SSH.
triggers:
  - "build ATAS indicator"
  - "deploy ATAS DLL"
  - "ATAS cache clear"
  - "query prevol.db"
  - "ATAS VM status"
entry_point: cliatas
---

# cli-anything-atas — Agent Skill

`cliatas` wraps a Linux → Windows workflow for ATAS custom indicators:
`dotnet build` locally (thanks to `EnableWindowsTargeting=true`), then SCP
the DLL to the Windows host and (optionally) invalidate the ATAS cache.

## Preconditions

- Windows host with ATAS installed; OpenSSH reachable.
- Local .NET 8 SDK with Windows Targeting enabled.
- `.env` with:
  - `ATAS_HOST`, `ATAS_USER`
  - `ATAS_INDICATORS_ROOT` (local root folder of your indicator projects)
- ATAS reference DLLs in `References/` (run `cliatas refs-update` to sync
  them from the VM the first time).

## Command surface

| Command | Purpose |
|---|---|
| `vm-ping` | TCP + SSH reachability probe. |
| `status` | VM + ATAS process state + deployed DLLs. |
| `new <name>` | Scaffold `JK-ATAS-<name>/` (csproj + minimal .cs). |
| `list [--deployed]` | Local `.csproj` projects or remote `.dll`s. |
| `build <name>` | `dotnet build -c Release`. |
| `deploy <name> [--clear-cache] [--force]` | Build + SCP DLL + optional cache bust. |
| `cache-clear [--force]` | Empty `$LOCALAPPDATA\ATAS\Cache`. |
| `refs-update` | Sync ATAS reference DLLs from VM into local `References/`. |
| `sqlite-inspect` | Schema + row counts of `prevol.db` (read-only). |
| `sqlite-query "SELECT …"` | Read-only query against `prevol.db`. |

## Decision tree

1. **Fresh clone** → `cliatas refs-update` to fill `References/`.
2. **New indicator** → `cliatas new Foo` → edit code → `cliatas deploy Foo --clear-cache`.
3. **Quick rebuild** → `cliatas deploy <name>` (build+SCP in one go).
4. **Diagnose stale cache** → `cliatas status` (see deployed mtimes),
   then `cliatas cache-clear` after closing ATAS.
5. **Inspect volume profile DB** → `sqlite-inspect` then `sqlite-query "SELECT … FROM pre_volume"`.

## Known failure modes

- **ATAS holds DLL locks** — deployment silently "works" but changes are
  not visible. `deploy` refuses to run while ATAS is alive unless
  `--force` is passed. Prefer closing ATAS first.
- **Cache staleness** — ATAS caches compiled custom indicators under
  `$LOCALAPPDATA\ATAS\Cache`. After deploying, either run
  `cache-clear` or chain `deploy --clear-cache`. Both refuse while
  ATAS is running unless `--force`.
- **Umlaut paths** — all Windows paths are resolved server-side via
  `PowerShell Join-Path $env:APPDATA`, so `Jürgen`-style folders work
  without locale fiddling.
- **`prevol.db` locked** — ATAS may hold a writer lock. `sqlite-inspect`
  and `sqlite-query` SCP the file to a local tmp copy and open it as
  `mode=ro&immutable=1`, so they never compete with ATAS for the lock.
- **Missing references** — if `dotnet build` fails with unresolved
  `ATAS.Indicators` or `OFT.Rendering` types, run `cliatas refs-update`.

## JSON envelope

Same as `climt5`: one line of `{"status":"ok"|"error", ...}`. Error codes
include `atas_running`, `scp_failed`, `build_failed`, `unknown_table`,
`read_only`, `query_failed`.
