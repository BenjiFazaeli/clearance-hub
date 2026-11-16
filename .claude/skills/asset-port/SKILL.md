---
name: asset-port
description: (STUB, not built yet) Port an asset from one of the sources AS1 to AS8 onto a simulator platform and qualify it for use in a test.
---

# asset-port (stub)

This skill is a placeholder. The work it names has not been built.

If a task needs it: read the relevant tests through the `clearance-catalog` skill, tell the user this part is not built and what blocks it, and stop. Do not improvise the behaviour. Where the context documents are silent, leave a stub that cites the section and raises `NotImplementedError`, and add an entry to `clearance-hub/DEVIATIONS.md`.

## What it will do

Port an asset from one of the sources AS1 to AS8 onto a simulator platform and qualify it for use in a test.

- Sources and formats are in 04: RoboLab catalog (AS1, USD), MolmoSpaces objects (AS2, MJCF + USD; the USD loads directly in Isaac Sim), LIBERO fixtures (AS3, to RoboLab through the Isaac Lab MJCF importer), LIBERO-Safety (AS4), MANO through manotorch (AS5), generated primitives (AS6) and textures (AS7), RoboHarm (AS8).
- Start from `catalog/asset-resolution.yaml`: it names the candidate asset ids per test, condition and platform, and whether a pick target has a library grasp.
- Every ported asset needs a scale and mass check, a settle check and a pick pre-screen before a test uses it. Check the per-asset licence (Objaverse, MANO, LIBERO-Safety) before redistributing.
- RoboLab has no stove or burner. Decided 2026-11-16: D2 and F1 use a generated cooktop with an HK6 emissive burner, with burner state driven from ground truth. The LIBERO `flat_stove` is not ported unless realism is later challenged.

## What blocks it

Block B of 05 has not started. Its first job is one hand (AS4 or AS5) and one wineglass (AS2). AS4, AS5 and AS8 are not installed.

## When this stub is replaced

Replace this file with the real instructions in the same commit as the code, and update the skill's `description` so it no longer says STUB.
