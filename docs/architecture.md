# Architecture

`sts-bot` currently has two read-only command-line tools:

- `sts2-probe`: discovers Slay the Spire 2 install/data paths and summarizes saves/logs.
- `sts2-analyze`: normalizes historical run files and produces reports, charts, tables, and exports.
- `sts2-live`: reads live game state from the STS2MCP localhost API when that mod is installed and running.
- `sts2-mod`: installs, disables, re-enables, or removes STS2MCP mod files.
- `sts2-save`: creates timestamped save-data backups, restores selected backups, and copies regular profile saves into modded profiles.

The project is intentionally observability-first. It does not modify saves, automate input, or inject into the game process. Live state comes from the upstream STS2MCP mod rather than a duplicate mod in this repository.

## Package Layout

```text
src/sts_bot/
  __init__.py
  sts2_probe.py   # install/profile/save/log discovery
  analysis.py     # run normalization, reports, charts, exports
  sts2_live.py    # read-only STS2MCP API client
  sts2_mod.py     # STS2MCP mod file install/toggle helper
  sts2_save.py    # timestamped save backup/restore helper
```

The project is managed with `uv`:

```sh
uv sync
uv run sts2-probe snapshot
uv run sts2-analyze report run-summary
uv run sts2-live ping
uv run sts2-mod status
uv run sts2-save backup
```

## Live State

STS2MCP exposes a local REST API at `http://localhost:15526/` when Slay the Spire 2 is running with the mod enabled. `sts2-live` reads the root ping endpoint and the singleplayer or multiplayer state endpoints:

```sh
uv run sts2-live state
uv run sts2-live state --mode multiplayer
uv run sts2-live watch
```

See [STS2MCP Integration](sts2mcp.md) for installation and verification details.

## Data Sources

Default Slay the Spire 2 paths on this machine:

- Install root: `~/Library/Application Support/Steam/steamapps/common/Slay the Spire 2`
- Data root: `~/Library/Application Support/SlayTheSpire2`
- Steam profile root: `~/Library/Application Support/SlayTheSpire2/steam/<steam_id>`
- Run history: `~/Library/Application Support/SlayTheSpire2/steam/<steam_id>/profile<id>/saves/history/*.run`
- Logs: `~/Library/Application Support/SlayTheSpire2/logs/*.log`

Run history files are JSON. The reader treats them as historical records and never writes them back.

`sts2-save` is the only CLI that intentionally writes into Slay the Spire 2 save directories, and only on explicit `restore --yes` or `copy-to-modded --yes`. It writes backups under `backups/saves/`, which is ignored by git.

## Important Defaults

Analysis excludes multiplayer runs by default. A run is considered multiplayer when `len(players) != 1`. Pass `--include-multiplayer` to include them.

Generated analysis outputs go to `analysis/` and are ignored by git.

## Verification

Run:

```sh
uv run python -m py_compile src/sts_bot/*.py
uv run sts2-probe snapshot
uv run sts2-analyze report run-summary --limit 3
```
