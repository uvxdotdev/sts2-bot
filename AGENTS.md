# Agent Instructions

This project is a read-only Slay the Spire 2 observability and analysis toolkit. Treat user data and game saves carefully.

## Working Rules

- Always read the relevant docs before changing behavior:
  - `README.md`
  - `docs/architecture.md`
  - `docs/analysis.md`
  - `docs/data-model.md`
- Always document meaningful changes in `README.md` or `docs/`.
- Always keep generated artifacts out of version control unless the user explicitly asks to track them.
- Always run a relevant verification command before finishing. At minimum:

```sh
uv run python -m py_compile src/sts_bot/*.py
```

- Always commit completed work when this directory is a git repository. Use a concise commit message that describes the user-visible change.
- If this directory is not a git repository, state that clearly in the final response instead of silently skipping the commit.

## Safety

- Do not write to Slay the Spire 2 save files.
- Do not inject into the game process unless the user explicitly asks for that direction.
- Keep probes and analysis read-only by default.
- Preserve the default behavior that multiplayer runs are excluded from analysis unless `--include-multiplayer` is passed.

## Style

- Prefer `uv run ...` commands.
- Keep CLIs scriptable: stable names, clear output, CSV/JSON options when practical.
- Use canonical character colors in charts:
  - Ironclad: red
  - Silent: green
  - Defect: light blue
  - Necrobinder: purple
  - Regent: orange

