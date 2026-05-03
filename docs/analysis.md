# Analysis Guide

The analysis CLI turns Slay the Spire 2 `*.run` history files into normalized tables and reports.

## Install

Install [`uv`](https://docs.astral.sh/uv/) and sync dependencies from the repo root:

```sh
uv sync
```

The same command works in PowerShell on Windows.

`sts2-analyze` auto-detects the default game data directory on macOS, Windows, and Linux. If your data lives somewhere else, pass it explicitly:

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

Default data roots:

- macOS: `~/Library/Application Support/SlayTheSpire2`
- Windows: `%APPDATA%\SlayTheSpire2`, then `%LOCALAPPDATA%\SlayTheSpire2`
- Linux: `~/.local/share/SlayTheSpire2`, then `~/.config/SlayTheSpire2`

## Common Reports

```sh
uv run sts2-analyze report most-picked-relics --limit 20
uv run sts2-analyze report damage-by-character
uv run sts2-analyze report damage-by-floor-character --chart analysis/damage-by-floor-character.png
uv run sts2-analyze report cumulative-damage-by-floor-character --chart analysis/cumulative-damage-by-floor-character.png
uv run sts2-analyze report boss-damage
uv run sts2-analyze report elite-winrate --table-image analysis/elite-winrate-table.png
uv run sts2-analyze report boss-winrate-by-act --table-image analysis/boss-winrate-by-act-table.png
uv run sts2-analyze report winrate-by-character
uv run sts2-analyze report run-summary --limit 10
```

Reports print to stdout by default. Use `--format json` or `--format csv` when another tool needs structured output.

## Exported Tables

```sh
uv run sts2-analyze export --table all --output-dir analysis
```

This writes:

- `runs.csv`
- `floors.csv`
- `relics.csv`
- `cards.csv`
- `potions.csv`

Use `--format json` for JSON exports.

## Natural-Language Shortcuts

`question` maps a small set of simple analysis questions to built-in reports:

```sh
uv run sts2-analyze question "per character how much damage do I take"
uv run sts2-analyze question "what are my most picked relics"
uv run sts2-analyze question "which bosses deal most damage"
```

This is intentionally conservative. For arbitrary analysis, export the normalized tables or add a new report in `src/sts_bot/analysis.py`.

## Multiplayer Filtering

Solo-only analysis is the default:

```sh
uv run sts2-analyze report elite-winrate
```

Include multiplayer runs explicitly:

```sh
uv run sts2-analyze report elite-winrate --include-multiplayer
```

## Charts and Tables

Line/bar charts use `--chart`:

```sh
uv run sts2-analyze report cumulative-damage-by-floor-character --chart analysis/cumulative.png
```

Rendered table images use `--table-image`:

```sh
uv run sts2-analyze report boss-winrate-by-act --table-image analysis/boss-table.png
```

Character chart colors follow the game convention:

- Ironclad: red
- Silent: green
- Defect: light blue
- Necrobinder: purple
- Regent: orange
