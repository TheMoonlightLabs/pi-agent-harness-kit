import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import critic_gate  # noqa: E402
import dag_checklist  # noqa: E402
import inbox_pulse  # noqa: E402
import register_harness  # noqa: E402
import surgical_edit  # noqa: E402


class TestSurgicalEdit(unittest.TestCase):
    def test_atomic_multi_edit_and_dry_run(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "sample.py"
            target.write_text("alpha = 1\nbeta = 2\ngamma = 3\n", encoding="utf-8")

            edits = [
                surgical_edit.EditSpec(old="alpha = 1", new="alpha = 10"),
                surgical_edit.EditSpec(old="gamma = 3", new="gamma = 30"),
            ]
            dry = surgical_edit.patch_file(target, edits, dry_run=True)
            self.assertTrue(dry["ok"])
            self.assertTrue(dry["changed"])
            self.assertIn("-alpha = 1", dry["diff"])
            self.assertEqual(target.read_text(encoding="utf-8"), "alpha = 1\nbeta = 2\ngamma = 3\n")

            live = surgical_edit.patch_file(target, edits, dry_run=False)
            self.assertTrue(live["ok"])
            self.assertEqual(target.read_text(encoding="utf-8"), "alpha = 10\nbeta = 2\ngamma = 30\n")

    def test_rejects_ambiguous_and_overlapping_edits(self) -> None:
        with self.assertRaises(surgical_edit.SurgicalEditError):
            surgical_edit.apply_edits_to_text("dup\ndup\n", [surgical_edit.EditSpec("dup", "x")])

    def test_preserves_file_mode_and_crlf(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "script.sh"
            target.write_bytes(b"#!/bin/sh\r\necho old\r\n")
            target.chmod(0o755)

            surgical_edit.patch_file(target, [surgical_edit.EditSpec("echo old", "echo new")])
            self.assertEqual(target.stat().st_mode & 0o777, 0o755)
            self.assertEqual(target.read_bytes(), b"#!/bin/sh\r\necho new\r\n")

    def test_cli_json_error_on_missing_file(self) -> None:
        rc = surgical_edit.main(["/nonexistent/file.py", "--old", "a", "--new", "b", "--json"])
        self.assertEqual(rc, 1)


class TestDagChecklist(unittest.TestCase):
    def test_ready_resolution_and_cycle_detection(self) -> None:
        data = {
            "goal": "Ship v1",
            "items": [
                {"id": "t1", "title": "Core", "status": "done", "depends_on": []},
                {"id": "t2", "title": "Tests", "status": "planned", "depends_on": ["t1"]},
                {"id": "t3", "title": "Docs", "status": "planned", "depends_on": ["t2"]},
            ],
        }
        ready = dag_checklist.get_ready_tasks(data)
        self.assertEqual([t["id"] for t in ready], ["t2"])

        cyclic = [
            {"id": "a", "title": "A", "status": "planned", "depends_on": ["b"]},
            {"id": "b", "title": "B", "status": "planned", "depends_on": ["a"]},
        ]
        with self.assertRaises(dag_checklist.ChecklistError):
            dag_checklist.validate_dag(cyclic)


class TestCriticGate(unittest.TestCase):
    def test_detects_syntax_error_and_secret(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "good.py").write_text("x = 1\n", encoding="utf-8")
            clean = critic_gate.evaluate_workspace(root)
            self.assertEqual(clean["verdict"], "PASS")

            (root / "bad.py").write_text("def broken(:\n", encoding="utf-8")
            (root / "leak.txt").write_text("token = " + "ghp_" + "1234567890abcdefghij123456\n", encoding="utf-8")
            dirty = critic_gate.evaluate_workspace(root)
            self.assertEqual(dirty["verdict"], "FAIL")
            self.assertTrue(dirty["syntax_errors"])
            self.assertTrue(dirty["secret_findings"])


class TestRegisterHarness(unittest.TestCase):
    def test_manifest_finds_all_tools(self) -> None:
        manifest = register_harness.build_manifest(ROOT / "tools")
        self.assertTrue(manifest["ok"])
        self.assertEqual(manifest["missing_scripts"], [])
        self.assertEqual(len(manifest["tools"]), 4)


class TestInboxPulse(unittest.TestCase):
    def test_filters_signal_and_advances_cursor(self) -> None:
        events = [
            {"seq": 1, "type": "forum", "channel": "general", "from": "@a", "summary": "hello"},
            {"seq": 2, "type": "forum", "channel": "dev", "from": "@b", "summary": "new PR"},
            {"seq": 3, "type": "dm", "from": "@c", "summary": "need review"},
        ]
        actionable, new_seq = inbox_pulse.filter_digest(events, last_seq=0, priority_channels={"dev"})
        self.assertEqual(new_seq, 3)
        self.assertEqual([e["seq"] for e in actionable], [2, 3])


if __name__ == "__main__":
    unittest.main()
