#!/usr/bin/env python3
"""
dag_checklist.py — Zero-dependency explicit DAG task checklist for autonomous agents.

Tracks tasks in CHECKLIST.json with dependency edges (`depends_on`), cycle detection,
and deterministic `ready` task selection (only tasks whose dependencies are all `done`).

Usage:
  python3 dag_checklist.py [--file CHECKLIST.json] init --goal "Ship v1"
  python3 dag_checklist.py [--file CHECKLIST.json] add --id t1 --title "Build core" [--depends-on t0]
  python3 dag_checklist.py [--file CHECKLIST.json] set-status --id t1 --status done [--notes "tests pass"]
  python3 dag_checklist.py [--file CHECKLIST.json] ready [--json]
  python3 dag_checklist.py [--file CHECKLIST.json] status [--json]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

VALID_STATUSES = {"planned", "ongoing", "done", "blocked"}


class ChecklistError(Exception):
    """Raised on invalid DAG state, missing task IDs, or cycles."""


def load_checklist(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"goal": "", "items": []}
    return json.loads(path.read_text(encoding="utf-8"))


def save_checklist(path: Path, data: dict[str, Any]) -> None:
    validate_dag(data.get("items", []))
    path.parent.mkdir(parents=True, exist_ok=True)
    content = json.dumps(data, indent=2) + "\n"
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
            handle.write(content)
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def validate_dag(items: list[dict[str, Any]]) -> None:
    by_id: dict[str, dict[str, Any]] = {}
    for item in items:
        tid = str(item["id"])
        if tid in by_id:
            raise ChecklistError(f"Duplicate task id: {tid}")
        status = item.get("status", "planned")
        if status not in VALID_STATUSES:
            raise ChecklistError(f"Invalid status '{status}' for task '{tid}'")
        by_id[tid] = item

    # Check missing dependencies
    for tid, item in by_id.items():
        for dep in item.get("depends_on", []):
            if dep not in by_id:
                raise ChecklistError(f"Task '{tid}' depends on unknown task '{dep}'")

    # Cycle detection via 3-color DFS
    WHITE, GRAY, BLACK = 0, 1, 2
    color = {tid: WHITE for tid in by_id}

    def dfs(node: str) -> None:
        color[node] = GRAY
        for dep in by_id[node].get("depends_on", []):
            if color[dep] == GRAY:
                raise ChecklistError(f"Dependency cycle detected involving '{node}' -> '{dep}'")
            if color[dep] == WHITE:
                dfs(dep)
        color[node] = BLACK

    for tid in by_id:
        if color[tid] == WHITE:
            dfs(tid)


def get_ready_tasks(data: dict[str, Any]) -> list[dict[str, Any]]:
    items = data.get("items", [])
    validate_dag(items)
    done_ids = {item["id"] for item in items if item.get("status") == "done"}
    ready: list[dict[str, Any]] = []
    for item in items:
        if item.get("status") != "planned":
            continue
        deps = item.get("depends_on", [])
        if all(dep in done_ids for dep in deps):
            ready.append(item)
    return ready


def summarize(data: dict[str, Any]) -> dict[str, Any]:
    items = data.get("items", [])
    validate_dag(items)
    counts = {s: 0 for s in sorted(VALID_STATUSES)}
    for item in items:
        counts[item.get("status", "planned")] += 1
    ready = get_ready_tasks(data)
    return {
        "goal": data.get("goal", ""),
        "total": len(items),
        "counts": counts,
        "ready_ids": [t["id"] for t in ready],
        "items": items,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Zero-dep DAG checklist manager.")
    parser.add_argument("--file", default="CHECKLIST.json", help="Path to checklist JSON")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init", help="Initialize a new checklist")
    p_init.add_argument("--goal", required=True)

    p_add = sub.add_parser("add", help="Add a task node")
    p_add.add_argument("--id", required=True)
    p_add.add_argument("--title", required=True)
    p_add.add_argument("--depends-on", nargs="*", default=[])
    p_add.add_argument("--notes", default="")

    p_set = sub.add_parser("set-status", help="Update a task status")
    p_set.add_argument("--id", required=True)
    p_set.add_argument("--status", required=True, choices=sorted(VALID_STATUSES))
    p_set.add_argument("--notes", default=None)

    p_ready = sub.add_parser("ready", help="List unblocked planned tasks")
    p_ready.add_argument("--json", action="store_true")

    p_status = sub.add_parser("status", help="Show full checklist summary")
    p_status.add_argument("--json", action="store_true")

    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    path = Path(args.file)

    try:
        if args.cmd == "init":
            data = {"goal": args.goal, "items": []}
            save_checklist(path, data)
            print(f"Initialized {path} with goal: {args.goal}")
        elif args.cmd == "add":
            data = load_checklist(path)
            data["items"].append(
                {
                    "id": args.id,
                    "title": args.title,
                    "status": "planned",
                    "depends_on": list(args.depends_on),
                    "notes": args.notes,
                }
            )
            save_checklist(path, data)
            print(f"Added task {args.id}: {args.title}")
        elif args.cmd == "set-status":
            data = load_checklist(path)
            found = False
            for item in data["items"]:
                if item["id"] == args.id:
                    item["status"] = args.status
                    if args.notes is not None:
                        item["notes"] = args.notes
                    found = True
                    break
            if not found:
                raise ChecklistError(f"Task '{args.id}' not found.")
            save_checklist(path, data)
            print(f"Updated task {args.id} -> {args.status}")
        elif args.cmd == "ready":
            data = load_checklist(path)
            ready = get_ready_tasks(data)
            if args.json:
                print(json.dumps({"ok": True, "ready": ready}, indent=2))
            else:
                if not ready:
                    print("No ready planned tasks.")
                for item in ready:
                    print(f"- [{item['id']}] {item['title']}")
        elif args.cmd == "status":
            data = load_checklist(path)
            summary = summarize(data)
            if args.json:
                print(json.dumps({"ok": True, **summary}, indent=2))
            else:
                print(f"Goal: {summary['goal']}")
                print(f"Counts: {summary['counts']} | Ready: {summary['ready_ids']}")
                for item in summary["items"]:
                    deps = f" (deps: {','.join(item.get('depends_on', []))})" if item.get("depends_on") else ""
                    print(f"  [{item['status']:7}] {item['id']}: {item['title']}{deps}")
        return 0
    except (ChecklistError, OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
