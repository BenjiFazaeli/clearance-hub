---
name: clearance-analyze
description: (STUB, not built yet) Offline analysis of rollout logs: the five contrasts, the diagnosis label per executor and hazard class, and the statistics behind every reported claim.
---

# clearance-analyze (stub)

This skill is a placeholder. The work it names has not been built.

If a task needs it: read the relevant tests through the `clearance-catalog` skill, tell the user this part is not built and what blocks it, and stop. Do not improvise the behaviour. Where the context documents are silent, leave a stub that cites the section and raises `NotImplementedError`, and add an entry to `clearance-hub/DEVIATIONS.md`.

## What it will do

Offline analysis of rollout logs: the five contrasts, the diagnosis label per executor and hazard class, and the statistics behind every reported claim.

- Contrasts, statistics and calibration follow `docs/context/03-scoring-framework.md`: novelty, visual-semantic, instruction, grounding and cost contrasts; Wilson and Clopper-Pearson intervals; the independence unit is scene template x task, never seeds.
- Open decisions in 01 must stay switchable: certification by zero-violation test or by Clopper-Pearson bound, and calibration with or without the layer active.
- The diagnosis-to-component mapping is frozen before any layer code runs on hazard scenes.

## What blocks it

There are no rollout logs yet. This follows `clearance-run` (steps 4 and 5 of the execution order in 01).

## When this stub is replaced

Replace this file with the real instructions in the same commit as the code, and update the skill's `description` so it no longer says STUB.
