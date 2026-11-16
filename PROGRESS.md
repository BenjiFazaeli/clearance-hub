# Progress

Milestones and their status. Updated in the same commit as each passing milestone.

Status values: `todo`, `in progress`, `done`, `blocked`.

| # | Milestone | Repo(s) | Status | Evidence (commit, tests) | Updated |
|---|---|---|---|---|---|
| 0 | Workspace setup (repos, scaffold, envs, harness) | all | done | `SETUP_REPORT.md`; fast tests pass in all repos | 2026-10-26 |
| 1 | LIBERO determinism (save/restore replay bit-identical) | clearance-sim | **blocked** | Diverges from step 0 after restore, max abs diff 0.189 (`qvel[7]`), 20/20 steps; https://github.com/BenjiFazaeli/clearance-sim/issues/1 | 2026-10-26 |
| 2 | LIBERO backend conformance suite | clearance-sim | **not passing** (blocked by #1); do not tag `clearance-sim` until it passes | issue #1 | 2026-10-26 |
| 3 | Session 0 bootstrap: test catalog (21 tests), validator, asset-resolution script, skills, context pack, team-storage environment mapping | clearance-hub, clearance-sim | done (held-out fields null by design; `--strict-heldout` fails until a human fills them) | `scripts/validate_catalog.py` exit 0; fast tests pass in hub (12) and sim (9); `check_boundaries.py` ok in both; clearance-sim `e3484ee` | 2026-11-16 |
| 4 | Session 1 environments: RoboLab installed (Isaac Sim 5.0.0 + Isaac Lab 2.2.0, in-container), smoke runs for RoboLab, MolmoSpaces, LIBERO and the openpi server, pi0.5 checkpoint verified | clearance-hub (ops), team storage | done | RoboLab job 7110177: `pytest tests/` exit 0 (417 passed, 1 skipped), pi05 on BananaInBowlTask 10 envs 8/10 success; LIBERO job 7109420 PASS; checkpoint job 7109451 sha256 match; MolmoSpaces and openpi round-trip PASS inside session job 7108088 (MolmoSpaces job 7109611 on H200 hung and aborted, cause not established; first openpi run timed out on the droid config, second passed); details in `setup/install-log.md` | 2026-11-16 |
| 5 | Block A items 1 and 2: RoboLab state logger (HK10), contact sensor (HK11), signals (HK12: distance, speed near object, contact force, tilt), hazard visibility (HK13), one episode log per episode | clearance-sim, clearance-hub (ops) | done for RoboLab; item 3 (margin module) **blocked** on the spec export to `docs/spec/` | Jobs 7116674 and 7116675 (2 envs each, rtx_6000): logs equal RoboLab's own recording (object position error 0, joint error 0, same step counts), contact and distance consistent, pixel counts track the video; frames at rows 40/61/77/100/145 checked by eye against the log; sim fast tests 33 passed | 2026-11-16 |
