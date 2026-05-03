# Architecture

`sts-bot` currently has two read-only command-line tools:

- `sts2-probe`: discovers Slay the Spire 2 install/data paths and summarizes saves/logs.
- `sts2-analyze`: normalizes historical run files and produces reports, charts, tables, and exports.

The project is intentionally observability-first. It does not modify saves, automate input, or inject into the game process yet.

## Package Layout

```text
src/sts_bot/
  __init__.py
  sts2_probe.py   # install/profile/save/log discovery
  analysis.py     # run normalization, reports, charts, exports
```

The project is managed with `uv`:

```sh
uv sync
uv run sts2-probe snapshot
uv run sts2-analyze report run-summary
```

## Data Sources

Default Slay the Spire 2 paths on this machine:

- Install root: `~/Library/Application Support/Steam/steamapps/common/Slay the Spire 2`
- Data root: `~/Library/Application Support/SlayTheSpire2`
- Steam profile root: `~/Library/Application Support/SlayTheSpire2/steam/<steam_id>`
- Run history: `~/Library/Application Support/SlayTheSpire2/steam/<steam_id>/profile<id>/saves/history/*.run`
- Logs: `~/Library/Application Support/SlayTheSpire2/logs/*.log`

Run history files are JSON. The reader treats them as historical records and never writes them back.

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

