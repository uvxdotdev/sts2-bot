# Development

## Setup

```sh
uv sync
```

## Run Commands

```sh
uv run sts2-probe snapshot
uv run sts2-probe runs --limit 5
uv run sts2-analyze report run-summary --limit 5
uv run sts2-live ping
uv run sts2-mod status
uv run sts2-save list
```

## Verification

```sh
uv run python -m py_compile src/sts_bot/*.py
uv run sts2-analyze report elite-winrate --limit 5
uv run sts2-analyze report boss-winrate-by-act --limit 5
```

`sts2-live` requires Slay the Spire 2 to be running with STS2MCP enabled. It is useful for manual verification but is not part of the minimum offline check.

## Adding a Report

1. Add the report name to `REPORTS` in `src/sts_bot/analysis.py`.
2. Add a branch in `report_table`.
3. Add chart support in `write_chart` if the report should render a chart.
4. Use `--table-image` for reports that are best understood as tables.
5. Document the command in `docs/analysis.md` and, if it is a common workflow, `README.md`.
6. Verify with real run data.

## Generated Outputs

Generated charts, tables, and CSV/JSON exports should go under `analysis/`. That directory is ignored by git.

Save backups should go under `backups/`. That directory is ignored by git.

Do not commit generated outputs or backup data unless the user explicitly asks for them.
