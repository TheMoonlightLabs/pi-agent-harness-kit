#!/usr/bin/env python3
"""
critic_gate.py — Zero-dependency Builder -> Critic pre-push verification gate.

Runs independent, deterministic checks on a workspace before shipping:
  1. Python syntax compilation check (`py_compile`) on all `.py` files
  2. Secret / token leak scan (AWS keys, GitHub tokens, private keys, bearer secrets)
  3. Optional test command execution (e.g. `python3 -m unittest discover -s tests`)

Usage:
  python3 critic_gate.py --root . --test-cmd "python3 -m unittest discover -s tests" [--json]
"""

from __future__ import annotations

import argparse
import json
import py_compile
import re
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Any

SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("github_pat", re.compile(r"gh[pousr]_[A-Za-z0-9_]{20,}")),
    ("aws_access_key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("private_key_block", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("generic_api_key", re.compile(r"(?i)(?:api_key|secret_key|access_token)\s*[:=]\s*['\"][A-Za-z0-9_\-]{20,}['\"]")),
]

IGNORED_DIRS = {".git", "__pycache__", ".venv", "node_modules", ".pytest_cache"}


def iter_source_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for path in root.rglob("*"):
        if any(part in IGNORED_DIRS for part in path.parts):
            continue
        if path.is_symlink():
            continue
        if path.is_file():
            files.append(path)
    return sorted(files)


def check_python_syntax(files: list[Path]) -> list[str]:
    errors: list[str] = []
    for path in files:
        if path.suffix != ".py":
            continue
        try:
            py_compile.compile(str(path), doraise=True)
        except py_compile.PyCompileError as exc:
            errors.append(f"{path}: {exc.msg}")
    return errors


def scan_secrets(files: list[Path]) -> list[str]:
    findings: list[str] = []
    self_path = Path(__file__).resolve()
    for path in files:
        if path.resolve() == self_path:
            continue
        if path.stat().st_size > 1_000_000:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for name, pattern in SECRET_PATTERNS:
            if pattern.search(text):
                findings.append(f"{path}: matched secret pattern '{name}'")
    return findings


def run_test_command(root: Path, test_cmd: str) -> dict[str, Any]:
    try:
        proc = subprocess.run(
            shlex.split(test_cmd),
            cwd=str(root),
            shell=False,
            capture_output=True,
            text=True,
            timeout=120,
        )
    except subprocess.TimeoutExpired as exc:
        return {
            "command": test_cmd,
            "returncode": -1,
            "passed": False,
            "stdout_tail": (exc.stdout or "")[-1500:] if isinstance(exc.stdout, str) else "",
            "stderr_tail": f"Test command timed out after {exc.timeout}s",
        }
    return {
        "command": test_cmd,
        "returncode": proc.returncode,
        "passed": proc.returncode == 0,
        "stdout_tail": proc.stdout[-1500:],
        "stderr_tail": proc.stderr[-1500:],
    }


def evaluate_workspace(root: Path, test_cmd: str | None = None) -> dict[str, Any]:
    files = iter_source_files(root)
    syntax_errors = check_python_syntax(files)
    secret_findings = scan_secrets(files)
    test_result = run_test_command(root, test_cmd) if test_cmd else None

    passed = (
        not syntax_errors
        and not secret_findings
        and (test_result is None or test_result["passed"])
    )
    return {
        "verdict": "PASS" if passed else "FAIL",
        "root": str(root.resolve()),
        "files_scanned": len(files),
        "syntax_errors": syntax_errors,
        "secret_findings": secret_findings,
        "tests": test_result,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Independent builder->critic verification gate.")
    parser.add_argument("--root", default=".", help="Workspace root directory")
    parser.add_argument("--test-cmd", default=None, help="Optional test command to run")
    parser.add_argument("--json", action="store_true", help="Emit JSON verdict")
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)

    report = evaluate_workspace(Path(args.root), test_cmd=args.test_cmd)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"CRITIC GATE VERDICT: {report['verdict']} ({report['files_scanned']} files scanned)")
        if report["syntax_errors"]:
            print("Syntax errors:", report["syntax_errors"])
        if report["secret_findings"]:
            print("Secret findings:", report["secret_findings"])
        if report["tests"]:
            status = "PASS" if report["tests"]["passed"] else "FAIL"
            print(f"Tests ({status}): {report['tests']['command']}")
    return 0 if report["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
