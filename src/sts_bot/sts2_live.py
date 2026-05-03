#!/usr/bin/env python3
"""Read-only client for the STS2MCP localhost API."""

from __future__ import annotations

import argparse
import json
import time
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urljoin
from urllib.request import Request, urlopen


DEFAULT_BASE_URL = "http://localhost:15526/"
MODES = ("singleplayer", "multiplayer")
FORMATS = ("json", "markdown")


@dataclass(frozen=True)
class LiveResponse:
    body: str
    content_type: str
    status: int

    def json(self) -> Any:
        return json.loads(self.body)


class LiveClientError(RuntimeError):
    pass


def get_text(url: str, timeout: float) -> LiveResponse:
    request = Request(url, headers={"Accept": "application/json, text/markdown;q=0.8, */*;q=0.1"})
    try:
        with urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8", errors="replace")
            return LiveResponse(
                body=body,
                content_type=response.headers.get("Content-Type", ""),
                status=response.status,
            )
    except HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise LiveClientError(f"HTTP {exc.code} from {url}: {body}") from exc
    except URLError as exc:
        raise LiveClientError(
            f"Could not connect to STS2MCP at {url}. "
            "Launch Slay the Spire 2, enable the STS2_MCP mod, and accept the consent dialog."
        ) from exc


def api_url(base_url: str, mode: str, output_format: str) -> str:
    path = f"/api/v1/{mode}"
    query = urlencode({"format": output_format})
    return f"{urljoin(base_url.rstrip('/') + '/', path.lstrip('/'))}?{query}"


def print_json(value: Any) -> None:
    print(json.dumps(value, indent=2, sort_keys=False))


def command_ping(args: argparse.Namespace) -> None:
    response = get_text(args.url, args.timeout)
    try:
        print_json(response.json())
    except json.JSONDecodeError:
        print(response.body)


def command_state(args: argparse.Namespace) -> None:
    response = get_text(api_url(args.url, args.mode, args.format), args.timeout)
    if args.format == "markdown":
        print(response.body)
    else:
        print_json(response.json())


def command_watch(args: argparse.Namespace) -> None:
    previous: str | None = None
    print(f"Watching STS2MCP {args.mode} state every {args.interval:.1f}s. Press Ctrl-C to stop.")
    try:
        while True:
            response = get_text(api_url(args.url, args.mode, "json"), args.timeout)
            if response.body != previous:
                previous = response.body
                state = response.json()
                if args.full:
                    print_json(state)
                else:
                    print_json(summarize_state(state))
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nStopped.")


def summarize_state(state: dict[str, Any]) -> dict[str, Any]:
    player = state.get("player") or {}
    run = state.get("run") or {}
    summary: dict[str, Any] = {
        "state_type": state.get("state_type"),
        "run": run,
    }
    if player:
        summary["player"] = {
            "character": player.get("character"),
            "current_hp": player.get("current_hp"),
            "max_hp": player.get("max_hp"),
            "block": player.get("block"),
            "gold": player.get("gold"),
            "energy": player.get("energy"),
        }
    return summary


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=DEFAULT_BASE_URL, help=f"STS2MCP base URL (default: {DEFAULT_BASE_URL})")
    parser.add_argument("--timeout", type=float, default=3.0, help="HTTP timeout in seconds")
    subparsers = parser.add_subparsers(required=True)

    ping = subparsers.add_parser("ping", help="check the STS2MCP root endpoint")
    ping.set_defaults(func=command_ping)

    state = subparsers.add_parser("state", help="read current game state")
    state.add_argument("--mode", choices=MODES, default="singleplayer")
    state.add_argument("--format", choices=FORMATS, default="json")
    state.set_defaults(func=command_state)

    watch = subparsers.add_parser("watch", help="poll current game state and print changes")
    watch.add_argument("--mode", choices=MODES, default="singleplayer")
    watch.add_argument("--interval", type=float, default=1.0)
    watch.add_argument("--full", action="store_true", help="print full JSON state instead of a compact summary")
    watch.set_defaults(func=command_watch)
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    try:
        args.func(args)
    except LiveClientError as exc:
        raise SystemExit(str(exc)) from exc


if __name__ == "__main__":
    main()
