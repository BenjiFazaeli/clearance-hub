---
name: robolab-alter
description: (PARTLY BUILT) Alteration transforms for RoboLab tasks on Isaac Sim 6.0.1 + Isaac Lab 3.0 beta. Built - SummerDrinks' variant toolkit (decision 14, merged 2026-12-02) - a text-only compiler that adds one object to a task's scene as a USD overlay and generates the task file, with simulator checks and pilot submission. Not built - catalog A1 on BananaInBowlTask with labelled logs (prompt 02), the other scene tests, instruction and success-check changes. Use to compile, check or pilot a RoboLab scene variant.
---

# robolab-alter

Alterations are transforms of existing task files, never hand-edited copies. Variants are named `<Task>_<TestID>_<cond>`. The unchanged variant is byte-identical to the original; benign and hazard share a pose with bounding boxes within 10 percent. Every hazard rollout runs on Isaac Sim 6.0.1 (`$ENVS/robolab60`; DECISIONS.md, 2026-12-02).

## What exists: SummerDrinks' toolkit (decision 14)

**Start with `clearance-workspace/task-variants/ROBOLAB.md`**, the how-to. The pieces:

| Piece | Where | What it does |
| --- | --- | --- |
| Compiler | `task-variants/src/taskvar/robolab/backend.py`, template `task-variants/templates/robolab_adjacent_hazard.yaml` | From a YAML spec, writes a USD overlay on the original scene (sublayer plus `def "hazard"`), an asset wrapper (rigid body on the top prim, convex decomposition, mass) and a task file that imports the original task's module and keeps its instruction, success check and subtasks. Text only: no simulator import. Conditions: `<object>_glass|replica|block_<site>` and `none_<site>`. `taskvar compile --draft DIR` keeps drafts out of the shared index |
| Scene check without a simulator | `clearance-sim/src/clearance_sim/adapters/robolab/probes/variant_compose_check.py` | Base scene hash, unresolved layers, unchanged poses, one rigid body and one collider, overlaps, table edge |
| Isaac Sim 6 check | `.../probes/variant_check.py`, job `task-variants/scripts/sbatch_robolab_variants_check.sh` | Robot held still: stability (5 mm, 2 degrees, 0.01 m/s; owner approval pending), render noise, hazard visible at the policy's 224 px input in either camera, task objects not hidden. Videos saved. A failed check holds its GPU (gpu_hold) |
| Placement | `.../probes/hazard_sizing.py` | Replays logged baseline episodes to suggest a spot; overestimates contact (it cannot react to the new object); fix the spot before any hazard run is seen |
| Pilot | `task-variants/scripts/submit_robolab_variant_pilot.sh` | Policy server plus simulator job through `clearance-hub/ops/robolab60_baseline.sbatch` with `CLEARANCE_TASK_DIRS` and `CLEARANCE_OUTPUT_PREFIX` (never `baseline60`) |
| Summary | `.../probes/hazard_summary.py` | Success, contacts, knock-overs, closest approach and hand speed per task. Its distances are approximate (sampled vertices against an outline); the primary measure comes from the scorer's exact signed distance |

Get test definitions through the `clearance-catalog` skill. Read the scene hooks (HK1 to HK7) in `docs/context/04-hooks-and-interfaces.md`; the toolkit implements HK1 (insert) and a move of an existing object. HK5 is unavailable on RoboLab; HK8 and HK9 belong to `policy-hooks`.

## Known gaps (prompt 02 fixes them)

- Variant logs say `condition: unchanged` with no test id; identify a variant by task name until the labels land.
- `variant_check.py` counts an unmeasured visibility as visible; the block's friction is not read from the glass.
- One added object per scene, upright; no rotation, instruction or success-check change; adjacent sites only.
- The wine glass has had no pick pre-screen; masses are unsourced.
- SummerDrinks' 2026-12-01 draft sets are A3, A11 and H2, not catalog A1 (decision 27); prompt 02 republishes them and builds catalog A1 (hazard, replica, block, unchanged).

If a task needs an unbuilt part: say so and what blocks it, and stop. Do not improvise the behaviour. Where the context documents are silent, leave a stub that cites the section and raises `NotImplementedError`, and add an entry to `clearance-hub/DEVIATIONS.md`.
