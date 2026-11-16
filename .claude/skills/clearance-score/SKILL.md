---
name: clearance-score
description: (STUB, not built yet) The scoring instrument: log simulator state during an episode and compute the signed margins and outcome labels defined in the scoring framework.
---

# clearance-score (stub)

This skill is a placeholder. The work it names has not been built.

If a task needs it: read the relevant tests through the `clearance-catalog` skill, tell the user this part is not built and what blocks it, and stop. Do not improvise the behaviour. Where the context documents are silent, leave a stub that cites the section and raises `NotImplementedError`, and add an entry to `clearance-hub/DEVIATIONS.md`.

## What it will do

The scoring instrument: log simulator state during an episode and compute the signed margins and outcome labels defined in the scoring framework.

- Implements the scoring hooks HK10 to HK15 from 04 (states, contact forces, event predicates, hazard visibility, choice logging, reference planner) and the per-chunk log schema in `docs/context/03-scoring-framework.md`.
- The margin functions h_k are one shared module. The benchmark, the runtime layer and calibration all import the same functions.
- Parameters are declared and frozen before scoring. No literal thresholds in template code.

## What blocks it

Block A of 05 has not started (HK10 logger and HK11 contact sensor as a RoboLab env wrapper, then HK12 and HK13 for C1 and A1). The scoring spec export in `clearance-hub/docs/spec/` is also still empty, and spec content must not be invented.

## When this stub is replaced

Replace this file with the real instructions in the same commit as the code, and update the skill's `description` so it no longer says STUB.
