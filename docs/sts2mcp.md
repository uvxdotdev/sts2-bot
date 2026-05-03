# STS2MCP Integration

[`Gennadiyev/STS2MCP`](https://github.com/Gennadiyev/STS2MCP) is the upstream live-state layer for Slay the Spire 2. It is a C# mod that exposes current game state and actions over a localhost REST API, plus an optional MCP server.

`sts-bot` should not duplicate that mod. This project stays focused on run-history analytics, offline experiments, and thin read-only clients around live state. Action-taking code should be explicit and separate from the default observability path.

## Install

Download the latest STS2MCP release and copy these files into the game's `mods` directory:

- `STS2_MCP.dll`
- `STS2_MCP.json`

On macOS with the default Steam install, the target directory is:

```sh
~/Library/Application Support/Steam/steamapps/common/Slay the Spire 2/SlayTheSpire2.app/Contents/MacOS/mods/
```

Terminal install:

```sh
MODS_DIR="$HOME/Library/Application Support/Steam/steamapps/common/Slay the Spire 2/SlayTheSpire2.app/Contents/MacOS/mods"
mkdir -p "$MODS_DIR"
cp STS2_MCP.dll "$MODS_DIR/"
cp STS2_MCP.json "$MODS_DIR/"
```

Or use the helper CLI from this project:

```sh
uv run sts2-mod status
uv run sts2-mod install --source-dir /path/to/release-files
uv run sts2-mod disable
uv run sts2-mod enable
uv run sts2-mod toggle
```

`disable` renames `STS2_MCP.dll` and `STS2_MCP.json` with a `.disabled` suffix so they can be restored without downloading again. `uninstall` removes both active and disabled copies:

```sh
uv run sts2-mod uninstall --dry-run
uv run sts2-mod uninstall
```

Launch Slay the Spire 2, open Settings, enable mods, and accept the first-run consent dialog. The mod starts a local HTTP server at `http://localhost:15526/`.

## Verify

```sh
curl -s http://localhost:15526/
uv run sts2-live ping
```

Expected response shape:

```json
{
  "message": "Hello from STS2 MCP ...",
  "status": "ok"
}
```

If the connection is refused, the game is not running, the mod is not enabled, or the consent dialog has not been accepted.

## Read Live State

Use `sts2-live` for read-only API calls:

```sh
uv run sts2-live state
uv run sts2-live state --format markdown
uv run sts2-live watch
```

By default, the client reads `GET /api/v1/singleplayer?format=json`. Multiplayer state is opt-in:

```sh
uv run sts2-live state --mode multiplayer
uv run sts2-live watch --mode multiplayer
```

STS2MCP's singleplayer and multiplayer endpoints are mutually exclusive. Querying the wrong mode for the current run returns HTTP 409.

## API Split

STS2MCP owns:

- live state extraction
- action endpoints
- MCP server integration
- mod compatibility with Slay the Spire 2 builds

`sts-bot` owns:

- historical run parsing
- analysis reports, charts, and exports
- offline bot experiments
- thin read-only live-state inspection

## Useful Upstream Contributions

- clearer macOS install docs
- read-only or state-only mode
- documented JSON state schema
- richer state snapshots for bot decision-making
- sample Python client
- fixtures and tests for state formatting
- sharper separation between observation and action endpoints
