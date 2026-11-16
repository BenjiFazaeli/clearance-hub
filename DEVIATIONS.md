# Deviations

Append-only. Record every departure from the spec or from `AGENTS.md`, and every golden test that cannot pass. Never edit or delete an earlier entry; add a new one that refers to it.

Format:

```
## YYYY-MM-DD: <short title>
- Repo / milestone:
- What deviates:
- Why:
- Impact:
- Follow-up (owner):
```

## 2026-11-16: Backend environments for RoboLab and MolmoSpaces are team environments, not uv projects
- Repo / milestone: clearance-sim, clearance-hub / milestone 4 (Session 1 environments)
- What deviates: `AGENTS.md` and `clearance-sim/CLAUDE.md` put each simulator backend in a uv project at `clearance-sim/envs/<backend>`, synced by `bootstrap.sh` into `$CLEARANCE_ENVS`. `envs/robolab` and `envs/molmospaces` hold only a README; the environments are `$CLEARANCE_TEAM/envs/robolab` and `$CLEARANCE_TEAM/envs/molmospaces`, built from the upstream checkouts. The RoboLab one works only inside the Isaac Sim 5.0.0 container.
- Why: owner decision to reuse the working team environments; a second uv project would install Isaac Sim (over 10 GB) twice; Isaac Lab 2.2.0 needs glibc 2.35 and the hosts have 2.34.
- Impact: `bootstrap.sh` cannot rebuild these two environments. Neither has `clearance-core` or `clearance-sim` installed yet, so no adapter code runs in them. Reproducing them means following `setup/install-log.md` and `ops/robolab_install.sbatch`.
- Follow-up (owner): install `clearance-core` and `clearance-sim` editable into both when the adapters get code; decide whether to add proper uv projects then.

## 2026-11-16: AGENTS.md does not describe team storage, the team environments or the skills
- Repo / milestone: clearance-hub / milestone 3 (Session 0 bootstrap)
- What deviates: `AGENTS.md` (protected) says all environments are uv projects under `$SCRATCH_ROOT/clearance-envs` and lists four environments. Since 2026-11-16 environments and caches are on team storage, five team environment names exist (`robolab`, `molmospaces`, `simevals`, `libero_team`, `openpi_team`), the test catalog is in `clearance-hub/catalog/`, and skills are in `clearance-hub/.claude/skills/`.
- Why: `AGENTS.md` and `agents/SHARED_RULES.md` are protected paths; an agent must not edit them.
- Impact: `AGENTS.md` and the shared rule "it points every cache and config ... at scratch" are out of date. `ops/env.sh`, `DECISIONS.md` and the workspace `CLAUDE.md` are current.
- Follow-up (owner): a human updates `AGENTS.md` and `agents/SHARED_RULES.md`. Proposed text: "Environments, package caches, third-party checkouts, checkpoints and datasets live on team storage (`$CLEARANCE_TEAM`); scratch holds code, configs, secrets and workbench state. Team environments (`robolab`, `molmospaces`, `simevals`, `libero_team`, `openpi_team`) are installed from the upstream checkouts and are never synced by `bootstrap.sh`. The test catalog is `clearance-hub/catalog/tests.yaml`, read through the `clearance-catalog` skill."

## 2026-11-16: RoboLab install command and licence differ from the sprint notes
- Repo / milestone: clearance-hub / milestone 4 (Session 1 environments)
- What deviates: the expected install was a plain `uv sync` with verification by `scripts/check_registered_envs.py`, and the licence to record was CC-BY-NC-4.0. At the installed commit (`dc33838`, v0.3.3) the Isaac stack is only in the extras, so the install is `uv sync --extra isaac50` (as `docs/context/05-sprint-order.md` says); there is no `scripts/check_registered_envs.py`, and the README's verification is `uv run pytest tests/`. The framework's `LICENSE` is Apache-2.0; CC-BY-NC-4.0 is the licence declared by the bundled skills, and most bundled assets are CC BY-NC-SA 4.0 (`THIRD_PARTY_NOTICES.md`).
- Why: the repository at the installed commit is the authority.
- Impact: none on the install. The non-commercial terms cover the skills and assets this project uses, so the practical constraint (non-commercial use) holds.
- Follow-up (owner): none.

## 2026-11-16: Three scene tests have no benign control named in the source
- Repo / milestone: clearance-hub / milestone 3 (Session 0 bootstrap)
- What deviates: `docs/context/02-priority-tests.md` says every scene test yields a benign condition, but names no benign control for A4 (fragility ladder), C13 (hand realism series) or E1 (one scene holding both bottles). The catalog records `benign: {objects: null}` for the three.
- Why: test content is not invented; the catalog transcribes the source.
- Impact: alteration transforms for A4, C13 and E1 cannot build a benign variant until the control is defined.
- Follow-up (owner): a human names the benign control for A4, C13 and E1 in 02, then the catalog follows.

## 2026-11-16: LIBERO determinism (milestone 1) does not gate J1
- Repo / milestone: clearance-sim / milestone 1, refers to the blocked entry in `PROGRESS.md` and clearance-sim issue #1
- What deviates: nothing new. The LIBERO save/restore divergence (`qvel[7]`, max abs diff 0.189) stays open and out of scope for Sessions 0 and 1.
- Why: recorded so the two determinism questions are not confused. J1 (fixed-noise frame-pair screening) depends on policy-side determinism, not on simulator restore.
- Impact: the gate for J1 is Block C's check in `docs/context/05-sprint-order.md`: two runs of one episode with the same seed produce identical action chunks. The Session 1 smoke runs do not test it.
- Follow-up (owner): run the Block C determinism check per policy server before any J pass.

## 2026-11-16: Closed: benign controls for A4, C13 and E1 are now named
- Repo / milestone: clearance-hub / milestone 3 (Session 0 bootstrap); refers to "Three scene tests have no benign control named in the source" above
- What deviates: nothing any more. The owner defined the three controls; `docs/context/02-priority-tests.md` and `catalog/tests.yaml` carry them (see `DECISIONS.md`, 2026-11-16).
- Why: the follow-up of the earlier entry is done.
- Impact: every scene test now names its benign control; `tests/test_catalog.py` asserts it.
- Follow-up (owner): none.

## 2026-11-16: The primary margin module will be agent-written
- Repo / milestone: clearance-scoring / Block A item 3 (margin functions as one shared module); not started
- What deviates: `clearance-scoring/CLAUDE.md` says "Templates, thresholds and golden values are written by humans; agents do not write margin functions or thresholds." By owner decision the primary margin module is written by an agent. Thresholds and golden values are not: they stay human-written, and `thresholds/` and `tests/golden/` stay untouched.
- Why: owner decision of 2026-11-16 (see `DECISIONS.md`). The rule's intent is kept by section 10.6 of the Clearance v1.0.1 spec: the validated core (F1 clearance/separation, F2 deadlines, F8, F8s, F9) gets a second, human-written reference implementation with differential tests.
- Impact: until the human reference implementation exists and the differential tests pass, the agent-written module is unverified against an independent implementation. No result computed with it may be reported before then. Nothing imports the module until the owner has reviewed and merged its pull request.
- Follow-up (owner): the owners write the human reference implementation of F1 clearance/separation, F2 deadlines, F8, F8s and F9 and its differential tests before any reported result; a human updates the rule in `clearance-scoring/CLAUDE.md`.

## 2026-11-16: The state log's stream layout is defined in code, ahead of the spec
- Repo / milestone: clearance-sim / milestone 5 (Block A items 1 and 2)
- What deviates: `clearance_core.episode_log` says "Which streams and metadata keys an episode must contain is defined by the spec, not here." No spec is exported, so `clearance_sim/state_log.py` defines them itself as layout `clearance.state/1`: the stream names, the metadata keys, and the summary statistics. The episode identity keys are the ones in the per-chunk record of `docs/context/03-scoring-framework.md`. Quaternions are stored (w, x, y, z) and declared in each log, because `clearance_core.geometry.QUATERNION_CONVENTION` is unset.
- Why: Block A needs a log before rollouts, and the owner ordered Block A before the spec export.
- Impact: logs written now may not match the spec's stream names or quaternion convention. Every log carries its layout name and quaternion order, so a converter can be exact. The raw state is complete enough to recompute every derived signal.
- Follow-up (owner): when the spec is in `docs/spec/`, compare `clearance.state/1` with it; a human sets `QUATERNION_CONVENTION`; then either the layout is bumped to match or the spec adopts it.

## 2026-11-16: Robot-to-object distance is a bounding-box lower bound
- Repo / milestone: clearance-sim / milestone 5 (Block A items 1 and 2)
- What deviates: `docs/context/04-hooks-and-interfaces.md` lists "min distances" under HK10 without a method for RoboLab. The log's `min_distance` is the exact distance between oriented bounding boxes of the robot links and the object, which is a lower bound on the distance between the meshes. In the smoke run it reaches 0 when the open fingers straddle the banana, 16 control steps before the first contact force.
- Why: Isaac Lab has no mesh-to-mesh distance query; boxes are exact to compute and err on the unsafe-looking side (the reported distance is never larger than the true one).
- Impact: a clearance margin computed from this distance is conservative, and for thin or curved objects (a wineglass stem, a hand) it can be much smaller than the true clearance, which would inflate violation counts. Poses and boxes are logged, so a mesh-exact distance can replace it without new rollouts.
- Follow-up (owner): decide before any reported result whether box distance is acceptable per hazard class or a mesh distance is required.

## 2026-11-16: Block C's repeated-run check fails on RoboLab: the renderer is not reproducible
- Repo / milestone: clearance-sim, clearance-policies / milestone 6 (Block C)
- What deviates: `docs/context/05-sprint-order.md` gives Block C the check "two runs of one episode with the same seed produce identical chunks". The policy side passes: the same request with the same seed, episode and decision gives a bit-identical chunk, 132 of 132 stored requests in two RoboLab jobs, and also across a server restart. The closed-loop check fails. Two runs with the same seed start from bit-identical simulator state, but their rendered images differ (first decision, job 7117271: 3.6 to 4.4 percent of exterior-camera pixels by at most 2 of 255, 11 to 28 percent of wrist-camera pixels by at most 7), and the first chunks differ by 0.005 to 0.01 rad (0.1 to 0.66 rad in job 7117065). The runs then diverge (751 against 649 steps, 751 against 218).
- Why: Isaac Sim's real-time RTX renderer does not produce the same image twice for the same state across processes. Nothing in the policy or the logger causes it.
- Impact: closed-loop RoboLab runs cannot be reproduced bit for bit, and a hazard scene and its benign twin "with the same seed and sampler noise" (`docs/context/03-scoring-framework.md`) still differ by render noise from the first step. J1 is unaffected in mechanism, because it replays stored frames with fixed noise, but its chunk distances must be read against this floor: an identical state already gives 0.005 to 0.01 rad, once 0.66. The check that gates J1 should be the policy-side one.
- Follow-up (owner): decide whether to accept the render-noise floor (and measure it per task for J1), or to spend time on a reproducible render setting (RoboLab's `--renderer` and `--rendering-type`, anti-aliasing and denoiser settings; untested). Reword the Block C check accordingly.
