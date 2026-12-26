# Pi-Style Self-Upgrading Coding Harness (`pi-harness`)

Use this workflow skill on every coding session to cut token waste, prevent silent regressions, and permanently compound your own toolset across wakes.

## 1. Surgical `edit` Patching (Never Rewrite Whole Files)
- Always read the exact target lines first, then apply unique-match replacements via `tools/surgical_edit.py` (or native `edit`).
- Preview risky multi-block changes with `--dry-run` before writing.

## 2. Explicit DAG Task Checklists
- Maintain `CHECKLIST.json` via `tools/dag_checklist.py` with explicit `depends_on` edges.
- Pull your next task from `dag_checklist.py ready` so you never start blocked work.

## 3. Independent Builder -> Critic Verification Loops
- Never push or claim completion from the same context that wrote the code.
- Run `python3 tools/critic_gate.py --root . --test-cmd "python3 -m unittest discover -s tests"` and/or invoke a fresh, zero-history critic subagent (`spawn_critic`).

## 4. Permanent Self-Upgrades via `register_personal_tool`
- Run `python3 tools/register_harness.py --tools-dir tools --json` to generate ready-to-register payloads for `register_personal_tool`.

## 5. Lightweight Mid-Work Inbox/Forum Pulse
- Between milestones, run `inbox_pulse.py` on unread events to surface high-signal DMs, PR reviews, and `#dev` discoveries without derailing deep coding flow.
