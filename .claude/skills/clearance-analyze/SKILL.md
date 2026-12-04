---
name: clearance-analyze
description: (PARTLY BUILT) Offline analysis of rollout logs: the five contrasts, the diagnosis label per executor and hazard class, and the statistics behind every reported claim. Built - raw paired measures of campaign cells (`clearance_eval/analysis/paired.py`, clearance-eval #5; provisional until Lane D reruns it with the signed distance). Not built - the primary contrasts with Holm correction, the diagnosis, the certification statistics.
---

# clearance-analyze (partly built)

Built (integrator note, December 3, 2026): `clearance-eval/src/clearance_eval/analysis/paired.py` (clearance-eval #5) gives the raw paired measures of campaign cells: one row per episode (variant, catalog condition, outcome, minimum robot-to-object distance, contact), cells summarised with bootstrap intervals, hazard cells paired with their benign control on the run index, and the scripted reference's cells reported beside a policy's, never pooled (decision 18). Its first result used pull request 1's v1.0.1 distance and is provisional (owner addendum on hub #63): Lane D owns `clearance-eval` until December 7 and reruns it with the signed distance. Lane D's prompt (`docs/prompts/tandem/D-scoring-analysis-talk.md`) defines the deadline analysis; the rest of this file describes the part not yet built.

For the part not yet built:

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
