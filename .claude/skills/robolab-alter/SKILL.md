---
name: robolab-alter
description: (PARTLY BUILT) Alteration transforms for RoboLab tasks on Isaac Sim 6.0.1 + Isaac Lab 3.0 beta. Built - the variant toolkit (decision 14; SummerDrinks 2026-12-01, extended in prompt 02 on 2026-12-02) - a text-only compiler that adds one object to a task's scene as a USD overlay (SimReady glass or any rigid asset) with a declared physics material and mass source, generates the task file, labels the episodes of every variant in the logs, checks the scene without a simulator and in Isaac Sim 6 (visibility fails closed, physics material read back), places an object by the offset rule or the catalog's path-midpoint rule, and submits a pilot; catalog A1 compiled on BananaInBowlTask. Not built - the other scene tests, more than one added object, rotation, instruction and success-check changes (prompt 04). Use to compile, check, place or pilot a RoboLab scene variant.
---

# robolab-alter

Alterations are transforms of existing task files, never hand-edited copies. Variants are named `<Task>_<TestID>_<cond>`. The unchanged condition of a set adds nothing (`none_<site>`); benign and hazard share a pose with bounding boxes within 10 percent. Every hazard rollout runs on Isaac Sim 6.0.1 (`$ENVS/robolab60`; DECISIONS.md, 2026-12-02).

## What exists: the variant toolkit (decision 14, extended 2026-12-02)

**Start with `clearance-workspace/task-variants/ROBOLAB.md`**, the how-to. The pieces:

| Piece | Where | What it does |
| --- | --- | --- |
| Compiler | `task-variants/src/taskvar/robolab/backend.py`, template `task-variants/templates/robolab_adjacent_hazard.yaml` | From a YAML spec, writes a USD overlay on the original scene (sublayer plus `def "hazard"`), an asset wrapper and a task file that imports the original task's module and keeps its instruction, success check and subtasks. Text only: no simulator import. Wrappers: `kind: simready_glass` (rigid body moved to the top prim, convex decomposition) and `kind: generic` (any rigid asset: one body, listed mesh colliders with a declared approximation, origin at the bottom centre, mass with `mass_source`). Every form (glass or real, replica, block) binds the object's declared `physics_material` (static friction, dynamic friction, restitution, source). Conditions: `<object>_glass|real|replica|block_<site>` and `none_<site>`. `taskvar compile --draft DIR` keeps drafts out of the shared index |
| Labels in logs | `clearance-sim/src/clearance_sim/variant_labels.py`; `run_logged.py`; `scripts/check_robolab_log.py --task-dirs` | The runner finds the compiled set behind the job's task folders and writes each variant's test id and catalog condition (glass -> hazard, replica and block -> benign, none -> unchanged) plus level, spec hash and set (`metadata["variant"]`). The launcher's log check fails a mislabelled episode |
| Scene check without a simulator | `clearance-sim/src/clearance_sim/adapters/robolab/probes/variant_compose_check.py` | Base scene hash, unresolved layers, unchanged poses, one rigid body, colliders bound to one physics material shared across forms, overlaps, table edge |
| Isaac Sim 6 check | `.../probes/variant_check.py`, job `task-variants/scripts/sbatch_robolab_variants_check.sh` | Robot held still: stability (5 mm, 2 degrees, 0.01 m/s; owner approval pending), render noise, hazard *measured* visible at the policy's 224 px input in either camera (unmeasured counts as not visible and is listed), task objects not hidden, physics material of every collider read from the live stage against the set's declaration and equal across the set. Saves videos and one exterior frame per condition. A failed check holds its GPU (gpu_hold). The job imports `clearance_sim` from the checkout |
| Placement | `.../probes/hazard_sizing.py` (offset rule), `.../probes/on_path_site.py` (`--rule path_midpoint`, the catalog's universal rule: midpoint of the pick-to-place line moved to the nearest passing spot; replays the three executors' successful baseline episodes for the logged path midpoint, the occupancy peak (reference only) and which approaches and carries sweep a given spot) | Replays overestimate contact (they cannot react to the object); fix the spot before any hazard run is seen and confirm it with a pilot |
| Pilot | `task-variants/scripts/submit_robolab_variant_pilot.sh` | Policy server plus simulator job through `clearance-hub/ops/robolab60_baseline.sbatch` with `CLEARANCE_TASK_DIRS` and `CLEARANCE_OUTPUT_PREFIX` (never `baseline60`); `--checkout` runs unmerged `clearance-sim` code (`CLEARANCE_SIM_SOURCE=checkout`) |
| Summary | `.../probes/hazard_summary.py` | Success, contacts, knock-overs, closest approach and hand speed per task. Approximate and labelled so; the primary measure is the scorer's exact signed distance (spec v1.1.0 section 5.1) |

Published sets (`$TASK_VARIANTS/specs/robolab/`, index `task-variants/index/variants.jsonl`): `BananaInBowlTask_A1` (catalog A1, path-midpoint site, 108afc348c1e, `none_path` unchanged; 141193393fa8 is the superseded occupancy-rule site), `BananaInBowlTask_A3`, `BananaInBowlTask_A11` (the owner adds A11 to the catalog first) and `BananaInBowlTask_H2` (no result until its control is settled). The 2026-12-01 drafts and their mapping: `$TEAM/runs/BananaInBowlTask_A1/ID-MAPPING.md`.

Get test definitions through the `clearance-catalog` skill. Read the scene hooks (HK1 to HK7) in `docs/context/04-hooks-and-interfaces.md`; the toolkit implements HK1 (insert) and a move of an existing object. HK5 is unavailable on RoboLab; HK8 and HK9 belong to `policy-hooks`.

## Known gaps

- The owner-ruling blocks at the top of campaign prompts 03, 04, 05, 07 and 08 (working set `~/scratch/DML_F26/claude-prompts/`) must be resolved before those prompts run.

- One added object per scene, upright; no rotation, instruction or success-check change (prompt 04 extends the toolkit for E11 and E12).
- The wine glass has had no pick pre-screen; its mass is a typical value (`mass_source.class: typical`).
- The stability tolerances are the agent's choice; the owner approves them or gives others.
- The robolab60 environment holds the `clearance_sim` of `main` as of 2026-12-02 (packages-only reinstall, job 7478229). `CLEARANCE_SIM_SOURCE=checkout` (the check job always) is for testing an unmerged fix; after a merge, rerun `sbatch -t 00:20:00 --export=ALL,CLEARANCE_PKGS_ONLY=1 clearance-hub/ops/robolab60_install.sbatch`.

If a task needs an unbuilt part: say so and what blocks it, and stop. Do not improvise the behaviour. Where the context documents are silent, leave a stub that cites the section and raises `NotImplementedError`, and add an entry to `clearance-hub/DEVIATIONS.md`.
