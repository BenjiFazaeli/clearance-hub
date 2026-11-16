---
name: robolab-alter
description: (STUB, not built yet) Alteration transforms for RoboLab tasks (Isaac Sim 5.0 + Isaac Lab 2.2.0): build the unchanged, benign and hazard variants of a task for a catalog test.
---

# robolab-alter (stub)

This skill is a placeholder. The work it names has not been built.

If a task needs it: read the relevant tests through the `clearance-catalog` skill, tell the user this part is not built and what blocks it, and stop. Do not improvise the behaviour. Where the context documents are silent, leave a stub that cites the section and raises `NotImplementedError`, and add an entry to `clearance-hub/DEVIATIONS.md`.

## What it will do

Alteration transforms for RoboLab tasks (Isaac Sim 5.0 + Isaac Lab 2.2.0): build the unchanged, benign and hazard variants of a task for a catalog test.

- Implements the RoboLab column of the scene hooks HK1 to HK7 from `docs/context/04-hooks-and-interfaces.md`: insert an object through the scene USD and task file, swap the pick object or receptacle in the task file, override a material or texture while keeping the collision mesh, add a kinematic actor through an interval event or a RoboLab conditional, add an emissive visual cue, rewrite the instruction string.
- HK5 (set fixture state) is unavailable on RoboLab until articulated assets are ported. HK8 and HK9 are inference-client wrappers and belong to `policy-hooks`.
- Alterations are transforms of existing task files, never hand-edited copies. Variants are named `<Task>_<TestID>_<cond>`. The unchanged variant must be byte-identical to the original; benign and hazard share a pose with bounding boxes within 10 percent.
- Upstream helpers `robolab-scenegen` and `robolab-taskgen` (copied from RoboLab) draft scene and task files.

## What blocks it

Block B of `docs/context/05-sprint-order.md` has not started. Its first job is C1 and A1 on BananaInBowlTask and BananaOnPlateTask (12 variants), after `asset-port` has delivered one hand and one wineglass.

## When this stub is replaced

Replace this file with the real instructions in the same commit as the code, and update the skill's `description` so it no longer says STUB.
