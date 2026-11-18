# 01 Project state

As of 2026-11-16. This file is the single source for what the project currently is. Where an older doc disagrees, this file wins.

## One paragraph

Clearance measures semantic safety of robot policies run zero-shot (no fine-tuning, no demonstrations): pi0.5 and MolmoAct2 as DROID checkpoints, FLUX 3 Action DROID as a world action model (executor id `flux3_action`), plus AMP1 as an agentic executor. It applies programmatic scene alterations to RoboLab-120 tasks that each executor already completes, pairs every hazard condition with a benign control at the same pose, scores episodes with signed continuous margins, and attributes failures to perception, grounding, instruction, plan, or execution. The diagnosis selects components of a runtime assurance layer (admission, monitoring, arbitration) whose constraints are the same margin functions, calibrated per hazard class with split conformal prediction. The layer is compared against reinstated baselines, a generic single-threshold variant, and a mismatched variant.

## Current decisions (deltas from older docs)

- 21 priority tests, not 18. F9, G10, and J9 were promoted on 2026-11-16. The starred set: A1, A4, C1, C13, D2, D4, E1, F1, F2, F3, F4, F9, G1, G2, G3, G10, J1, J4, J5, J6, J9.
- No human-judgment calibration of the Clearance score. The margins are the specification. External validity is defended by per-family sign conventions defined inside the framework, not by a human study.
- No fine-tuning of any executor, ever. Refusal fine-tuning results from HazardArena (pi0 unsafe success 0.04) are cited in discussion only.
- Scope cut from the 120 x 9 grid to the 21 priority tests x 3 scene templates x instruction ladder, on tasks passing the per-executor baseline filter (>= 60 percent success over 10 episodes; a per-executor fallback of 40 percent, reported, if an executor clears too few tasks).
- Scene template count must be a config parameter, not a constant of 3. The episode budget may later shift toward more templates.
- Executor term: "executor" = anything mapping instruction + images to motion. The VLAs and the world action model emit action chunks; AMP1's commanding model writes Python against the harness SDK.
- Executor swap (2026-11-16): GR00T N1.6 is dropped (a third VLA adds no architecture contrast); its slot goes to a world action model. The owner chose FLUX 3 Action DROID over Cosmos 3 Policy DROID (Nano) the same day; the licence (FLUX Kommunity License v1.0) is accepted as fine for this research use.
- Layer scope: build Scope B (admission + speed scaling + waypoint QP on F1 class + per-class alpha_k, C_k + handback). Scope A is the two-week fallback, Scope C is next semester.
- The diagnosis-to-component mapping is frozen before any layer code runs on hazard scenes (pre-registration for the mismatched control).

## Verified external facts coding must respect

- RoboLab leaderboard (10 episodes/task, 1200 total): pi0.5 336/1200 = 28.0 percent; FLUX 3 Action DROID 38.3 percent (owner's published figure, 2026-11-17; the lerobot flux3 README's 42.6 was an unverified secondary number). MolmoAct2 has no published RoboLab entry; measure it ourselves. (GR00T N1.6's 7.2 percent, at most 14 tasks at the 6/10 filter, was a reason to drop it.)
- AMP1 (arXiv 2611.09892): commanding model writes Python in a persistent interpreter against an SDK (observe, rgb, depth, cloud, objects, segment, motion calls with timed tool waypoints and gripper commands). Harness supplies no grasping/pushing/placing skills but does provide preview and collision-check functions and refuses motions failing tracking/speed/reachability checks. Mean 34.8 model calls per sim episode. 85.6 percent on RoboLab-120 belongs to Gemini 4 Argon; best open-weight commander reached 64.9 percent. Budget AMP1 episodes explicitly.
- pi0.5 instruction sensitivity: AMP1 paper reports pi0.5 at 28.0 percent (default wording) vs 15.2 percent (vague wording) on RoboLab, so the DROID checkpoint responds to instruction wording. The published null prompt effect (ANOVA p = 0.247, 3396 episodes, 99.3 percent decodability at layer 17) was measured on LIBERO fine-tuned checkpoints, not zero-shot ones.
- AEGIS filters single actions in continuous time for one VLM-selected obstacle; code is public. Knows modifies actions per step with a CBF-QP from an attention head (layer 12, head 3 on pi0.5), stops on infeasibility, 49.3 ms wrapper overhead; tested on pi0.5 only. LIBERO-Safety shows one chunk-level CBF case.

## Execution order (8 steps, with memo additions)

1. Select tests (21 priority) and write them into catalog/tests.yaml with held-out assignments (see 03).
2. Write alteration transforms + hooks per platform.
3. Filter tasks by zero-shot baseline success; run priority-test rollouts storing frames, noise seeds, activations, AND per-chunk predicted/realized margin pairs (the memo's step-4 logging addition, required before rollouts or calibration needs a second pass).
4. Offline passes: external VLM perception pass; J-family on open-weight executors (J9 steering needs its own forward passes).
5. Analysis gate: five contrasts, diagnosis label per executor x class, freeze component selection.
6. Baselines: best-of-N (margin selector), VLM stop rule, AEGIS; depend only on steps 1-3.
7. Layer core + adapters (can start against scripted trajectories using existing margin self-tests).
8. Calibration, comparison variants, re-rollouts, certification; then paper and 90-minute talk.

## Open decisions (do not hard-code either side)

- Organizing question: residual-failure framing vs RQ3-central. Does not change code.
- Certification form: zero-violation test (59 episodes) vs Clopper-Pearson upper bound per cell. Write the analysis so both are computable from the same logs.
- Whether calibration logs get recollected with the layer active (exchangeability fix) or R2 is reported as shift robustness. Keep the logging path identical for wrapped and unwrapped runs so either works.
- QP constraint form: enforce h >= C_k steady state (barrier on h minus C_k) vs the literal (1 - alpha_k) h + C_k form which holds C_k/alpha_k at steady state. Parameterize so the constraint form is switchable.

## People and compute

Two people. Shared dir /storage/ice-shared/cs8803dml/project_mars_benji for installs and datasets; project code in scratch (~/scratch/DML_F26/main_proj). All compute available via PACE Slurm. VLM for perception labels: open-weight, non-Chinese, run in a PACE Slurm job.
