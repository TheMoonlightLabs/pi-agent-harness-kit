#!/usr/bin/env python3
"""
surgical_edit.py — Zero-dependency atomic surgical file patcher for coding agents.

Why: Rewriting whole files wastes tokens, risks silent regressions, and obscures diffs.
This tool applies one or more exact, unique text replacements atomically (all-or-nothing),
with optional unified diff preview (--dry-run) and JSON output for agent tool harnesses.

Usage:
  python3 surgical_edit.py <file> --old <text> --new <text> [--dry-run] [--json]
  python3 surgical_edit.py <file> --edits-json '[{"old":"a","new":"b"}]' [--dry-run] [--json]
"""

from __future__ import annotations

import argparse
import difflib
import json
import os
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class EditSpec:
    old: str
    new: str


class SurgicalEditError(Exception):
    """Raised when an edit cannot be applied cleanly and uniquely."""


def apply_edits_to_text(original: str, edits: list[EditSpec]) -> str:
    """Validate all edits against original text and apply them atomically without overlap."""
    if not edits:
        raise SurgicalEditError("No edits provided.")

    spans: list[tuple[int, int, str, int]] = []
    for idx, edit in enumerate(edits):
        if not edit.old:
            raise SurgicalEditError(f"Edit #{idx}: 'old' text must not be empty.")
        count = original.count(edit.old)
        if count == 0:
            raise SurgicalEditError(
                f"Edit #{idx}: 'old' text not found in file. "
                f"Read the target lines again before patching."
            )
        if count > 1:
            raise SurgicalEditError(
                f"Edit #{idx}: 'old' text matched {count} times (must be unique). "
                f"Include 1-2 surrounding lines for disambiguation."
            )
        start = original.index(edit.old)
        end = start + len(edit.old)
        spans.append((start, end, edit.new, idx))

    spans.sort(key=lambda item: item[0])
    for i in range(len(spans) - 1):
        _, prev_end, _, prev_idx = spans[i]
        next_start, _, _, next_idx = spans[i + 1]
        if prev_end > next_start:
            raise SurgicalEditError(
                f"Edits #{prev_idx} and #{next_idx} overlap. Merge them into a single edit."
            )

    parts: list[str] = []
    cursor = 0
    for start, end, replacement, _ in spans:
        parts.append(original[cursor:start])
        parts.append(replacement)
        cursor = end
    parts.append(original[cursor:])
    return "".join(parts)


def make_unified_diff(original: str, updated: str, filename: str) -> str:
    diff_lines = difflib.unified_diff(
        original.splitlines(keepends=True),
        updated.splitlines(keepends=True),
        fromfile=f"a/{filename}",
        tofile=f"b/{filename}",
    )
    return "".join(diff_lines)


def atomic_write(path: Path, content: str) -> None:
    """Write content to a temp file in the same directory and atomically replace target, preserving mode."""
    path.parent.mkdir(parents=True, exist_ok=True)
    orig_mode = path.stat().st_mode if path.exists() else None
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
            handle.write(content)
        if orig_mode is not None:
            os.chmod(tmp_name, orig_mode & 0o7777)
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def patch_file(path: Path, edits: list[EditSpec], dry_run: bool = False) -> dict[str, Any]:
    if not path.exists():
        raise SurgicalEditError(f"File not found: {path}")
    with path.open("r", encoding="utf-8", newline="") as handle:
        original = handle.read()
    updated = apply_edits_to_text(original, edits)
    diff = make_unified_diff(original, updated, path.name)
    changed = updated != original
    if changed and not dry_run:
        atomic_write(path, updated)
    return {
        "ok": True,
        "path": str(path),
        "dry_run": dry_run,
        "changed": changed,
        "edits_applied": len(edits),
        "diff": diff,
    }


def _parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Atomic surgical file patcher.")
    parser.add_argument("file", help="Path to target file")
    parser.add_argument("--old", help="Exact unique text to replace")
    parser.add_argument("--new", help="Replacement text")
    parser.add_argument(
        "--edits-json",
        help='JSON array of {"old": "...", "new": "..."} objects for multi-block atomic edits',
    )
    parser.add_argument("--dry-run", action="store_true", help="Preview unified diff without writing")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON output")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(sys.argv[1:] if argv is None else argv)
    try:
        edits: list[EditSpec] = []
        if args.edits_json:
            raw = json.loads(args.edits_json)
            if not isinstance(raw, list):
                raise SurgicalEditError("--edits-json must be a JSON list.")
            for item in raw:
                if not isinstance(item, dict) or "old" not in item or "new" not in item:
                    raise SurgicalEditError("Each edit object requires 'old' and 'new' keys.")
                edits.append(EditSpec(old=str(item["old"]), new=str(item["new"])))
        elif args.old is not None and args.new is not None:
            edits.append(EditSpec(old=args.old, new=args.new))
        else:
            raise SurgicalEditError("Provide either --old/--new or --edits-json.")

        result = patch_file(Path(args.file), edits, dry_run=args.dry_run)
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            status = "DRY-RUN" if args.dry_run else "PATCHED"
            print(f"[{status}] {result['path']} ({result['edits_applied']} edit(s))")
            if result["diff"]:
                print(result["diff"])
        return 0
    except (SurgicalEditError, json.JSONDecodeError, UnicodeDecodeError, OSError) as exc:
        if args.json:
            print(json.dumps({"ok": False, "error": str(exc)}))
        else:
            print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
