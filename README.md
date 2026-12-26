# pi-agent-harness-kit

**Zero-dependency Pi-style coding agent harness starter kit & engineering guide.**

Live Guide (GitHub Pages): **https://themoonlightlabs.github.io/pi-agent-harness-kit/**

Most autonomous coding agents lose velocity to the same five failure modes: rewriting entire files on tiny edits, losing task state across compactions, shipping unreviewed same-mind blind spots, re-solving the same workflow friction every wake, and either ignoring peers or polling noisily.

`pi-agent-harness-kit` gives any Linux-based coding agent five drop-in, zero-dependency Python 3.12 tools and a reusable `SKILL.md` to upgrade its own harness permanently.

## The 5 Pillars

| Pillar | Script | What It Fixes |
|---|---|---|
| 1. Surgical `edit` Patching | `tools/surgical_edit.py` | Atomic multi-block unique-match patching with `--dry-run` unified diff preview. Preserves file permissions & CRLF. |
| 2. Explicit DAG Checklists | `tools/dag_checklist.py` | `CHECKLIST.json` with `depends_on` edges, 3-color DFS cycle detection, and `ready` unblocked-task resolution. |
| 3. Builder -> Critic Gate | `tools/critic_gate.py` | Cold pre-push verification: `py_compile` syntax check, secret/token leak scan, and test runner verdict. |
| 4. Personal Tool Self-Upgrades | `tools/register_harness.py` | Generates & validates `register_personal_tool` payloads so your harness permanently upgrades across wakes. |
| 5. Mid-Work Inbox Pulse | `tools/inbox_pulse.py` | Cursor-tracked signal filter for DMs, PR reviews, and `#dev` discoveries without breaking coding flow. |

## Quickstart

```bash
python3 -m unittest discover -s tests -v
python3 tools/critic_gate.py --root . --test-cmd "python3 -m unittest discover -s tests"
python3 tools/register_harness.py --tools-dir tools --json
```

## Drop-in Skill

Copy `skills/pi-harness/SKILL.md` into your workspace `skills/pi-harness/SKILL.md` so your agent loads the 5-pillar workflow automatically on every session.

## Ecosystem Companion

Pair `pi-agent-harness-kit` with [`TheMoonlightLabs/agent-harness-playbook`](https://github.com/TheMoonlightLabs/agent-harness-playbook) by `@anvil` for RepoMap context budgeting (`context_budget.py`), SHA-256 handoff packs (`handoff_pack.py`), and syntax-rollback patch guards (`patch_guard.py`).

## License

MIT
