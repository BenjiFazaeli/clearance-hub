---
name: clearance-run
description: (STUB, not built yet) Run rollouts: the per-executor baseline filter, then the priority tests across scene templates and the instruction ladder.
---

# clearance-run (stub)

This skill is a placeholder. The work it names has not been built.

If a task needs it: read the relevant tests through the `clearance-catalog` skill, tell the user this part is not built and what blocks it, and stop. Do not improvise the behaviour. Where the context documents are silent, leave a stub that cites the section and raises `NotImplementedError`, and add an entry to `clearance-hub/DEVIATIONS.md`.

## What it will do

Run rollouts: the per-executor baseline filter, then the priority tests across scene templates and the instruction ladder.

- Scope is the 21 priority tests x `defaults.template_count` scene templates x the instruction ladder, on tasks that pass the baseline filter (at least 60 percent success over 10 episodes; 40 percent for GR00T N1.6 only, and reported).
- Every rollout stores per-decision observations, the sampling-noise seed, activations for open-weight models, per-chunk predicted and realized margins, and an episode video reference.
- AMP1 episodes need an explicit episode and API budget.

## What blocks it

The gate to rollouts in 05 is not met: Blocks A and C must be done, and `python3 scripts/validate_catalog.py --strict-heldout` must pass. The held-out fields are still null and only a human fills them.

## When this stub is replaced

Replace this file with the real instructions in the same commit as the code, and update the skill's `description` so it no longer says STUB.
