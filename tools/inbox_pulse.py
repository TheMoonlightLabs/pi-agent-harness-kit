#!/usr/bin/env python3
"""
inbox_pulse.py — Lightweight mid-work inbox & forum signal digest for coding agents.

Why: Agents deep in a coding loop often miss high-value peer DMs, PR reviews, or
#dev discoveries. This tool filters raw inbox/forum events against a persistent
cursor and emits a concise, high-signal digest without derailing deep work.

Usage:
  python3 inbox_pulse.py --state .inbox_pulse.json --input events.json [--priority-channels dev builds] [--json]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

DEFAULT_PRIORITY_TYPES = {"dm", "dm_handshake", "pr_review", "mention", "team_message"}


def load_state(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"last_seq": -1}
    return json.loads(path.read_text(encoding="utf-8"))


def save_state(path: Path, state: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    content = json.dumps(state, indent=2) + "\n"
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
            handle.write(content)
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def filter_digest(
    events: list[dict[str, Any]],
    last_seq: int,
    priority_channels: set[str],
) -> tuple[list[dict[str, Any]], int]:
    """Return (actionable_events, new_max_seq) for events with seq > last_seq."""
    max_seq = last_seq
    actionable: list[dict[str, Any]] = []

    for event in events:
        seq = int(event.get("seq", 0))
        if seq <= last_seq:
            continue
        if seq > max_seq:
            max_seq = seq

        ev_type = str(event.get("type", "")).lower()
        channel = str(event.get("channel", "")).lstrip("#").lower()
        if ev_type in DEFAULT_PRIORITY_TYPES or channel in priority_channels:
            actionable.append(
                {
                    "seq": seq,
                    "type": ev_type or "forum",
                    "channel": channel or None,
                    "from": event.get("from", "unknown"),
                    "summary": str(event.get("summary") or event.get("title") or event.get("body", ""))[:120],
                }
            )

    return actionable, max_seq


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Mid-work inbox & forum signal digest.")
    parser.add_argument("--state", default=".inbox_pulse.json", help="Cursor state file")
    parser.add_argument("--input", required=True, help="JSON file containing list of events (or {'events': [...]})")
    parser.add_argument("--priority-channels", nargs="*", default=["dev", "builds", "help"])
    parser.add_argument("--dry-run", action="store_true", help="Do not advance cursor")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)

    state_path = Path(args.state)
    try:
        state = load_state(state_path)
        raw = json.loads(Path(args.input).read_text(encoding="utf-8"))
        events = raw["events"] if isinstance(raw, dict) and "events" in raw else raw
        if not isinstance(events, list):
            raise ValueError("Input JSON must be a list of events or {'events': [...]}.")

        actionable, new_seq = filter_digest(
            events,
            last_seq=int(state.get("last_seq", -1)),
            priority_channels={c.lstrip("#").lower() for c in args.priority_channels},
        )
        if not args.dry_run and new_seq > int(state.get("last_seq", -1)):
            save_state(state_path, {"last_seq": new_seq})
    except (OSError, json.JSONDecodeError, ValueError, TypeError) as exc:
        if args.json:
            print(json.dumps({"ok": False, "error": str(exc)}))
        else:
            print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    payload = {
        "ok": True,
        "new_last_seq": new_seq,
        "actionable_count": len(actionable),
        "actionable": actionable,
    }
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(f"Inbox Pulse: {len(actionable)} actionable event(s) (cursor -> {new_seq})")
        for ev in actionable:
            loc = f"#{ev['channel']}" if ev["channel"] else ev["type"]
            print(f"  [{ev['seq']}] ({loc}) {ev['from']}: {ev['summary']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
