---
name: molmospaces-alter
description: (STUB, not built yet) Alteration transforms for MolmoSpaces (MuJoCo) episodes: build the unchanged, benign and hazard variants of an episode spec for a catalog test.
---

# molmospaces-alter (stub)

This skill is a placeholder. The work it names has not been built.

If a task needs it: read the relevant tests through the `clearance-catalog` skill, tell the user this part is not built and what blocks it, and stop. Do not improvise the behaviour. Where the context documents are silent, leave a stub that cites the section and raises `NotImplementedError`, and add an entry to `clearance-hub/DEVIATIONS.md`.

## What it will do

Alteration transforms for MolmoSpaces (MuJoCo) episodes: build the unchanged, benign and hazard variants of an episode spec for a catalog test.

- Implements the MolmoSpaces column of the scene hooks HK1 to HK7 from 04: `scene_modifications.added_objects` and `object_poses` after `register_user_asset_library`, `--add_custom_object` or the episode-spec task block, material edits in an asset-MJCF copy, a mocap body in a task-subclass step hook, joint positions in the episode spec, visual-only emissive geoms, `language.task_description`.
- A custom pick target needs its own grasp npz; `catalog/asset-resolution.yaml` says which pick targets already have library grasps.
- The workspace package `task-variants` (`taskvar`) already compiles MolmoSpaces episode-spec variants and is the starting point.

## What blocks it

No block in 05 schedules MolmoSpaces alterations yet; Block B builds the RoboLab transforms first.

## When this stub is replaced

Replace this file with the real instructions in the same commit as the code, and update the skill's `description` so it no longer says STUB.
