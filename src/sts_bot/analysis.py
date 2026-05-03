#!/usr/bin/env python3
"""Analyze Slay the Spire 2 run history."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Any, Iterable

import matplotlib.pyplot as plt
import pandas as pd

from sts_bot.sts2_probe import discover_profiles, flatten_map_history, load_json


TABLES = ("runs", "floors", "relics", "cards", "potions")
REPORTS = (
    "most-picked-relics",
    "damage-by-character",
    "damage-by-floor-character",
    "cumulative-damage-by-floor-character",
    "boss-damage",
    "elite-winrate",
    "boss-winrate-by-act",
    "winrate-by-character",
    "run-summary",
)

CHARACTER_COLORS = {
    "IRONCLAD": "red",
    "SILENT": "green",
    "DEFECT": "lightskyblue",
    "NECROBINDER": "purple",
    "REGENT": "orange",
}

DATA_ROOT_ENV = "STS2_DATA_ROOT"
GAME_DIR_NAME = "SlayTheSpire2"


def env_path(name: str) -> Path | None:
    value = os.environ.get(name)
    return Path(value).expanduser() if value else None


def unique_paths(paths: Iterable[Path]) -> list[Path]:
    seen: set[str] = set()
    unique: list[Path] = []
    for path in paths:
        key = os.fspath(path)
        if key not in seen:
            seen.add(key)
            unique.append(path)
    return unique


def candidate_data_roots() -> list[Path]:
    candidates: list[Path] = []
    if override := env_path(DATA_ROOT_ENV):
        candidates.append(override)

    home = Path.home()
    if sys.platform == "darwin":
        candidates.append(home / "Library" / "Application Support" / GAME_DIR_NAME)
    elif sys.platform.startswith("win"):
        for variable in ("APPDATA", "LOCALAPPDATA", "USERPROFILE"):
            if base := env_path(variable):
                candidates.append(base / GAME_DIR_NAME)
        candidates.append(home / GAME_DIR_NAME)
    else:
        candidates.extend(
            [
                home / ".local" / "share" / GAME_DIR_NAME,
                home / ".config" / GAME_DIR_NAME,
                home / GAME_DIR_NAME,
            ]
        )

    return unique_paths(candidates)


def default_data_root() -> Path:
    candidates = candidate_data_roots()
    for path in candidates:
        if path.exists():
            return path
    return candidates[0]


def clean_id(value: Any) -> str:
    if value is None:
        return ""
    text = str(value)
    return text.split(".", 1)[1] if "." in text else text


def iter_run_files(data_root: Path) -> list[Path]:
    files: list[Path] = []
    for profile in discover_profiles(data_root):
        if profile.history_dir.exists():
            files.extend(profile.history_dir.glob("*.run"))
    return sorted(files, key=lambda path: path.stat().st_mtime)


def load_tables(data_root: Path, include_multiplayer: bool = False) -> dict[str, pd.DataFrame]:
    run_rows: list[dict[str, Any]] = []
    floor_rows: list[dict[str, Any]] = []
    relic_rows: list[dict[str, Any]] = []
    card_rows: list[dict[str, Any]] = []
    potion_rows: list[dict[str, Any]] = []

    for path in iter_run_files(data_root):
        run = load_json(path)
        run_id = path.stem
        players = run.get("players") or []
        if not include_multiplayer and len(players) != 1:
            continue
        player = players[0] if players else {}
        character = clean_id(player.get("character"))
        history_with_acts = flatten_map_history_with_acts(run.get("map_point_history") or [])
        history = [point for _, point in history_with_acts]
        final_stats = latest_player_stats(history)

        run_rows.append(
            {
                "run_id": run_id,
                "file": str(path),
                "modified": pd.Timestamp.fromtimestamp(path.stat().st_mtime),
                "build_id": run.get("build_id"),
                "schema_version": run.get("schema_version"),
                "game_mode": run.get("game_mode"),
                "player_count": len(players),
                "character": character,
                "ascension": run.get("ascension"),
                "win": bool(run.get("win")),
                "abandoned": bool(run.get("was_abandoned")),
                "run_time_seconds": run.get("run_time"),
                "seed": run.get("seed"),
                "acts": ",".join(clean_id(act) for act in run.get("acts", [])),
                "floors_seen": len(history),
                "deck_size": len(player.get("deck") or []),
                "relic_count": len(player.get("relics") or []),
                "potion_count": len(player.get("potions") or []),
                "total_damage": sum_int(history, "damage_taken"),
                "final_hp": final_stats.get("current_hp"),
                "final_max_hp": final_stats.get("max_hp"),
                "final_gold": final_stats.get("current_gold"),
                "killed_by_encounter": clean_id(run.get("killed_by_encounter")),
                "killed_by_event": clean_id(run.get("killed_by_event")),
            }
        )

        for relic in player.get("relics") or []:
            relic_rows.append(
                {
                    "run_id": run_id,
                    "character": character,
                    "relic": clean_id(relic.get("id") if isinstance(relic, dict) else relic),
                    "floor_added": relic.get("floor_added_to_deck") if isinstance(relic, dict) else None,
                    "win": bool(run.get("win")),
                }
            )

        for card in player.get("deck") or []:
            card_rows.append(
                {
                    "run_id": run_id,
                    "character": character,
                    "card": clean_id(card.get("id") if isinstance(card, dict) else card),
                    "floor_added": card.get("floor_added_to_deck") if isinstance(card, dict) else None,
                    "upgrade_level": card.get("current_upgrade_level") if isinstance(card, dict) else None,
                    "win": bool(run.get("win")),
                }
            )

        for potion in player.get("potions") or []:
            potion_rows.append(
                {
                    "run_id": run_id,
                    "character": character,
                    "potion": clean_id(potion.get("id") if isinstance(potion, dict) else potion),
                    "win": bool(run.get("win")),
                }
            )

        for floor_index, (act, point) in enumerate(history_with_acts, start=1):
            stats = (point.get("player_stats") or [{}])[0]
            room = (point.get("rooms") or [{}])[-1]
            floor_rows.append(
                {
                    "run_id": run_id,
                    "floor": floor_index,
                    "act": act,
                    "character": character,
                    "ascension": run.get("ascension"),
                    "win": bool(run.get("win")),
                    "map_point_type": point.get("map_point_type"),
                    "room_type": room.get("room_type"),
                    "model_id": clean_id(room.get("model_id")),
                    "monster_ids": ",".join(clean_id(monster) for monster in room.get("monster_ids", [])),
                    "turns_taken": room.get("turns_taken"),
                    "current_hp": stats.get("current_hp"),
                    "max_hp": stats.get("max_hp"),
                    "damage_taken": stats.get("damage_taken", 0),
                    "hp_healed": stats.get("hp_healed", 0),
                    "current_gold": stats.get("current_gold"),
                    "gold_gained": stats.get("gold_gained", 0),
                    "gold_spent": stats.get("gold_spent", 0),
                    "cards_gained": ",".join(clean_id(card.get("id")) for card in stats.get("cards_gained", [])),
                    "relics_picked": ",".join(
                        clean_id(choice.get("choice"))
                        for choice in stats.get("relic_choices", [])
                        if choice.get("was_picked")
                    ),
                    "potions_picked": ",".join(
                        clean_id(choice.get("choice"))
                        for choice in stats.get("potion_choices", [])
                        if choice.get("was_picked")
                    ),
                    "potions_used": ",".join(clean_id(potion) for potion in stats.get("potion_used", [])),
                }
            )

    return {
        "runs": pd.DataFrame(run_rows),
        "floors": pd.DataFrame(floor_rows),
        "relics": pd.DataFrame(relic_rows),
        "cards": pd.DataFrame(card_rows),
        "potions": pd.DataFrame(potion_rows),
    }


def flatten_map_history_with_acts(history: list[Any]) -> list[tuple[int | None, dict[str, Any]]]:
    points: list[tuple[int | None, dict[str, Any]]] = []
    for index, item in enumerate(history, start=1):
        if isinstance(item, dict):
            points.append((None, item))
        elif isinstance(item, list):
            points.extend((index, child) for child in item if isinstance(child, dict))
    return points


def latest_player_stats(history: list[dict[str, Any]]) -> dict[str, Any]:
    for point in reversed(history):
        stats = point.get("player_stats") or []
        if stats:
            return stats[0]
    return {}


def sum_int(history: list[dict[str, Any]], key: str) -> int:
    total = 0
    for point in history:
        for stats in point.get("player_stats") or []:
            value = stats.get(key)
            if isinstance(value, int | float):
                total += int(value)
    return total


def report_table(tables: dict[str, pd.DataFrame], report: str, limit: int) -> pd.DataFrame:
    runs = tables["runs"]
    floors = tables["floors"]
    relics = tables["relics"]

    if report == "most-picked-relics":
        return (
            relics.groupby("relic", dropna=False)
            .agg(picks=("relic", "size"), wins=("win", "sum"))
            .assign(win_rate=lambda df: df["wins"] / df["picks"])
            .sort_values(["picks", "win_rate"], ascending=[False, False])
            .head(limit)
            .reset_index()
        )

    if report == "damage-by-character":
        return (
            runs.groupby("character", dropna=False)
            .agg(
                runs=("run_id", "size"),
                wins=("win", "sum"),
                avg_damage=("total_damage", "mean"),
                median_damage=("total_damage", "median"),
                max_damage=("total_damage", "max"),
                avg_floors=("floors_seen", "mean"),
            )
            .assign(win_rate=lambda df: df["wins"] / df["runs"])
            .sort_values("avg_damage", ascending=False)
            .head(limit)
            .reset_index()
        )

    if report == "boss-damage":
        bosses = floors[floors["room_type"].eq("boss")].copy()
        return (
            bosses.groupby("model_id", dropna=False)
            .agg(
                fights=("run_id", "size"),
                avg_damage=("damage_taken", "mean"),
                median_damage=("damage_taken", "median"),
                max_damage=("damage_taken", "max"),
                wins=("win", "sum"),
            )
            .assign(win_rate=lambda df: df["wins"] / df["fights"])
            .sort_values(["avg_damage", "fights"], ascending=[False, False])
            .head(limit)
            .reset_index()
        )

    if report == "elite-winrate":
        elites = floors[floors["room_type"].eq("elite")].copy()
        return (
            elites.groupby("model_id", dropna=False)
            .agg(
                fights=("run_id", "size"),
                wins=("win", "sum"),
                avg_damage=("damage_taken", "mean"),
                median_damage=("damage_taken", "median"),
            )
            .assign(win_rate=lambda df: df["wins"] / df["fights"])
            .sort_values(["win_rate", "fights"], ascending=[False, False])
            .head(limit)
            .reset_index()
        )

    if report == "boss-winrate-by-act":
        bosses = floors[floors["room_type"].eq("boss")].copy()
        return (
            bosses.groupby(["act", "model_id"], dropna=False)
            .agg(
                fights=("run_id", "size"),
                wins=("win", "sum"),
                avg_damage=("damage_taken", "mean"),
                median_damage=("damage_taken", "median"),
            )
            .assign(win_rate=lambda df: df["wins"] / df["fights"])
            .sort_values(["win_rate", "fights", "act"], ascending=[False, False, True])
            .head(limit)
            .reset_index()
        )

    if report == "damage-by-floor-character":
        return (
            floors.groupby(["character", "floor"], dropna=False)
            .agg(
                observations=("run_id", "size"),
                avg_damage=("damage_taken", "mean"),
                median_damage=("damage_taken", "median"),
                max_damage=("damage_taken", "max"),
            )
            .reset_index()
            .sort_values(["character", "floor"])
        )

    if report == "cumulative-damage-by-floor-character":
        per_run_floor = (
            floors.groupby(["run_id", "character", "floor"], dropna=False)
            .agg(damage_taken=("damage_taken", "sum"))
            .reset_index()
            .sort_values(["run_id", "floor"])
        )
        per_run_floor["cumulative_damage"] = per_run_floor.groupby("run_id")["damage_taken"].cumsum()
        return (
            per_run_floor.groupby(["character", "floor"], dropna=False)
            .agg(
                observations=("run_id", "size"),
                avg_cumulative_damage=("cumulative_damage", "mean"),
                median_cumulative_damage=("cumulative_damage", "median"),
                max_cumulative_damage=("cumulative_damage", "max"),
            )
            .reset_index()
            .sort_values(["character", "floor"])
        )

    if report == "winrate-by-character":
        return (
            runs.groupby("character", dropna=False)
            .agg(runs=("run_id", "size"), wins=("win", "sum"), avg_ascension=("ascension", "mean"))
            .assign(win_rate=lambda df: df["wins"] / df["runs"])
            .sort_values(["win_rate", "runs"], ascending=[False, False])
            .head(limit)
            .reset_index()
        )

    if report == "run-summary":
        return runs.sort_values("modified", ascending=False).head(limit)

    raise ValueError(f"Unknown report: {report}")


def write_chart(df: pd.DataFrame, report: str, output: Path) -> None:
    if df.empty:
        raise SystemExit("No rows to chart.")

    plt.style.use("ggplot")
    fig, ax = plt.subplots(figsize=(11, 6))

    if report == "most-picked-relics":
        plot = df.sort_values("picks").plot.barh(x="relic", y="picks", legend=False, ax=ax)
        plot.set_xlabel("Picks")
        plot.set_ylabel("Relic")
        plot.set_title("Most Picked Relics")
    elif report == "damage-by-character":
        plot = df.sort_values("avg_damage").plot.barh(x="character", y="avg_damage", legend=False, ax=ax)
        plot.set_xlabel("Average Damage Taken")
        plot.set_ylabel("Character")
        plot.set_title("Average Damage Taken by Character")
    elif report == "boss-damage":
        plot = df.sort_values("avg_damage").plot.barh(x="model_id", y="avg_damage", legend=False, ax=ax)
        plot.set_xlabel("Average Damage Taken")
        plot.set_ylabel("Boss")
        plot.set_title("Boss Damage Taken")
    elif report == "damage-by-floor-character":
        for character, group in df.groupby("character"):
            group = group.sort_values("floor")
            ax.plot(
                group["floor"],
                group["avg_damage"],
                marker="o",
                linewidth=1.8,
                markersize=3.5,
                label=character,
                color=CHARACTER_COLORS.get(character),
            )
        ax.set_xlabel("Floor")
        ax.set_ylabel("Average Damage Taken")
        ax.set_title("Damage Taken per Floor by Character")
        ax.legend(title="Character", loc="upper left", bbox_to_anchor=(1.02, 1))
    elif report == "cumulative-damage-by-floor-character":
        for character, group in df.groupby("character"):
            group = group.sort_values("floor")
            ax.plot(
                group["floor"],
                group["avg_cumulative_damage"],
                marker="o",
                linewidth=1.8,
                markersize=3.5,
                label=character,
                color=CHARACTER_COLORS.get(character),
            )
        ax.set_xlabel("Floor")
        ax.set_ylabel("Average Cumulative Damage Taken")
        ax.set_title("Cumulative Damage Taken by Floor and Character")
        ax.legend(title="Character", loc="upper left", bbox_to_anchor=(1.02, 1))
    elif report == "winrate-by-character":
        chart_df = df.assign(win_rate_pct=df["win_rate"] * 100).sort_values("win_rate_pct")
        plot = chart_df.plot.barh(x="character", y="win_rate_pct", legend=False, ax=ax)
        plot.set_xlabel("Win Rate (%)")
        plot.set_ylabel("Character")
        plot.set_title("Win Rate by Character")
    else:
        raise SystemExit(f"Charting is not supported for {report!r}.")

    fig.tight_layout()
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=160)
    plt.close(fig)


def print_table(df: pd.DataFrame, fmt: str) -> None:
    if fmt == "json":
        print(df.to_json(orient="records", indent=2, date_format="iso"))
    elif fmt == "csv":
        print(df.to_csv(index=False))
    else:
        print(df.to_string(index=False))


def write_table_image(df: pd.DataFrame, output: Path, title: str) -> None:
    if df.empty:
        raise SystemExit("No rows to render.")

    display_df = format_for_display(df)
    row_count = len(display_df)
    col_count = len(display_df.columns)
    fig_width = max(9, col_count * 1.6)
    fig_height = max(2.4, row_count * 0.42 + 1.2)
    fig, ax = plt.subplots(figsize=(fig_width, fig_height))
    ax.axis("off")
    ax.set_title(title, fontsize=15, fontweight="bold", pad=14)
    table = ax.table(
        cellText=display_df.values,
        colLabels=display_df.columns,
        loc="center",
        cellLoc="center",
        colLoc="center",
    )
    table.auto_set_font_size(False)
    table.set_fontsize(10)
    table.scale(1, 1.35)
    for (row, _col), cell in table.get_celld().items():
        if row == 0:
            cell.set_text_props(weight="bold", color="white")
            cell.set_facecolor("#222222")
        elif row % 2 == 0:
            cell.set_facecolor("#f2f2f2")
    fig.tight_layout()
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=180, bbox_inches="tight")
    plt.close(fig)


def format_for_display(df: pd.DataFrame) -> pd.DataFrame:
    display_df = df.copy()
    for column in display_df.columns:
        if column.endswith("rate"):
            display_df[column] = (display_df[column] * 100).map(lambda value: f"{value:.1f}%")
        elif pd.api.types.is_float_dtype(display_df[column]):
            display_df[column] = display_df[column].map(lambda value: f"{value:.1f}")
    return display_df


def command_report(args: argparse.Namespace) -> None:
    tables = load_tables(Path(args.data_root).expanduser(), include_multiplayer=args.include_multiplayer)
    df = report_table(tables, args.report, args.limit)
    print_table(df, args.format)
    if args.chart:
        write_chart(df, args.report, Path(args.chart).expanduser())
        print(f"\nWrote chart: {args.chart}")
    if args.table_image:
        write_table_image(df, Path(args.table_image).expanduser(), args.report.replace("-", " ").title())
        print(f"\nWrote table image: {args.table_image}")


def command_export(args: argparse.Namespace) -> None:
    tables = load_tables(Path(args.data_root).expanduser(), include_multiplayer=args.include_multiplayer)
    output_dir = Path(args.output_dir).expanduser()
    output_dir.mkdir(parents=True, exist_ok=True)
    selected = TABLES if args.table == "all" else (args.table,)
    for name in selected:
        path = output_dir / f"{name}.{args.format}"
        if args.format == "json":
            path.write_text(tables[name].to_json(orient="records", indent=2, date_format="iso"), encoding="utf-8")
        else:
            tables[name].to_csv(path, index=False)
        print(f"Wrote {path}")


def command_question(args: argparse.Namespace) -> None:
    lowered = args.question.lower()
    if "relic" in lowered and ("pick" in lowered or "most" in lowered):
        report = "most-picked-relics"
    elif "boss" in lowered and "damage" in lowered:
        report = "boss-damage"
    elif "character" in lowered and "damage" in lowered:
        report = "damage-by-character"
    elif "win" in lowered and "character" in lowered:
        report = "winrate-by-character"
    else:
        print("I do not have a built-in parser for that yet. Try one of:")
        print(", ".join(REPORTS))
        print("Or export tables with: uv run sts2-analyze export --table all")
        return

    tables = load_tables(Path(args.data_root).expanduser(), include_multiplayer=args.include_multiplayer)
    print_table(report_table(tables, report, args.limit), args.format)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data-root",
        default=os.fspath(default_data_root()),
        help=f"Slay the Spire 2 data root; defaults to ${DATA_ROOT_ENV} or the current platform's standard location",
    )
    subparsers = parser.add_subparsers(required=True)

    report = subparsers.add_parser("report", help="run a built-in report")
    report.add_argument("report", choices=REPORTS)
    report.add_argument("--limit", type=int, default=20)
    report.add_argument("--format", choices=("table", "json", "csv"), default="table")
    report.add_argument("--chart", help="write a PNG chart to this path")
    report.add_argument("--table-image", help="write a rendered table PNG to this path")
    report.add_argument("--include-multiplayer", action="store_true", help="include runs with more than one player")
    report.set_defaults(func=command_report)

    export = subparsers.add_parser("export", help="export normalized tables")
    export.add_argument("--table", choices=("all", *TABLES), default="all")
    export.add_argument("--format", choices=("csv", "json"), default="csv")
    export.add_argument("--output-dir", default="analysis")
    export.add_argument("--include-multiplayer", action="store_true", help="include runs with more than one player")
    export.set_defaults(func=command_export)

    question = subparsers.add_parser("question", help="map a simple natural-language question to a report")
    question.add_argument("question")
    question.add_argument("--limit", type=int, default=20)
    question.add_argument("--format", choices=("table", "json", "csv"), default="table")
    question.add_argument("--include-multiplayer", action="store_true", help="include runs with more than one player")
    question.set_defaults(func=command_question)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
