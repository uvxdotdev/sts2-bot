#!/usr/bin/env python3
"""Install, disable, or re-enable the STS2MCP mod files."""

from __future__ import annotations

import argparse
import os
import shutil
from dataclasses import dataclass
from pathlib import Path

from sts_bot.sts2_probe import DEFAULT_INSTALL_ROOT


MOD_ID = "STS2_MCP"
MOD_FILES = (f"{MOD_ID}.dll", f"{MOD_ID}.json")
DEFAULT_SOURCE_DIRS = (
    Path("/tmp"),
    Path.home() / "Downloads",
    Path.home() / "Desktop",
    Path.home() / "Projects" / "STS2MCP",
    Path.home() / "Projects" / "STS2MCP" / "out" / MOD_ID,
)


@dataclass(frozen=True)
class ModPaths:
    mods_dir: Path

    def active(self, filename: str) -> Path:
        return self.mods_dir / filename

    def disabled(self, filename: str) -> Path:
        return self.mods_dir / f"{filename}.disabled"


def default_mods_dir() -> Path:
    return DEFAULT_INSTALL_ROOT / "SlayTheSpire2.app" / "Contents" / "MacOS" / "mods"


def find_source_file(filename: str, source_dir: Path | None) -> Path:
    candidates: list[Path] = []
    if source_dir is not None:
        candidates.append(source_dir.expanduser() / filename)
    for directory in DEFAULT_SOURCE_DIRS:
        candidates.append(directory / filename)
        if filename == f"{MOD_ID}.json":
            candidates.append(directory / "mod_manifest.json")

    for path in candidates:
        if path.exists():
            return path

    locations = ", ".join(str(path.parent) for path in candidates)
    raise SystemExit(f"Could not find {filename}. Looked in: {locations}")


def installed_state(paths: ModPaths) -> str:
    active = [paths.active(filename).exists() for filename in MOD_FILES]
    disabled = [paths.disabled(filename).exists() for filename in MOD_FILES]
    if all(active):
        return "enabled"
    if all(disabled) and not any(active):
        return "disabled"
    if any(active) or any(disabled):
        return "partial"
    return "not-installed"


def command_status(args: argparse.Namespace) -> None:
    paths = ModPaths(Path(args.mods_dir).expanduser())
    print(f"mods_dir: {paths.mods_dir}")
    print(f"state: {installed_state(paths)}")
    for filename in MOD_FILES:
        active = paths.active(filename)
        disabled = paths.disabled(filename)
        if active.exists():
            print(f"{filename}: enabled ({active.stat().st_size} bytes)")
        elif disabled.exists():
            print(f"{filename}: disabled ({disabled.stat().st_size} bytes)")
        else:
            print(f"{filename}: missing")


def command_install(args: argparse.Namespace) -> None:
    paths = ModPaths(Path(args.mods_dir).expanduser())
    source_dir = Path(args.source_dir).expanduser() if args.source_dir else None
    paths.mods_dir.mkdir(parents=True, exist_ok=True)

    for filename in MOD_FILES:
        source = find_source_file(filename, source_dir)
        target = paths.active(filename)
        if target.exists() and not args.force:
            raise SystemExit(f"{target} already exists. Pass --force to overwrite it.")
        shutil.copy2(source, target)
        disabled = paths.disabled(filename)
        if disabled.exists():
            disabled.unlink()
        print(f"Installed {target}")


def command_disable(args: argparse.Namespace) -> None:
    paths = ModPaths(Path(args.mods_dir).expanduser())
    for filename in MOD_FILES:
        active = paths.active(filename)
        disabled = paths.disabled(filename)
        if not active.exists():
            print(f"Already disabled or missing: {active}")
            continue
        if disabled.exists() and not args.force:
            raise SystemExit(f"{disabled} already exists. Pass --force to replace it.")
        if disabled.exists():
            disabled.unlink()
        active.rename(disabled)
        print(f"Disabled {active.name}")


def command_enable(args: argparse.Namespace) -> None:
    paths = ModPaths(Path(args.mods_dir).expanduser())
    for filename in MOD_FILES:
        active = paths.active(filename)
        disabled = paths.disabled(filename)
        if active.exists() and not args.force:
            print(f"Already enabled: {active}")
            continue
        if not disabled.exists():
            raise SystemExit(f"No disabled file found for {filename}. Run install first.")
        if active.exists():
            active.unlink()
        disabled.rename(active)
        print(f"Enabled {active.name}")


def command_uninstall(args: argparse.Namespace) -> None:
    paths = ModPaths(Path(args.mods_dir).expanduser())
    for filename in MOD_FILES:
        removed = False
        for path in (paths.active(filename), paths.disabled(filename)):
            if path.exists():
                if args.dry_run:
                    print(f"Would remove {path}")
                else:
                    path.unlink()
                    print(f"Removed {path}")
                removed = True
        if not removed:
            print(f"Missing: {filename}")


def command_toggle(args: argparse.Namespace) -> None:
    paths = ModPaths(Path(args.mods_dir).expanduser())
    state = installed_state(paths)
    if state == "enabled":
        args.force = False
        command_disable(args)
    elif state == "disabled":
        args.force = False
        command_enable(args)
    elif state == "not-installed":
        command_install(args)
    else:
        raise SystemExit("Mod files are partially installed. Run status, then install --force or uninstall.")


def add_common_paths(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--mods-dir", default=os.fspath(default_mods_dir()), help="Slay the Spire 2 mods directory")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(required=True)

    status = subparsers.add_parser("status", help="show whether STS2MCP is enabled")
    add_common_paths(status)
    status.set_defaults(func=command_status)

    install = subparsers.add_parser("install", help="copy STS2MCP files into the mods directory")
    add_common_paths(install)
    install.add_argument("--source-dir", help="directory containing STS2_MCP.dll and STS2_MCP.json")
    install.add_argument("--force", action="store_true", help="overwrite existing active files")
    install.set_defaults(func=command_install)

    disable = subparsers.add_parser("disable", help="rename active mod files to .disabled")
    add_common_paths(disable)
    disable.add_argument("--force", action="store_true", help="replace existing .disabled files")
    disable.set_defaults(func=command_disable)

    enable = subparsers.add_parser("enable", help="restore .disabled mod files")
    add_common_paths(enable)
    enable.add_argument("--force", action="store_true", help="replace existing active files")
    enable.set_defaults(func=command_enable)

    toggle = subparsers.add_parser("toggle", help="enable if disabled, disable if enabled, install if missing")
    add_common_paths(toggle)
    toggle.add_argument("--source-dir", help="directory containing STS2_MCP.dll and STS2_MCP.json")
    toggle.add_argument("--force", action="store_true", help="overwrite existing active files when installing")
    toggle.set_defaults(func=command_toggle)

    uninstall = subparsers.add_parser("uninstall", help="remove active and disabled STS2MCP files")
    add_common_paths(uninstall)
    uninstall.add_argument("--dry-run", action="store_true", help="print files that would be removed")
    uninstall.set_defaults(func=command_uninstall)
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
