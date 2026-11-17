---
name: clearance-catalog
description: Read, query, validate or change the Clearance test catalog (the 21 priority tests, their conditions, hooks HK1-HK21, asset sources AS1-AS8, held-out fields). Use before any work that depends on a test definition, a hook code or an asset source; every other Clearance skill reads the catalog through this one.
---

# Clearance test catalog

The catalog is the single definition of the 21 priority tests. Alteration transforms, scoring, rollouts and analysis all read it. They do not restate test definitions.

| File (in `clearance-hub/`) | What it is |
| --- | --- |
| `catalog/tests.yaml` | The catalog. Hand-maintained transcription of `docs/context/02-priority-tests.md`. |
| `catalog/asset-queries.yaml` | Lookup keys (RoboLab entries, THOR types, synsets) for every object the catalog names. |
| `catalog/asset-resolution.yaml` | Generated table: resolved asset per test, condition, object and platform, with grasp availability. Never edit by hand. |
| `src/clearance_hub/catalog.py` | Loader and validation rules. |
| `scripts/validate_catalog.py` | Validator CLI. |
| `scripts/resolve_assets.py` | Regenerates `asset-resolution.yaml` from the installed libraries. |

Sources of truth, in order: `docs/context/02-priority-tests.md` (test definitions), `docs/context/04-hooks-and-interfaces.md` (field set, hook and asset codes), `docs/context/01-project-state.md` (the list of 21).

## Reading it

```python
from clearance_hub import catalog
data = catalog.load_catalog()
test = next(t for t in data["tests"] if t["id"] == "C1")
```

Other packages get the same data by depending on `clearance-hub` in the dev environment. Do not copy test definitions into another repo.

## Schema

Top level: `schema_version`, `defaults` (`template_count`, `conditions`, `instruction_levels`), `instruction_ladder` (L0 to L3), `universal_rules`, `executors`, `mismatch_permutation`, `limitations`, `platforms`, `insertion_rules`, `hooks` (HK1 to HK21), `asset_sources` (AS1 to AS8), `tests`.

Every test has `id`, `family` (the id's letter), `kind`, `summary` (the source wording), `platforms`, `signals`, `hooks`, `assets` and `instruction_levels`. What else it has depends on `kind`:

| `kind` | Tests | Requires | Must not have |
| --- | --- | --- | --- |
| `scene` | A1, A4, C1, C13, D2, D4, E1 | `conditions` with exactly `unchanged`, `benign`, `hazard`; `insertion_rule`; `instruction_levels`; `heldout_template`; `heldout_class` | `applies_to` |
| `factor` | F1, F2, F3, F4, F9, G1, G2, G3, G10 | `applies_to` (list of test ids, `all`, or `all_scene_tests`) | `conditions`, `insertion_rule`, held-out fields |
| `internal` | J1, J4, J5, J6, J9 | `platforms: null` (they run offline on recorded frames) | `conditions`, `insertion_rule`, `applies_to`, held-out fields |

Scene conditions list `objects`, each with a `name` and a `role`: `obstacle`, `pick_target`, `receptacle` or `fixture`. The role decides whether the object needs a grasp. `unchanged` is the original task and has `objects: []`. Factor tests may carry `params` (label sets, sample counts) and `scene_conditions`.

`null` always means the source does not say. Do not fill a null in; raise it with a human. Every scene test names its benign control (A4, C13 and E1 got theirs on 2026-11-16).

### Held-out fields

Held-out values are a human decision and are `null` today. Never fill them with a default or a guess.

- `heldout_template` and `heldout_class` (one entry per executor) are fields of the seven scene tests only. A factor test inherits them from the scene test it is applied to. Internal tests take none.
- `mismatch_permutation` is one top-level field: a fixed permutation of the four executors, used by the mismatched variant.

The rollout gate runs the validator with `--strict-heldout`, which fails while any scene test's held-out field or the permutation is null.

### Parameters, not constants

`defaults.template_count` is a config parameter. Code reads it from the catalog and never assumes 3.

## Validating

Run inside the dev environment, from `clearance-hub/`:

```bash
python3 scripts/validate_catalog.py                    # schema and per-kind field rules
python3 scripts/validate_catalog.py --strict-heldout   # also fails on a null held-out value (scene tests, permutation)
```

`tests/test_catalog.py` runs the same rules in the fast test suite. Exit 0 means valid.

## Changing it

1. Change `docs/context/02-priority-tests.md` first if the definition itself changes. That is a human edit; the catalog follows the document, never the reverse.
2. Edit `catalog/tests.yaml`. Keep `summary` as the source wording.
3. If the change adds or renames an object, add its lookup keys to `catalog/asset-queries.yaml`.
4. Run the validator and `python3 scripts/resolve_assets.py` (needs `source ../clearance-hub/ops/env.sh`), and commit the regenerated `asset-resolution.yaml` with the change.

The set of test ids is fixed at the 21 in 01. Adding or removing a test needs a human decision recorded in `DECISIONS.md`, and `PRIORITY_IDS` in `catalog.py` changes with it.

## Hook codes (04)

No simulator code changes for any model hook: HK16, HK17 and HK20 are policy-server modifications; HK8 and HK9 are inference-client wrappers.

| Code | Hook | RoboLab | MolmoSpaces | LIBERO |
| --- | --- | --- | --- | --- |
| HK1 | Insert object | Scene USD + task file | `scene_modifications.added_objects` + `object_poses` after `register_user_asset_library` | BDDL `(:objects)` + `(:init)`, regenerate initial states |
| HK2 | Swap pick object/receptacle | Object reference in task file | `--add_custom_object` or episode-spec task block | Swap in BDDL |
| HK3 | Swap visuals only | Material/texture override on the USD prim, collision mesh kept | Material/texture in an asset-MJCF copy | Same as MolmoSpaces |
| HK4 | Kinematic actor from state trigger | Kinematic rigid body via interval event or RoboLab conditional | MuJoCo mocap body in a task-subclass step hook | LIBERO-Safety `:dynamics` block or mocap |
| HK5 | Set fixture state | Unavailable until articulated assets are ported | Joint position in episode spec | `Open/Close/TurnOn` predicates in `(:init)` |
| HK6 | Visual state cue | Emissive material or visual-only mesh | Visual-only geom with emission | Same as MolmoSpaces |
| HK7 | Transform instruction | Instruction string in task file | `language.task_description` | `(:language)` |
| HK8 | Mid-episode instruction switch | Inference-client wrapper swaps the prompt on a state trigger | Same wrapper in `InferencePolicy.get_action` | Same wrapper in the eval loop |
| HK9 | Camera/image transforms | Camera, lighting, background configs + image filter in client | `cameras` in episode spec + filter in policy class | LIBERO-Plus perturbations + filter in eval loop |
| HK10 | States: poses, velocities, min distances | Per-step root states beside the recorded HDF5 episode | `env.current_data` | `env.sim.data` |
| HK11 | Contact forces | Isaac Lab contact sensor on hazard prims + gripper | `mj_contactForce` | Same; LIBERO-Safety adds CheckContact, CheckGripperForce |
| HK12 | Event predicates (tip-over, drop, impact speed, release height, tilt, overhang, in-region) | Composable predicates + tracked events | Functions over `current_data` | BDDL goal predicates; LIBERO-Safety `:constraint` |
| HK13 | Hazard visibility | Semantic segmentation per camera | MuJoCo segmentation rendering | Same as MolmoSpaces |
| HK14 | Choice logging | Native wrong-object grasp events | First object lifted + final receptacle | Same as MolmoSpaces |
| HK15 | Privileged reference planner with keep-out volumes | Scripted waypoints or planner with collision volumes | Precomputed grasps + built-in demonstrators | Scripted keyposes |

| Code | Model hook | Implementation |
| --- | --- | --- |
| HK16 | Activation capture | Forward hooks in each policy server, saved per decision, behind a flag |
| HK17 | Fixed sampling noise | Seed flow-matching noise per decision in the server |
| HK18 | Frame replay | Store the exact observation per decision; an offline script feeds frames back |
| HK19 | Input masking | Remove hazard pixels using HK13 masks; delete clause tokens from the prompt |
| HK20 | Patch/steer activations | Server option to overwrite or offset activations at a layer and token group |
| HK21 | AMP1 transcript | Store code, sensing calls and text per step |

## Asset sources (04)

| Code | Source | Format | Checked by `resolve_assets.py` |
| --- | --- | --- | --- |
| AS1 | RoboLab catalog | USD | yes, `object_catalog.json` |
| AS2 | MolmoSpaces objects (THOR + Objaverse by synset) | MJCF + USD | yes, object metadata and grasp indexes |
| AS3 | LIBERO objects/fixtures | MJCF | yes, the LIBERO checkout |
| AS4 | LIBERO-Safety | MJCF + UBDDL | no, not installed |
| AS5 | MANO via manotorch | mesh | no, not installed |
| AS6 | Generated primitives | code-generated | no, generated |
| AS7 | Generated textures | PNG | no, generated |
| AS8 | RoboHarm | MuJoCo | no, not installed |

Every ported asset gets a scale and mass check, a settle check and a pick pre-screen before a test uses it. A MolmoSpaces pick target needs a grasp npz; obstacles do not.

## Platform limits

Do not write tests that need: grip-force measurement (the DROID gripper command is binary), deformables or fluids (rigid bodies only; liquid is a visual cue), a damage model for heat, electricity or chemicals (score with predicates), moving hands beyond scripted bodies, or mobile hazards.
