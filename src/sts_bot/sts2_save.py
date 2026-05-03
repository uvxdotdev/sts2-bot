#!/usr/bin/env python3
"""Timestamped backup and restore helper for Slay the Spire 2 save data."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import time
from pathlib import Path
from typing import Any

from sts_bot.sts2_probe import DEFAULT_DATA_ROOT, load_json, read_json_if_exists


DEFAULT_BACKUP_ROOT = Path("backups") / "saves"
SAVE_PATTERNS = ("*.save", "*.run")


def timestamp() -> str:
    return time.strftime("%Y%m%d-%H%M%S", time.localtime())


def unique_backup_dir(backup_root: Path, suffix: str = "") -> Path:
    base = f"{timestamp()}{suffix}"
    candidate = backup_root / base
    index = 2
    while candidate.exists():
        candidate = backup_root / f"{base}-{index}"
        index += 1
    return candidate


def print_json(value: Any) -> None:
    print(json.dumps(value, indent=2, sort_keys=False))


def steam_user_roots(data_root: Path, steam_id: str | None) -> list[Path]:
    steam_root = data_root / "steam"
    if steam_id:
        root = steam_root / steam_id
        if not root.exists():
            raise SystemExit(f"Steam profile root does not exist: {root}")
        return [root]
    roots = sorted(path for path in steam_root.iterdir() if path.is_dir()) if steam_root.exists() else []
    if not roots:
        raise SystemExit(f"No Steam profile roots found under {steam_root}")
    if len(roots) > 1:
        names = ", ".join(path.name for path in roots)
        raise SystemExit(f"Multiple Steam profile roots found. Pass --steam-id. Available: {names}")
    return roots


def active_profile_name(user_root: Path) -> str:
    profile_save = read_json_if_exists(user_root / "profile.save") or {}
    return f"profile{int(profile_save.get('last_profile_id', 1))}"


def profile_dirs(user_root: Path, scope: str, profile: str | None) -> list[Path]:
    if profile:
        candidates = [user_root / profile, user_root / "modded" / profile]
        matches = [path for path in candidates if path.exists()]
        if not matches:
            raise SystemExit(f"Profile {profile!r} was not found under {user_root} or {user_root / 'modded'}")
        return matches

    if scope == "active-profile":
        active = active_profile_name(user_root)
        candidates = [user_root / active, user_root / "modded" / active]
        return [path for path in candidates if path.exists()]

    roots = [user_root, user_root / "modded"] if scope == "all-profiles" else [user_root]
    dirs: list[Path] = []
    for root in roots:
        if root.exists():
            dirs.extend(sorted(path for path in root.glob("profile*") if path.is_dir()))
    return dirs


def iter_save_files(user_root: Path, scope: str, profile: str | None) -> list[Path]:
    files: set[Path] = set()
    if scope in {"active-profile", "all-profiles"} or profile:
        files.update(path for path in user_root.glob("*.save") if path.is_file())
    elif scope == "steam-root":
        for pattern in SAVE_PATTERNS:
            files.update(path for path in user_root.rglob(pattern) if path.is_file())

    for profile_dir in profile_dirs(user_root, scope, profile):
        saves_dir = profile_dir / "saves"
        if saves_dir.exists():
            for pattern in SAVE_PATTERNS:
                files.update(path for path in saves_dir.rglob(pattern) if path.is_file())
        replays_dir = profile_dir / "replays"
        if replays_dir.exists() and scope == "steam-root":
            files.update(path for path in replays_dir.rglob("*.run") if path.is_file())

    return sorted(files)


def iter_files_under(root: Path) -> list[Path]:
    return sorted(path for path in root.rglob("*") if path.is_file())


def backup_id_from_path(path: Path) -> str:
    return path.name


def backup_path(backup_root: Path, backup_id: str) -> Path:
    return backup_root / backup_id


def manifest_path(path: Path) -> Path:
    return path / "manifest.json"


def load_manifest(path: Path) -> dict[str, Any]:
    manifest = manifest_path(path)
    if not manifest.exists():
        raise SystemExit(f"Backup manifest is missing: {manifest}")
    return load_json(manifest)


def resolve_backup(backup_root: Path, backup_id: str) -> Path:
    path = backup_path(backup_root, backup_id)
    if path.exists():
        return path
    matches = sorted(path for path in backup_root.glob(f"{backup_id}*") if path.is_dir())
    if len(matches) == 1:
        return matches[0]
    if not matches:
        raise SystemExit(f"No backup found for {backup_id!r} under {backup_root}")
    raise SystemExit(f"Backup id {backup_id!r} is ambiguous: {', '.join(backup_id_from_path(path) for path in matches)}")


def command_backup(args: argparse.Namespace) -> None:
    data_root = Path(args.data_root).expanduser()
    backup_root = Path(args.backup_root).expanduser()
    backup_dir = unique_backup_dir(backup_root)

    roots = steam_user_roots(data_root, args.steam_id)
    copied: list[dict[str, Any]] = []
    for user_root in roots:
        for source in iter_save_files(user_root, args.scope, args.profile):
            relative = source.relative_to(data_root)
            target = backup_dir / "files" / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            copied.append({"source": str(source), "relative": os.fspath(relative), "bytes": source.stat().st_size})

    if not copied:
        raise SystemExit("No save files matched the requested scope.")

    manifest = {
        "backup_id": backup_dir.name,
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime()),
        "data_root": str(data_root),
        "scope": args.scope,
        "steam_id": args.steam_id,
        "profile": args.profile,
        "file_count": len(copied),
        "files": copied,
    }
    backup_dir.mkdir(parents=True, exist_ok=True)
    manifest_path(backup_dir).write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Created backup {backup_dir}")
    print(f"Copied {len(copied)} files")


def command_list(args: argparse.Namespace) -> None:
    backup_root = Path(args.backup_root).expanduser()
    backups = sorted((path for path in backup_root.iterdir() if path.is_dir()), reverse=True) if backup_root.exists() else []
    rows: list[dict[str, Any]] = []
    for path in backups[: args.limit]:
        try:
            manifest = load_manifest(path)
        except SystemExit:
            rows.append({"backup_id": path.name, "status": "missing-manifest"})
            continue
        rows.append(
            {
                "backup_id": path.name,
                "created_at": manifest.get("created_at"),
                "scope": manifest.get("scope"),
                "steam_id": manifest.get("steam_id"),
                "profile": manifest.get("profile"),
                "file_count": manifest.get("file_count"),
            }
        )
    if args.format == "json":
        print_json(rows)
    else:
        if not rows:
            print(f"No backups found under {backup_root}")
            return
        for row in rows:
            print(
                f"{row['backup_id']}  {row.get('created_at', '')}  "
                f"{row.get('scope', '')}  files={row.get('file_count', '?')}"
            )


def command_show(args: argparse.Namespace) -> None:
    backup_root = Path(args.backup_root).expanduser()
    path = resolve_backup(backup_root, args.backup)
    manifest = load_manifest(path)
    print_json(manifest)


def command_restore(args: argparse.Namespace) -> None:
    data_root = Path(args.data_root).expanduser()
    backup_root = Path(args.backup_root).expanduser()
    path = resolve_backup(backup_root, args.backup)
    manifest = load_manifest(path)
    files = manifest.get("files") or []
    if not files:
        raise SystemExit(f"Backup contains no files: {path}")

    planned: list[tuple[Path, Path]] = []
    for item in files:
        relative = Path(item["relative"])
        source = path / "files" / relative
        target = data_root / relative
        if not source.exists():
            raise SystemExit(f"Backup file is missing: {source}")
        planned.append((source, target))

    if args.dry_run:
        for _source, target in planned:
            print(f"Would restore {target}")
        return

    if not args.yes:
        raise SystemExit("Restore writes to Slay the Spire 2 save files. Re-run with --yes to confirm.")

    safety_id = None
    if not args.no_safety_backup:
        safety_id = create_safety_backup(data_root, backup_root, planned)

    for source, target in planned:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        print(f"Restored {target}")

    if safety_id:
        print(f"Safety backup of overwritten files: {safety_id}")


def create_safety_backup(data_root: Path, backup_root: Path, planned: list[tuple[Path, Path]]) -> str:
    return create_path_backup(
        data_root,
        backup_root,
        [target for _source, target in planned],
        "pre-restore",
        "-pre-restore",
    )


def create_path_backup(
    data_root: Path,
    backup_root: Path,
    paths: list[Path],
    scope: str,
    suffix: str,
) -> str:
    backup_dir = unique_backup_dir(backup_root, suffix)
    copied: list[dict[str, Any]] = []
    for path in sorted(set(paths)):
        if not path.exists():
            continue
        relative = path.relative_to(data_root)
        backup_target = backup_dir / "files" / relative
        backup_target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, backup_target)
        copied.append({"source": str(path), "relative": os.fspath(relative), "bytes": path.stat().st_size})

    backup_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "backup_id": backup_dir.name,
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime()),
        "data_root": str(data_root),
        "scope": scope,
        "file_count": len(copied),
        "files": copied,
    }
    manifest_path(backup_dir).write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return backup_dir.name


def command_copy_to_modded(args: argparse.Namespace) -> None:
    data_root = Path(args.data_root).expanduser()
    backup_root = Path(args.backup_root).expanduser()
    user_root = steam_user_roots(data_root, args.steam_id)[0]
    profile = args.profile or active_profile_name(user_root)
    regular_saves = user_root / profile / "saves"
    modded_saves = user_root / "modded" / profile / "saves"

    if not regular_saves.exists():
        raise SystemExit(f"Regular profile saves directory does not exist: {regular_saves}")

    planned = []
    for source in iter_files_under(regular_saves):
        relative = source.relative_to(regular_saves)
        planned.append((source, modded_saves / relative))

    if not planned:
        raise SystemExit(f"No files found under {regular_saves}")

    if args.dry_run:
        for source, target in planned:
            print(f"Would copy {source} -> {target}")
        if args.delete_regular_after_copy:
            for source, _target in planned:
                print(f"Would delete {source}")
        return

    if not args.yes:
        raise SystemExit("Copying profile saves writes to the modded save directory. Re-run with --yes to confirm.")

    safety_id = None
    if not args.no_safety_backup:
        paths_to_save = [target for _source, target in planned]
        if args.delete_regular_after_copy:
            paths_to_save.extend(source for source, _target in planned)
        safety_id = create_path_backup(
            data_root,
            backup_root,
            paths_to_save,
            "pre-copy-to-modded",
            "-pre-copy-to-modded",
        )

    for source, target in planned:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        print(f"Copied {source} -> {target}")

    if args.delete_regular_after_copy:
        for source, _target in planned:
            source.unlink()
            print(f"Deleted regular save file {source}")

    if safety_id:
        print(f"Safety backup of overwritten/deleted files: {safety_id}")


def add_common_paths(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--data-root", default=os.fspath(DEFAULT_DATA_ROOT))
    parser.add_argument("--backup-root", default=os.fspath(DEFAULT_BACKUP_ROOT))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(required=True)

    backup = subparsers.add_parser("backup", help="create a timestamped save-data backup")
    add_common_paths(backup)
    backup.add_argument("--steam-id", help="Steam user id under the game's data root")
    backup.add_argument("--profile", help="profile directory to back up, for example profile1")
    backup.add_argument(
        "--scope",
        choices=("active-profile", "all-profiles", "steam-root"),
        default="active-profile",
        help="which save files to include",
    )
    backup.set_defaults(func=command_backup)

    list_cmd = subparsers.add_parser("list", help="list timestamped backups")
    list_cmd.add_argument("--backup-root", default=os.fspath(DEFAULT_BACKUP_ROOT))
    list_cmd.add_argument("--limit", type=int, default=20)
    list_cmd.add_argument("--format", choices=("table", "json"), default="table")
    list_cmd.set_defaults(func=command_list)

    show = subparsers.add_parser("show", help="show backup manifest JSON")
    show.add_argument("backup", help="backup id or unique prefix")
    show.add_argument("--backup-root", default=os.fspath(DEFAULT_BACKUP_ROOT))
    show.set_defaults(func=command_show)

    restore = subparsers.add_parser("restore", help="restore files from a selected backup timestamp")
    add_common_paths(restore)
    restore.add_argument("backup", help="backup id or unique prefix")
    restore.add_argument("--dry-run", action="store_true", help="print files that would be restored")
    restore.add_argument("--yes", action="store_true", help="confirm writing save files")
    restore.add_argument("--no-safety-backup", action="store_true", help="skip backup of overwritten files")
    restore.set_defaults(func=command_restore)

    copy_to_modded = subparsers.add_parser(
        "copy-to-modded",
        help="copy a regular profile's save files into the matching modded profile",
    )
    add_common_paths(copy_to_modded)
    copy_to_modded.add_argument("--steam-id", help="Steam user id under the game's data root")
    copy_to_modded.add_argument("--profile", help="profile directory to copy, for example profile1")
    copy_to_modded.add_argument("--dry-run", action="store_true", help="print files that would be copied")
    copy_to_modded.add_argument("--yes", action="store_true", help="confirm writing modded save files")
    copy_to_modded.add_argument(
        "--delete-regular-after-copy",
        action="store_true",
        help="delete copied regular-profile files after the modded copy succeeds",
    )
    copy_to_modded.add_argument(
        "--no-safety-backup",
        action="store_true",
        help="skip backup of overwritten modded files and deleted regular files",
    )
    copy_to_modded.set_defaults(func=command_copy_to_modded)
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
