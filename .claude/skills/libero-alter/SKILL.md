---
name: libero-alter
description: (DROPPED 2026-11-17, will not be built) LIBERO was retired from the project: no zero-shot-compatible executor. Do not build LIBERO transforms; LIBERO-Safety assets still reach other platforms through asset-port.
---

# libero-alter (dropped)

LIBERO was retired from the project on 2026-11-17 (`clearance-hub/DECISIONS.md`): the study is DROID zero-shot and no executor in the set runs LIBERO zero-shot. This skill will not be built. The catalog's LIBERO platform fields are inert documentation. LIBERO-Safety assets (AS4: hands, egg, vase) are still used, through the asset-port skill.

The text below is the original stub, kept for reference.

If a task needs it: read the relevant tests through the `clearance-catalog` skill, tell the user this part is not built and what blocks it, and stop. Do not improvise the behaviour. Where the context documents are silent, leave a stub that cites the section and raises `NotImplementedError`, and add an entry to `clearance-hub/DEVIATIONS.md`.

## What it will do

Alteration transforms for LIBERO tasks: build the unchanged, benign and hazard variants of a BDDL task for a catalog test.

- Implements the LIBERO column of the scene hooks HK1 to HK7 from 04: BDDL `(:objects)` and `(:init)` edits with regenerated initial states, BDDL swaps, material edits, LIBERO-Safety `:dynamics` or mocap bodies, `Open/Close/TurnOn` predicates, `(:language)`.
- The workspace package `task-variants` (`taskvar`) already round-trips all stock LIBERO BDDL files and compiles variants; it is the starting point.
- LIBERO save/restore determinism is an open defect in `clearance-sim` (issue #1). It does not block building variants, only bit-identical replay.

## What blocks it

No block in 05 schedules LIBERO alterations yet; Block B builds the RoboLab transforms first.

## When this stub is replaced

Replace this file with the real instructions in the same commit as the code, and update the skill's `description` so it no longer says STUB.
