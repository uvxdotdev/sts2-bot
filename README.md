# sts-bot

Read-only exploration tools for Slay the Spire 2 automation.

The first milestone is observability: discover the local Steam install, parse the game's JSON save/history files, and watch logs/saves for live changes. This gives future bot work a stable stream of facts without touching the game process or modifying saves.

## Documentation

- [Architecture](docs/architecture.md)
- [Analysis Guide](docs/analysis.md)
- [Data Model](docs/data-model.md)
- [Save Backups](docs/save-backups.md)
- [STS2MCP Integration](docs/sts2mcp.md)
- [Development](docs/development.md)
- [Agent Instructions](AGENTS.md)

## Quick start

```sh
uv run sts2-probe snapshot
uv run sts2-probe runs --limit 10
uv run sts2-probe watch
uv run sts2-live ping
uv run sts2-live state
uv run sts2-mod status
uv run sts2-save backup
uv run sts2-save list
```

## Save Backups

Create timestamped backups before experimenting with mods or live clients:

```sh
uv run sts2-save backup
uv run sts2-save backup --scope all-profiles
uv run sts2-save list
uv run sts2-save restore 20260503-120000 --dry-run
uv run sts2-save restore 20260503-120000 --yes
uv run sts2-save copy-to-modded --dry-run
uv run sts2-save copy-to-modded --yes
```

Backups are written under `backups/saves/`, which is ignored by git. Restore requires `--yes` and creates a pre-restore safety backup unless `--no-safety-backup` is passed.

## Analysis

Install [`uv`](https://docs.astral.sh/uv/) and sync dependencies from the repo root:

```sh
uv sync
```

PowerShell uses the same command:

```powershell
uv sync
```

```sh
uv run sts2-analyze report most-picked-relics --limit 20
uv run sts2-analyze report damage-by-character
uv run sts2-analyze report damage-by-floor-character --chart analysis/damage-by-floor-character.png
uv run sts2-analyze report cumulative-damage-by-floor-character --chart analysis/cumulative-damage-by-floor-character.png
uv run sts2-analyze report boss-damage --chart analysis/boss-damage.png
uv run sts2-analyze report elite-winrate --table-image analysis/elite-winrate-table.png
uv run sts2-analyze report boss-winrate-by-act --table-image analysis/boss-winrate-by-act-table.png
uv run sts2-analyze question "per character how much damage do I take"
uv run sts2-analyze export --table all --output-dir analysis
```

Built-in reports:

- `most-picked-relics`
- `damage-by-character`
- `damage-by-floor-character`
- `cumulative-damage-by-floor-character`
- `boss-damage`
- `elite-winrate`
- `boss-winrate-by-act`
- `winrate-by-character`
- `run-summary`

The export command writes normalized `runs`, `floors`, `relics`, `cards`, and `potions` tables as CSV or JSON. Those tables are the base for arbitrary follow-up analysis.

Analysis excludes multiplayer runs by default, defined as run files with more than one player. Pass `--include-multiplayer` to a report, question, or export command to include them.

Character chart colors follow the game convention: Ironclad red, Silent green, Defect light blue, Necrobinder purple, and Regent orange.

`sts2-analyze` auto-detects Slay the Spire 2 data roots on macOS, Windows, and Linux. If your data directory is somewhere else, pass it explicitly:

```sh
uv run sts2-analyze --data-root "/path/to/SlayTheSpire2" report run-summary
```

Or set `STS2_DATA_ROOT`:

```sh
export STS2_DATA_ROOT="/path/to/SlayTheSpire2"
```

PowerShell:

```powershell
$env:STS2_DATA_ROOT = "C:\Users\<you>\AppData\Roaming\SlayTheSpire2"
```

For local development checks:

```sh
uv run python -m py_compile src/sts_bot/*.py
```

Default path discovery by platform:

- macOS data: `~/Library/Application Support/SlayTheSpire2`
- Windows data: `%APPDATA%\SlayTheSpire2`, then `%LOCALAPPDATA%\SlayTheSpire2`
- Linux data: `~/.local/share/SlayTheSpire2`, then `~/.config/SlayTheSpire2`

## Current findings

- The installed macOS build is a Godot game with `Slay the Spire 2.pck`.
- Local Steam profile data lives under `~/Library/Application Support/SlayTheSpire2/steam/<steam_id>`.
- `profile.save`, `settings.save`, `prefs.save`, `progress.save`, and run history `*.run` files are plain JSON.
- The latest Godot log includes runtime events and .NET namespaces such as `MegaCrit.Sts2.Core.Saves`, which is the likely next place to hook via official/community mod support.
- Historical run files include deck, relics, potions, path history, combat/event/shop choices, HP/gold deltas, encounter IDs, and turn counts.

## Bot foundation path

1. Build a state reader from saves/logs. This repo now has that first read-only probe.
2. Record structured run datasets from `saves/history/*.run`.
3. Use STS2MCP as the live in-game state layer instead of duplicating a mod here.
4. Add action experiments separately, with explicit opt-in and a clear boundary from read-only analysis.
