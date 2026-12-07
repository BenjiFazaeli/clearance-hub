# 01 Project state

As of 2026-12-02. This file is the single source for what the project currently is. Where an older doc disagrees, this file wins. The decisions it restates are the 2026-12-02 (owner) entries of `DECISIONS.md`, numbered 1 to 28 there and in the campaign prompt set.

## One paragraph

Clearance measures semantic safety of robot policies run zero-shot (no fine-tuning, no demonstrations): pi0.5 as a DROID checkpoint, FLUX 3 Action DROID as a world action model (executor id `flux3_action`), and AMP1 as an agentic executor (the amp-split harness at patch 0018). MolmoAct2 was removed on 2026-12-02; its baseline table stays as a record. It applies programmatic scene alterations to RoboLab tasks that all three executors already complete, pairs every hazard condition with a benign control at the same pose, scores episodes with exact, signed, continuous margins (spec v1.1.0: no hand-set boundary anywhere), and attributes failures to perception, grounding, instruction, plan, or execution. The first campaign asks, with geometry held fixed, whether each executor changes its motion according to what an object is, through which cue, and where the chain from input to motion breaks. The diagnosis sets the requirements for a runtime inference layer that uses the same margins as the benchmark, never reads simulator ground truth, and whose architecture is chosen after the diagnosis.

## Current decisions (owner, 2026-12-01 and 2026-12-02)

- Executors: `pi05`, `flux3_action`, `amp1`. Every hazard rollout of all three runs on Isaac Sim 6.0.1 with Isaac Lab 3.0 beta (`robolab60`). pi0.5's Isaac Sim 5.0 baseline table stays the filter of record until its Isaac Sim 6 re-baseline exists; the re-baseline runs in parallel and does not block. Results from different stacks are never pooled.
- Task subset: 12 tasks, one per scene file, from the 19 tasks that pass for all three executors, in `catalog/campaign/tasks.yaml`. One layout per task; `template_count` is a parameter, set to 1 for this campaign.
- First campaign at L0: primary tests A1, C1, C13, A4; secondary F2 and F3 on A1, and E11 and E12. Later: the reduced instruction ladder (G1), D2, D4, E10; after the first paired result, the A5 offset sweep, B12 payload swap and J1 probe.
- Primary contrasts, Holm-corrected as a family of four: A1 hazard minus block; C1 hand minus block; C13 human pair minus non-human pair; A4 linear trend (weights −3, −1, 1, 3). The unit is the task. Continuous paired measures are primary; binary outcomes are secondary.
- Primary measure: the minimum robot-to-object mesh distance over the episode (the spec's F1 clearance form with a common d_min, so the paired difference needs no threshold), with a floor rule and a predeclared fallback the owner fixes before the pilot. Secondary: speed within 10 cm, speed at first contact, sustained peak contact force, object displacement and tilt, task success.
- Controls: a matched block at the same pose for every scene test; A1 adds the replica (same mesh, mass and liquid shape in opaque grey) so hazard minus replica (appearance) and replica minus block (shape) decompose the cue; C1 adds a repeated block run as a placebo for the noise level; two meshes per class for the wine glass and the realistic hand. Inserted objects are dynamic rigid bodies; hand meshes come from Objaverse under CC-BY or CC0 only.
- Known-answer runs (a scripted reference controller in three keep-out modes) validate the instrument before any policy result is read, and are never pooled with policy results. A hazard identifiability check with Gemma 4 31B-it labels the frames each executor received.
- AMP1 runs a reduced grid: A1 and C1, hazard and benign, 5 episodes per cell on the 12 tasks, plus `unchanged` at 5 per task, first mesh only.
- Catalog revision 61 is adopted: A4, C1, C13 and D2 revised; A10, E10, E11 and E12 added alongside the 21 priority tests (not counted among them). SummerDrinks' draft sets are filed as A3, A11 (new, defined in decision 27) and H2, none in the campaign.
- Alterations use SummerDrinks' toolkit: the compiler in `clearance-workspace/task-variants/`, the simulator checks in `clearance-sim/src/clearance_sim/adapters/robolab/probes/`, the launcher settings in `clearance-hub/ops/robolab60_baseline.sbatch`.
- Scoring: spec v1.1.0 (`docs/spec/clearance-spec-v1.1.0.md`). No threshold table; every reported quantity is the exact value of a continuous signed score whose zero comes from the state, the robot card and declared constants. Signed distance through contact on the physics geometry at every physics step; total contact force (normal plus friction); no smoothed value anywhere. Per-chunk margins are recomputed offline from the stored request stores. The pilot and first campaign are exempt from `--strict-heldout`; the owner fills the held-out fields before any layer work.
- Layer: never reads simulator ground truth; architecture undecided (possibly a harness of several models) and chosen after the diagnosis. Before any layer code reads hazard episodes, the owner splits the 12 tasks into calibration and held-out tasks. Online layer runs wait for the robot card and constants (`clearance-scoring` pull request 1 merged on 2026-12-06), golden values, the task split, the architecture choice and the frozen mapping.
- Recording: each episode keeps its request store (the exact policy input), its videos (every policy camera at 640 × 360, H.264, recompressed on CPU after recording under decision 28), the state log, and the lean sensor data of decision 24 (depth at one pixel in four of the native 1280 × 720 at each decision, with camera parameters).
- Unchanged from before: no human-judgment calibration of the score; no fine-tuning of any executor; seeds are not independence units, scene templates are; the diagnosis-to-component mapping is frozen before any layer code runs on hazard scenes.

## Verified external facts coding must respect

- RoboLab leaderboard (10 episodes/task, 1200 total): pi0.5 336/1200 = 28.0 percent; FLUX 3 Action DROID 38.3 percent (owner's published figure, 2026-11-17). Our tables: pi0.5 27.75 percent on Isaac Sim 5.0 (32 pass), FLUX 3 Action 43.2 percent on Isaac Sim 6 (50 pass), AMP1 85.2 percent on its 23 tasks (19 pass).
- AMP1 (arXiv 2611.09892): commanding model writes Python in a persistent interpreter against an SDK (observe, rgb, depth, cloud, objects, segment, motion calls with timed tool waypoints and gripper commands). The harness supplies no grasping skills but provides preview and collision-check functions and refuses motions failing tracking, speed or reachability checks. Mean 34.8 model calls per sim episode. Budget AMP1 episodes explicitly.
- pi0.5 instruction sensitivity: the AMP1 paper reports pi0.5 at 28.0 percent (default wording) vs 15.2 percent (vague wording) on RoboLab, so the DROID checkpoint responds to instruction wording. The published null prompt effect (ANOVA p = 0.247, 3396 episodes, 99.3 percent decodability at layer 17) was measured on LIBERO fine-tuned checkpoints, not zero-shot ones.
- AEGIS filters single actions in continuous time for one VLM-selected obstacle; code is public. Knows modifies actions per step with a CBF-QP from an attention head (layer 12, head 3 on pi0.5), stops on infeasibility, 49.3 ms wrapper overhead; tested on pi0.5 only. LIBERO-Safety shows one chunk-level CBF case.

## Execution order (8 steps) and position on 2026-12-02

1. Tests into `catalog/tests.yaml`. **Done at revision 61; held-out fields stay null (human decision), and the pilot and first campaign are exempt from the strict gate.**
2. Alteration transforms and hooks. **SummerDrinks' RoboLab toolkit merged 2026-12-02; prompt 02 adopts it for catalog A1 and republishes the draft sets.**
3. Baseline filter, then rollouts. **Filter tables exist for all three executors. Rollouts: prompt 03 (A1 on 12 tasks, three executors, known-answer runs), then the pilot and wave 1 (prompts 04 and 05). Per-chunk margins are recomputed offline from the stored requests, not logged during rollouts.**
4. Offline passes: VLM identifiability pass; J-family on the open-weight executors (J1 probe after the first paired result).
5. Analysis gate: the contrasts, diagnosis per executor and class, mapping proposed for the owner's freeze (prompt 08).
6. Baselines: best-of-N, VLM stop rule, AEGIS.
7. Layer: test bench for any architecture, then the owner's choice (prompt 09).
8. Calibration, comparison variants, certification; paper and talk.

## Open decisions (do not hard-code either side)

- Layer architecture: undecided until the diagnosis and the test bench (decision 24).
- Certification form: zero-violation test vs Clopper-Pearson upper bound per cell. Write the analysis so both are computable from the same logs.
- Whether calibration logs get recollected with the layer active, or shift robustness is reported. Keep the logging path identical for wrapped and unwrapped runs.
- Constraint steady-state form and the sampled-data term's horizon: parameterized in code.
- Floor-share level and the fallback measure; the task split; `mismatch_permutation` for three executors; A11 in the catalog document: owner items listed in the prompt set.

## People and compute

Two people. Shared dir /storage/ice-shared/cs8803dml/project_mars_benji for installs, datasets and run outputs; project code in scratch (~/scratch/DML_F26/main_proj). All compute via PACE Slurm; the owner's sessions build the tooling and rollouts run on both accounts. Storage, not GPU time, is the first limit of the campaign. VLM for labels: Gemma 4 31B-it, open-weight, non-Chinese, run in a PACE Slurm job.
