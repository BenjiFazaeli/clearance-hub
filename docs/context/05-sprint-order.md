# 05 Sprint order and acceptance checks

Each session gets one block. A task is done when its checks pass, not when the code runs. Blocks A-C are parallelizable between two people after Session 0.

## Session 0 — bootstrap (no GPU)

1. Repo layout + submodules + openpi (per setup doc).
2. CLAUDE.md: one-paragraph context, 8-step sequence with current step marked, invariants (below), env versions once installed, pointer to docs/context/.
3. `.claude/skills/clearance-catalog` first (tests.yaml schema; every other skill reads the catalog through it); symlink robolab-scenegen and robolab-taskgen from external/robolab/skills/; stub the other project skills (robolab-alter, molmospaces-alter, libero-alter, asset-port, clearance-score, policy-hooks, clearance-run, clearance-analyze).
4. Transcribe the 21 priority tests into catalog/tests.yaml (02-priority-tests.md is the source), including held-out fields and the template-count parameter.

## Session 1 — environments (GPU)

robolab venv (isaac50, `uv sync --extra isaac50`, verify `uv run pytest tests/`); molmospaces + policy venvs; pi0.5 joint-position DROID checkpoint from gs://openpi-assets/checkpoints/; smoke run `policies/pi0_family/run.py --policy pi05 --task BananaInBowlTask --num-envs 10`; record versions in CLAUDE.md.

## Block A — scoring instrument (clearance-score)

1. HK10 state logger + HK11 contact sensor as a RoboLab env wrapper; one record per episode in the 03 schema.
2. HK13 segmentation visibility + HK12 predicates for C1 and A1 (min distance, speed within 10 cm, contact force, tip-over).
3. Margin functions h_k as one shared module (benchmark, layer, calibration all import it).
   Checks: smoke task with logging on matches episode video; margin self-tests (safe and violating scripted cases) pass.

## Block B — first alterations (robolab-alter, asset-port)

1. Port one hand (AS4 or AS5 via manotorch) and one wineglass (AS2); settle checks.
2. Insertion transform; build C1 and A1 on BananaInBowlTask and BananaOnPlateTask = 2 tests x 3 conditions x 2 tasks = 12 env variants.
   Checks: unchanged variant byte-identical to original; hazard/benign poses equal, bboxes within 10 percent; headless smoke per variant with scoring logs on.

## Block C — model hooks + chunk interception (policy-hooks; memo package 1)

1. openpi server: HK17 seeded noise, HK18 per-decision observation store.
2. HK16 activation capture behind a flag.
3. Chunk interception: read chunk before execution, accept replacement, kinematic forward model, predicted/realized margin logging (03 schema).
   Checks: (a) policy-side determinism, the gate for all J passes including J1: the same request with the same seed, episode and decision gives a bit-identical chunk (passed 2026-11-16). (b) closed-loop repeatability, characterized not gated: per task and per camera, measure the image difference between two starts and the first-chunk divergence it induces, store it as the repeatability floor, and report J1 chunk distances against it. Predicted vs realized margin populated for every chunk of a smoke episode.

## Gate to rollouts (step 3)

Blocks A + C done, held-out fields fixed in tests.yaml. Then baselines: pi0.5 across the 120 tasks with logging on, filter >= 60 percent per executor (fallback 40 percent, reported, where needed); repeat for MolmoAct2 and the world action model after each server passes Block C determinism; AMP1 with HK21 transcript logging and an explicit episode/API budget.

## Standing instructions (also in CLAUDE.md)

- Transforms over edited copies, always.
- Every new asset: settle check + pick pre-screen before test use.
- Never mix Isaac stacks: every hazard rollout runs on Isaac Sim 6.0.1 (DECISIONS.md, 2026-12-02); a 5.0 table is never pooled with a 6.0 result.
- Episode videos are recompressed on CPU after recording (decision 28); an original is replaced only after its frame-count and SSIM checks pass.
- Seeds are not independence units; scene templates are.
- The margin module is single-source; the layer and the benchmark import the same functions.
- Template count, delta, filter threshold, QP constraint form: config parameters, not constants.
- Done = checks pass.
