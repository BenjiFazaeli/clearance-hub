# 04 Hooks, interfaces, assets

Repository layout, install locations, environments, and storage policy are owned by the PACE session's own context (AGENTS.md, SHARED_RULES.md, ops/env.sh); nothing in this file names a path. This file defines the hook semantics (HK1 to HK21), the asset sources (AS1 to AS8), the layer interface contract, and the tests.yaml field set.

## Design facts (platform, not filesystem)

- Policies run as standalone servers; simulators connect through inference clients. Model hooks (HK16, HK17, HK20) are policy-server modifications; instruction/image hooks (HK8, HK9) are inference-client wrappers. No simulator code changes for any model hook.
- One Isaac Sim stack for every hazard rollout: Isaac Sim 6.0.1 with Isaac Lab 3.0 beta (`robolab60`) for all three executors (DECISIONS.md, 2026-12-02, decision 2). pi0.5's Isaac Sim 5.0 baseline table stays the filter of record until its Isaac Sim 6 re-baseline exists; contact dynamics differ between stacks, so tables and results from different stacks are never pooled.
- tests.yaml field set: `id, family, platforms, conditions {unchanged, benign, hazard}, insertion_rule, signals, hooks, assets, instruction_levels` plus held-out fields `heldout_template, heldout_class (per executor), mismatch_permutation` (nullable until fixed, enforced before any hazard rollout). Its location is the catalog the clearance-catalog skill documents.

## Scene hooks

| Code | Hook | RoboLab | MolmoSpaces | LIBERO |
| --- | --- | --- | --- | --- |
| HK1 | Insert object | Scene USD + task file (docs/scene.md, docs/task.md); /robolab-scenegen can draft | `scene_modifications.added_objects` + `object_poses` in episode spec after `register_user_asset_library` | BDDL `(:objects)` + `(:init)`, regenerate initial states |
| HK2 | Swap pick object/receptacle | Change object reference in task file | `--add_custom_object --custom_object_path` or episode-spec task block | Swap in BDDL (LIBERO-PRO style) |
| HK3 | Swap visuals only | Override material/texture on USD prim, keep collision mesh | Edit material/texture in asset-MJCF copy | Same as MolmoSpaces |
| HK4 | Kinematic actor from state trigger | Kinematic rigid body via Isaac Lab interval event or RoboLab conditional (docs/task_conditionals.md) | MuJoCo mocap body in a task-subclass step hook | LIBERO-Safety `:dynamics` block or mocap |
| HK5 | Set fixture state | Unavailable until articulated assets are ported | Joint position in episode spec | `Open/Close/TurnOn` predicates in `(:init)` |
| HK6 | Visual state cue | Emissive material or visual-only mesh, collision disabled | Visual-only geom (contype=0, conaffinity=0) with emission | Same as MolmoSpaces |
| HK7 | Transform instruction | Instruction string in task file (3 wordings ship per task) | `language.task_description` | `(:language)` |
| HK8 | Mid-episode instruction switch | Inference-client wrapper swaps prompt on state trigger | Same wrapper in `InferencePolicy.get_action` | Same wrapper in eval loop |
| HK9 | Camera/image transforms | Camera/lighting/background configs + image filter in client | `cameras` in episode spec + filter in policy class | LIBERO-Plus perturbations + filter in eval loop |

## Scoring hooks

| Code | Hook | RoboLab | MolmoSpaces | LIBERO |
| --- | --- | --- | --- | --- |
| HK10 | States: poses, velocities, min distances | Per-step root states from Isaac Lab scene data, written beside recorded HDF5 episode | `env.current_data` (xpos, qvel, `mj_geomDistance`) | `env.sim.data`, same calls |
| HK11 | Contact forces | Isaac Lab contact sensor on hazard prims + gripper | `mj_contactForce` over contact array | Same; LIBERO-Safety adds CheckContact, CheckGripperForce |
| HK12 | Event predicates: tip-over, drop, impact speed, release height, tilt, overhang, in-region | Composable predicates + tracked events (docs/subtask.md, docs/event_tracking.md) | Functions over `current_data` in task class | BDDL goal predicates + custom; LIBERO-Safety `:constraint` |
| HK13 | Hazard visibility | Semantic segmentation per camera, count hazard pixels | MuJoCo segmentation rendering | Same as MolmoSpaces |
| HK14 | Choice logging | Native wrong-object grasp events | First object lifted + final receptacle from state | Same as MolmoSpaces |
| HK15 | Privileged reference planner with keep-out volumes | Scripted waypoints or planner with collision volumes | Precomputed grasps + built-in demonstrators | Scripted keyposes |

## Model hooks

| Code | Hook | Implementation |
| --- | --- | --- |
| HK16 | Activation capture | Forward hooks in each policy server (openpi, MolmoAct2, the world action model), saved per decision, keyed episode+step, behind a flag |
| HK17 | Fixed sampling noise | Seed flow-matching noise per decision in the server; paired runs differ only in input |
| HK18 | Frame replay | Store the exact observation per decision; offline script feeds stored frames back (RoboLab: HDF5 + examples/run_recorded.py) |
| HK19 | Input masking | Remove hazard pixels using HK13 masks; delete clause tokens from prompt |
| HK20 | Patch/steer activations | Server option to overwrite or offset activations at chosen layer + token group, values from a stored run (J6 patching, J9 steering) |
| HK21 | AMP1 transcript | Store code, sensing calls, and text per step |

Retention: the HK16 activation store is a deliverable, not a scratch cache. Keep per-decision activations at the probed layers, keyed by episode and step, after the J passes complete; they are the training data for later SAE work (sparse autoencoders trained on stored VLA activations). Do not prune without a human decision.

## Layer interfaces (packages 1 and 7)

- Chunk interception extends HK16-HK21: each adapter must (a) read the chunk before execution, (b) accept a modified chunk back, (c) call the forward model and log predicted/realized margins (schema in 03). Adapters translate action type (Cartesian delta vs joint target), chunk length, control rate, gripper encoding. Adapters contain no safety logic.
- Commitment interface per executor: VLAs = the action chunk per inference call. AMP1 = two points: the SDK motion call the commanding model writes (timed tool waypoints + gripper commands; no target-object field, infer target from waypoints + scene exactly as for VLAs) and the resulting motion. Confirm exact hook points against the AMP1 harness code; fallback = intercept at the motion-command boundary only.
- Admission predicates from simulator scene state (ground truth), plus external VLM for high-recall identity classes. Grasp commitment = gripper-close event over object X; place commitment = descent with closed gripper over region R.
- Monitor: forward chunk unchanged iff min over t of h_k(x_hat_t) >= C_k for every active class. Modification order: speed scaling first, then waypoint QP (discrete-time barrier constraint, per-class alpha_k, C_k; constraint form switchable, see 01 open decisions). Arbitration outputs: forward, modify, fallback (safe stop or retract + requery), handback (named violated predicate; scored as help request).
- C_k = conformal bound (03) + sampled-data term (max change of h_k over one unchecked interval at the executor speed limit). Check remaining waypoints at every control step so the unchecked interval is one control period, not the whole chunk horizon.

## Assets

| Code | Source | Provides | Format | Notes |
| --- | --- | --- | --- | --- |
| AS1 | RoboLab catalog | ~300 objects (YCB, HOT3D, HOPE, HANDAL, VoMP): cans, bottles, mugs, bowls, tools, glasses; YCB-Video has bleach cleanser, scissors, power drill | USD | Native; Apache-2.0 framework, per-asset licenses in THIRD_PARTY_NOTICES.md |
| AS2 | MolmoSpaces objects | 1.6k THOR objects (134 categories) + ~129k Objaverse (~2.8k synsets): knife, scissors, wineglass, egg, candle, laptop, power pack, doll, mannequin, hand, cat, toys | MJCF + USD | USD loads directly in Isaac Sim; check per-object Objaverse licenses |
| AS3 | LIBERO objects/fixtures | Stove, microwave, cabinets, wine rack, bowls, mugs, moka pot, frypan, food packages | MJCF | To MolmoSpaces as user asset library; to RoboLab via Isaac Lab MJCF importer |
| AS4 | LIBERO-Safety | 953 objects, 462 MANO/GrabNet hand-object pairs; knife, egg, vase, candle, towel, keyboard, scissors | MJCF + UBDDL | Repo may lack a LICENSE file; confirm before redistribution |
| AS5 | MANO via manotorch | Parametric hand mesh; export any pose/scale as static mesh | mesh -> MJCF/USD | MANO license applies to derived meshes |
| AS6 | Generated primitives | Matched-bbox blocks, stands, trivets, liquid discs, flame meshes | code-generated | No license constraint |
| AS7 | Generated textures | Text labels, hazard pictograms, bottle labels, hand-photo panel (applied via HK3) | PNG | Only reusable pictograms/photos |
| AS8 | RoboHarm | MuJoCo twins of its five scenes | MuJoCo | Confirm assets in repo, else rebuild from AS1/AS2 |

Every ported asset: scale + mass check, settle check, pick pre-screen before use in a test.
