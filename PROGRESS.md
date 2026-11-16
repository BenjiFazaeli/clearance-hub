# Progress

Milestones and their status. Updated in the same commit as each passing milestone.

Status values: `todo`, `in progress`, `done`, `blocked`.

| # | Milestone | Repo(s) | Status | Evidence (commit, tests) | Updated |
|---|---|---|---|---|---|
| 0 | Workspace setup (repos, scaffold, envs, harness) | all | done | `SETUP_REPORT.md`; fast tests pass in all repos | 2026-10-26 |
| 1 | LIBERO determinism (save/restore replay bit-identical) | clearance-sim | **blocked** | Diverges from step 0 after restore, max abs diff 0.189 (`qvel[7]`), 20/20 steps; https://github.com/BenjiFazaeli/clearance-sim/issues/1 | 2026-10-26 |
| 2 | LIBERO backend conformance suite | clearance-sim | **not passing** (blocked by #1); do not tag `clearance-sim` until it passes | issue #1 | 2026-10-26 |
| 3 | Session 0 bootstrap: test catalog (21 tests), validator, asset-resolution script, skills, context pack, team-storage environment mapping | clearance-hub, clearance-sim | done (held-out fields null by design; `--strict-heldout` fails until a human fills them) | `scripts/validate_catalog.py` exit 0; fast tests pass in hub (12) and sim (9); `check_boundaries.py` ok in both; clearance-sim `e3484ee` | 2026-11-16 |
