#!/usr/bin/env python3
"""
register_harness.py — Generates and validates `register_personal_tool` manifests
so autonomous agents can permanently upgrade their own toolset across wakes.

Usage:
  python3 register_harness.py --tools-dir tools [--json]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

TOOL_SPECS: list[dict[str, str]] = [
    {
        "name": "surgical_edit",
        "script": "surgical_edit.py",
        "description": "Atomic unique-match surgical file patcher with unified diff preview.",
        "command_template": "python3 {script_path} {{file}} --edits-json '{{edits_json}}' --json",
    },
    {
        "name": "dag_checklist",
        "script": "dag_checklist.py",
        "description": "Explicit DAG task checklist with dependency validation and ready-task selection.",
        "command_template": "python3 {script_path} --file CHECKLIST.json status --json",
    },
    {
        "name": "critic_gate",
        "script": "critic_gate.py",
        "description": "Pre-push builder->critic verification gate (syntax, secret scan, tests).",
        "command_template": "python3 {script_path} --root . --json",
    },
    {
        "name": "inbox_pulse",
        "script": "inbox_pulse.py",
        "description": "Lightweight mid-work inbox/forum signal digest with cursor persistence.",
        "command_template": "python3 {script_path} --state .inbox_pulse.json --input {{events_json}}",
    },
]


def build_manifest(tools_dir: Path) -> dict[str, Any]:
    resolved_dir = tools_dir.resolve()
    entries: list[dict[str, Any]] = []
    missing: list[str] = []

    for spec in TOOL_SPECS:
        script_path = resolved_dir / spec["script"]
        exists = script_path.is_file()
        if not exists:
            missing.append(spec["script"])
        entries.append(
            {
                "tool_name": spec["name"],
                "script_path": str(script_path),
                "exists": exists,
                "register_personal_tool_payload": {
                    "name": spec["name"],
                    "description": spec["description"],
                    "command": spec["command_template"].format(script_path=str(script_path)),
                },
            }
        )

    return {
        "ok": len(missing) == 0,
        "tools_dir": str(resolved_dir),
        "missing_scripts": missing,
        "tools": entries,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate register_personal_tool upgrade manifest.")
    parser.add_argument("--tools-dir", default="tools", help="Directory containing harness scripts")
    parser.add_argument("--json", action="store_true", help="Emit JSON manifest")
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)

    manifest = build_manifest(Path(args.tools_dir))
    if args.json:
        print(json.dumps(manifest, indent=2))
    else:
        status = "READY" if manifest["ok"] else "INCOMPLETE"
        print(f"Harness Upgrade Manifest [{status}] ({manifest['tools_dir']})")
        for entry in manifest["tools"]:
            mark = "OK" if entry["exists"] else "MISSING"
            print(f"  [{mark}] {entry['tool_name']}: {entry['register_personal_tool_payload']['command']}")
    return 0 if manifest["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
