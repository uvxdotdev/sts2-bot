#!/usr/bin/env python3
"""Read-only Slay the Spire 2 state probe.

This deliberately avoids editing saves or injecting into the process. It gives us
stable observability first: local paths, JSON save summaries, run history, and a
simple polling watcher for save/log changes.
"""

from __future__ import annotations

import argparse
import json
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable


APP_SUPPORT = Path.home() / "Library" / "Application Support"
DEFAULT_DATA_ROOT = APP_SUPPORT / "SlayTheSpire2"
DEFAULT_INSTALL_ROOT = (
    APP_SUPPORT / "Steam" / "steamapps" / "common" / "Slay the Spire 2"
)


@dataclass(frozen=True)
class Profile:
    steam_id: str
    root: Path
    profile_id: int

    @property
    def saves_dir(self) -> Path:
        return self.root / f"profile{self.profile_id}" / "saves"

    @property
    def history_dir(self) -> Path:
        return self.saves_dir / "history"


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def read_json_if_exists(path: Path) -> Any | None:
    if not path.exists():
        return None
    return load_json(path)


def discover_profiles(data_root: Path) -> list[Profile]:
    profiles: list[Profile] = []
    steam_root = data_root / "steam"
    if not steam_root.exists():
        return profiles

    for user_root in sorted(path for path in steam_root.iterdir() if path.is_dir()):
        profile_save = read_json_if_exists(user_root / "profile.save") or {}
        last_profile_id = int(profile_save.get("last_profile_id", 1))
        profile_dir = user_root / f"profile{last_profile_id}"
        if profile_dir.exists():
            profiles.append(Profile(user_root.name, user_root, last_profile_id))
    return profiles


def latest_files(paths: Iterable[Path], limit: int) -> list[Path]:
    existing = [path for path in paths if path.exists()]
    return sorted(existing, key=lambda path: path.stat().st_mtime, reverse=True)[:limit]


def summarize_run(path: Path) -> dict[str, Any]:
    run = load_json(path)
    players = run.get("players") or []
    player = players[0] if players else {}
    history = flatten_map_history(run.get("map_point_history") or [])
    last_point = history[-1] if history else {}
    last_stats = (last_point.get("player_stats") or [{}])[0]
    last_room = (last_point.get("rooms") or [{}])[-1]

    return {
        "file": str(path),
        "modified": format_mtime(path),
        "build_id": run.get("build_id"),
        "schema_version": run.get("schema_version"),
        "character": player.get("character"),
        "ascension": run.get("ascension"),
        "win": run.get("win"),
        "abandoned": run.get("was_abandoned"),
        "run_time": run.get("run_time"),
        "seed": run.get("seed"),
        "acts": run.get("acts"),
        "floors_seen": len(history),
        "deck_size": len(player.get("deck") or []),
        "relic_count": len(player.get("relics") or []),
        "potion_count": len(player.get("potions") or []),
        "last": {
            "map_point_type": last_point.get("map_point_type"),
            "room_type": last_room.get("room_type"),
            "model_id": last_room.get("model_id"),
            "monster_ids": last_room.get("monster_ids"),
            "turns_taken": last_room.get("turns_taken"),
            "current_hp": last_stats.get("current_hp"),
            "max_hp": last_stats.get("max_hp"),
            "current_gold": last_stats.get("current_gold"),
            "damage_taken": last_stats.get("damage_taken"),
        },
    }


def flatten_map_history(history: list[Any]) -> list[dict[str, Any]]:
    points: list[dict[str, Any]] = []
    for item in history:
        if isinstance(item, dict):
            points.append(item)
        elif isinstance(item, list):
            points.extend(child for child in item if isinstance(child, dict))
    return points


def summarize_profile(profile: Profile) -> dict[str, Any]:
    prefs = read_json_if_exists(profile.saves_dir / "prefs.save") or {}
    progress = read_json_if_exists(profile.saves_dir / "progress.save") or {}
    history = list(profile.history_dir.glob("*.run")) if profile.history_dir.exists() else []

    return {
        "steam_id": profile.steam_id,
        "profile_id": profile.profile_id,
        "root": str(profile.root),
        "saves_dir": str(profile.saves_dir),
        "history_count": len(history),
        "prefs_keys": sorted(prefs.keys()),
        "progress_keys": sorted(progress.keys()),
        "latest_runs": [summarize_run(path) for path in latest_files(history, 3)],
    }


def format_mtime(path: Path) -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(path.stat().st_mtime))


def print_json(value: Any) -> None:
    print(json.dumps(value, indent=2, sort_keys=False))


def command_snapshot(args: argparse.Namespace) -> None:
    data_root = Path(args.data_root).expanduser()
    install_root = Path(args.install_root).expanduser()
    profiles = discover_profiles(data_root)
    payload = {
        "install": {
            "root": str(install_root),
            "exists": install_root.exists(),
            "app": str(install_root / "SlayTheSpire2.app"),
            "pck": str(
                install_root
                / "SlayTheSpire2.app"
                / "Contents"
                / "Resources"
                / "Slay the Spire 2.pck"
            ),
        },
        "data_root": str(data_root),
        "logs": [str(path) for path in latest_files((data_root / "logs").glob("*.log"), 5)]
        if (data_root / "logs").exists()
        else [],
        "profiles": [summarize_profile(profile) for profile in profiles],
    }
    print_json(payload)


def command_runs(args: argparse.Namespace) -> None:
    data_root = Path(args.data_root).expanduser()
    summaries: list[dict[str, Any]] = []
    for profile in discover_profiles(data_root):
        if profile.history_dir.exists():
            summaries.extend(summarize_run(path) for path in profile.history_dir.glob("*.run"))
    summaries.sort(key=lambda item: item["modified"], reverse=True)
    print_json(summaries[: args.limit])


def command_tail_log(args: argparse.Namespace) -> None:
    data_root = Path(args.data_root).expanduser()
    logs_dir = data_root / "logs"
    logs = latest_files(logs_dir.glob("*.log"), 1) if logs_dir.exists() else []
    if not logs:
        raise SystemExit(f"No logs found under {logs_dir}")
    lines = logs[0].read_text(encoding="utf-8", errors="replace").splitlines()
    print("\n".join(lines[-args.lines :]))


def watched_paths(data_root: Path) -> list[Path]:
    paths = []
    for profile in discover_profiles(data_root):
        paths.extend(
            path
            for path in profile.saves_dir.glob("*.save")
            if path.exists() and not path.name.endswith(".backup")
        )
        if profile.history_dir.exists():
            paths.extend(profile.history_dir.glob("*.run"))
    logs_dir = data_root / "logs"
    if logs_dir.exists():
        paths.extend(logs_dir.glob("*.log"))
    return paths


def command_watch(args: argparse.Namespace) -> None:
    data_root = Path(args.data_root).expanduser()
    seen: dict[Path, tuple[float, int]] = {}
    print(f"Watching {data_root} every {args.interval:.1f}s. Press Ctrl-C to stop.")
    try:
        while True:
            for path in watched_paths(data_root):
                stat = path.stat()
                marker = (stat.st_mtime, stat.st_size)
                previous = seen.get(path)
                seen[path] = marker
                if previous is None:
                    continue
                if marker != previous:
                    print(f"[{format_mtime(path)}] changed {path} ({stat.st_size} bytes)")
                    if path.suffix == ".run":
                        summary = summarize_run(path)
                        print_json(
                            {
                                "character": summary["character"],
                                "ascension": summary["ascension"],
                                "win": summary["win"],
                                "floors_seen": summary["floors_seen"],
                                "last": summary["last"],
                            }
                        )
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nStopped.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", default=os.fspath(DEFAULT_DATA_ROOT))
    parser.add_argument("--install-root", default=os.fspath(DEFAULT_INSTALL_ROOT))
    subparsers = parser.add_subparsers(required=True)

    snapshot = subparsers.add_parser("snapshot", help="print install/profile/save summary")
    snapshot.set_defaults(func=command_snapshot)

    runs = subparsers.add_parser("runs", help="summarize latest run history JSON files")
    runs.add_argument("--limit", type=int, default=10)
    runs.set_defaults(func=command_runs)

    log = subparsers.add_parser("tail-log", help="print the latest Godot log tail")
    log.add_argument("--lines", type=int, default=80)
    log.set_defaults(func=command_tail_log)

    watch = subparsers.add_parser("watch", help="poll saves/logs for changes")
    watch.add_argument("--interval", type=float, default=1.0)
    watch.set_defaults(func=command_watch)
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
