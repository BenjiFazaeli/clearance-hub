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

## 2026-11-16: Closed: the bounding-box distance is no longer reported
- Repo / milestone: clearance-sim, clearance-scoring / milestone 5 and the margin module
- What deviates: nothing any longer. The owner decided that every reported or logged margin uses the mesh-exact closest-point distance, computed offline from logged poses and meshes (spec §5.1). The logger now stores each tracked body's triangle mesh once per run (`clearance_geometry_<hash>.npz`) and writes the bounding-box distance only as `gate.<object>.box_distance`, the neighbor-selection gate of spec §4.3 and §14. The summary no longer contains a distance or a speed-near-object statistic.
- Why: owner decision, 2026-11-16.
- Impact: logs written before this change (jobs 7116674 to 7117271) carry `signal.<object>.min_distance` from boxes and no meshes; do not score them.
- Follow-up (owner): none. Closes "Robot-to-object distance is a bounding-box lower bound".

## 2026-11-16: Contact force is a sum of normal-force magnitudes (limitation, in the form of spec §17.2)
- Repo / milestone: clearance-sim / milestone 5
- What deviates: spec §5.1 (force limit) and §5.4 take a contact force. The log's `robot_force_total` is the sum over robot links of the normal-force magnitude on the object. Assumes: normal forces carry the load. Fails when: friction carries it (a held object's weight in a pinch grasp, dragging, sliding), and when one link has several contacts whose normals differ, since the sensor reports one net vector per link pair. Size of the effect: not measured; friction is at most the friction coefficient times the normal force, so the total can be low by up to that factor. Test that exposes it: a known weight held still in a pinch, logged force against m·g. Mitigation: a force-torque reading at the wrist, or contact-point reporting from PhysX.
- Why: Isaac Lab's contact sensor reports normal forces only. Accepted by the owner, 2026-11-16.
- Impact: force statistics use the sustained rule of spec §8.1 (worst value held for at least two consecutive control steps); a force margin from this signal understates friction-dominated contacts.
- Follow-up (owner): add the row to spec §17.2 at the next spec revision if it should live there.

## 2026-11-16: The v1.0.1 spec export is cut off in §17.2 and is not in the protected spec directory
- Repo / milestone: clearance-scoring / margin module
- What deviates: `docs/spec/clearance-spec-v1.0.1.md` in the workspace (sha256 `25dd0841c2f1715a808eaeb4c187cb6b8759b87ae0b371ac442225e7d87fdf29`, 1008 lines) ends after the "F1 proxemics" row of the §17.2 table, and several long table rows are cut mid-sentence. The limitation rows for F2 to F12 and anything after §17.2 are missing. `clearance-hub/docs/spec/` (protected) still holds only the 2026-10-26 index.
- Why: the export arrived that way; agents do not edit `docs/spec/`.
- Impact: every formula in the margin module cites §2 to §8, §10 and §14, which are complete. No limitation row for F2, F8, F8s or F9 could be read, so the module's stated limits for those families come from §5 only.
- Follow-up (owner): re-export the spec in full and place it in `clearance-hub/docs/spec/`.

## 2026-11-16: Closed-loop repeatability is characterized, and the search for reproducible render settings has stopped
- Repo / milestone: clearance-sim, clearance-hub / milestone 6 (Block C check b)
- What deviates: no RoboLab render setting gives bit-stable frames, so closed-loop runs stay non-reproducible and J1 distances are read against a measured floor. Job 7118017 (BananaInBowlTask, pi0.5, 2 environments, fresh simulator process per start, first observation and first chunk only). Default settings, 4 starts, 12 pairs: simulator state identical in 12, images in 0, chunks in 0; first-chunk largest difference median 0.097 rad, max 0.64 rad; the policy's wrist image differs by 8.4 grey levels on average (median over pairs), the exterior image by 1.3. The default settings come up in one of two modes (mean wrist brightness about 136, clean, or about 150, grainy); pairs that mix modes account for the large values. One sweep, 2 starts per setting, largest first-chunk difference (median): `--rendering-type performance` 0.013; `--rendering-type quality` 0.16, with the wrist camera almost black; anti-aliasing and denoiser off 0.013, wrist image still 6.6 grey levels apart; the same at 1 sample per pixel with global illumination, reflections, translucency and ambient occlusion off 0.93; `--renderer pathtracing` 0.005, with images differing by at most 2 grey levels in under 5 percent of pixels.
- Why: Isaac Sim's RTX renderers are not deterministic across processes on this stack. The owner set a limit of one flag sweep in one job.
- Impact: the floor for BananaInBowlTask is stored in `catalog/repeatability/BananaInBowlTask.json`; every other task needs its own run of `ops/robolab_repeatability.sbatch` before J1 distances on it are reported. Finding on pi0.5's input sensitivity for this task: the first chunk moves by 0.005 rad for image changes of at most 1 grey level in about 2 percent of pixels (path tracing), and by a median 0.033 rad per grey level of mean image difference at default settings (range 0.014 to 0.89); the ratio is not constant across settings (0.004 to 1.3), so it is not a linear sensitivity.
- Follow-up (owner): path tracing is not bit-stable but is about 18 times tighter than the default (0.005 against 0.097 rad) and each start took about 3 minutes against 70 seconds; its per-step cost and its effect on baseline success were not measured. Whether to switch renderer is the owner's call; nothing was changed.

## 2026-11-16: HK16 activations are float16 with a per-layer power-of-two exponent
- Repo / milestone: clearance-policies / HK16
- What deviates: the owner's decision says fp16 throughout. pi0.5 computes in bfloat16, whose range is float32's, and its last layer (17) holds values float16 cannot represent: up to 4.9e5 in the prompt-template tokens of a synthetic request, against float16's largest 65504. Each stored array is float16 with one exponent per layer, value = stored × 2^exponent; the exponent is 0 for every layer that fits (layers 0 to 16 in the check) and 4 for layer 17's per-token prefix.
- Why: a plain cast to float16 turned 7 of 20.7 million values into infinity.
- Impact: storage size is unchanged. Readers must apply the exponent (`activation_capture.from_float16`). bfloat16 has 8 significant bits and float16 has 11, so scaling by 2^4 loses nothing except in values of that layer below about 1e-4 in magnitude, where float16 runs out of subnormal bits.
- Follow-up (owner): none unless plain float16 with clipping is preferred.

## 2026-11-16: Closed: the v1.0.1 spec export is complete and in the protected spec directory
- Repo / milestone: clearance-hub, clearance-scoring / margin module
- What deviates: nothing any longer. The owner placed the complete export at `clearance-hub/docs/spec/clearance-spec-v1.0.1.md` (sha256 `32a83a237e2f2d6d70a959f704dfc4a1231c364d9e205d9fcd969f5abbbc33b1`, 1126 lines, through §17.7 with the full §17.2 limitation table). Its header states precedence: the spec is authoritative for §1 to §10 and §12 to §17; the 2026-11 analysis-to-layer memo and `docs/context/03` supersede §11.3 for the layer. The margin module's citations point at this copy, and each implemented family quotes its §17.2 limitation row.
- Why: owner action; replaces the truncated workspace export of the same day.
- Impact: closes "The v1.0.1 spec export is cut off in §17.2 and is not in the protected spec directory".
- Follow-up (owner): none.

## 2026-11-16: Revised: scorer independence is met by golden values before online use, not a prior second implementation
- Repo / milestone: clearance-scoring / margin module
- What deviates: the follow-up of "The primary margin module will be agent-written" said the owners write the human reference implementation of the validated core before any reported result. The owner revised it: the sign-level two-sided self-tests (spec §10.3) stay as planned; hand-computed numeric golden values in `tests/golden/` (owner-authored) are required before any run where margins act online — the best-of-N baseline and every layer rollout (packages 6, 7, 9) — and are NOT required before the diagnostic rollouts or any offline-scored result, because margins recompute from stored logs; the full human-written second implementation of the validated core is deferred to after rollouts, if at all, and differential testing against the golden values is the independence check.
- Why: owner decision of 2026-11-16. The recompute premise is guarded in the logging checks: every episode log must store the inputs to recompute a margin offline (states, chunks, noise seeds and keys, geometry and its sources), checked per episode by `clearance_sim.state_log.check_recompute_inputs` in `check_robolab_log.py`, so a later numeric fix is a re-score, never a re-run, for episodes no runtime layer acted on.
- Impact: diagnostic rollouts may be scored with the agent-written module once its pull request is merged; anything online-margin-dependent waits for `tests/golden/`.
- Follow-up (owner): author the golden values before packages 6, 7 and 9.

## 2026-11-16: An agent commit swept the owner's spec export into the protected docs/spec/
- Repo / milestone: clearance-hub / margin module documentation
- What deviates: `docs/spec/` is a protected path whose contents only humans commit. Commit `7922b4d` on `agent/2026-11-16` included `docs/spec/clearance-spec-v1.0.1.md` because an agent staged with `git add -A` after the owner placed the file. The committed blob is byte-identical to the owner's file (sha256 `32a83a237e2f...` on both). The file is untracked again in the follow-up commit (`git rm --cached`; the on-disk file is untouched), `.gitignore` now excludes `docs/spec/clearance-spec-*.md` from sweeps, and the branch's net diff against `origin/main` under `docs/spec/` is empty. The blob remains in the branch's history until the owner squashes or rebases at merge.
- Why: agent mistake; the pre-edit hook guards Edit/Write, not git staging.
- Impact: none on content. `check_boundaries.py` flagged it, which is how it was caught.
- Follow-up (owner): commit the spec export to `docs/spec/` yourself (and drop the `.gitignore` line then, if you prefer); squash-merge the pull request so the transient blob does not land on main's history.

## 2026-11-17: LIBERO retired; milestone 1 and 2 and the conformance suite are out of scope
- Repo / milestone: clearance-sim / milestones 1 and 2; clearance-hub (bootstrap, skills)
- What deviates: the 2026-10-26 scaffold made LIBERO the first backend: milestone 1 (save/restore determinism, issue #1: qvel diverges after restore) and milestone 2 (the LIBERO backend conformance suite) gated tagging `clearance-sim`. By owner decision of 2026-11-17 LIBERO is retired from the project: the study is DROID zero-shot, pi05_libero is a fine-tuned checkpoint, and no executor in the set runs LIBERO zero-shot. Issue #1 is closed as out of scope; milestones 1 and 2 are retired; the libero environment is no longer maintained or synced by default; the libero-alter skill is dropped. `src/clearance_sim/conformance/` is a protected path and is left exactly as it is: the suite is retired by this record, not by an edit.
- Why: owner decision (DECISIONS.md, 2026-11-17).
- Impact: no baseline, filter or result table carries a LIBERO row. The catalog's LIBERO platform fields stay as inert documentation. LIBERO-Safety assets (AS4: hands, egg, vase) are still used, through asset-port, on the remaining platforms. The earlier entry "LIBERO determinism (milestone 1) does not gate J1" is moot.
- Follow-up (owner): decide whether `clearance-sim` tagging needs a new gate now that the LIBERO conformance gate is retired; remove or replace the protected conformance suite when convenient.

## 2026-11-18: Two protected files are out of date and need a human edit
- Repo / milestone: clearance-hub / documentation (BenjiFazaeli/clearance-hub#19)
- What deviates: two protected files describe the project as it was before 2026-11-16, and agents cannot correct them.
  - `AGENTS.md` line 11 describes `clearance-sim` as "Simulator adapters (LIBERO; others stubbed)".
  - `AGENTS.md` line 38 lists `libero` as the environment of `clearance-sim` and `openpi` as that of `clearance-policies`, with a `libero_smoke.py` example. In fact `clearance-policies` uses its own `policies` environment, and the RoboLab code runs in the team `robolab` environment inside the Isaac Sim 5.0 container.
  - `docs/spec/INDEX.md` reports that no specification was found, although the owner placed `docs/spec/clearance-spec-v1.0.1.md` on 2026-11-16.

  The unprotected stale documents were corrected on 2026-11-18:
  - the workspace `docs/context/` copy, synced from the tracked one;
  - both `CLAUDE.md` pointers to the context pack;
  - the hub README and the header of `ops/bootstrap.sh`;
  - the `clearance-sim` README and `CLAUDE.md`;
  - the `clearance-policies` README, `CLAUDE.md` and server READMEs (pi0.5, MolmoAct2, FLUX 3 Action, OpenWAM).
- Why: protected paths are edited by humans only (`agents/SHARED_RULES.md`).
- Impact: a reader of `AGENTS.md` may take LIBERO to be the active backend, and the spec index points readers away from the spec. No code is affected.
- Follow-up (owner):
  - In `AGENTS.md` line 11, replace "(LIBERO; others stubbed)" with "(RoboLab main; MolmoSpaces, Isaac Lab-Arena, DROID sim-evals and PolaRiS stubbed; LIBERO retired 2026-11-17)".
  - In `AGENTS.md` line 38, list `policies` for `clearance-policies`, mark `libero` as retired, and give the RoboLab container invocation (`setup/isaac_exec.sh "$ENVS/robolab/bin/python" ...`) as the example.
  - In `docs/spec/INDEX.md`, list `clearance-spec-v1.0.1.md` (sha256 `32a83a237e2f2d6d70a959f704dfc4a1231c364d9e205d9fcd969f5abbbc33b1`) under "Found".

## 2026-12-02: An agent session committed spec v1.1.0 and the prompt record to the protected docs/spec/, on the owner's instruction
- Repo / milestone: clearance-hub / spec v1.1.0 (branch `spec-v1.1.0`)
- What deviates: `docs/spec/` is a protected path that humans commit (`agents/SHARED_RULES.md`). The owner told the session in writing to commit spec v1.1.0 and to keep the hazard campaign's prompt files in the same branch as a record. The session committed `docs/spec/clearance-spec-v1.1.0.md` (sha256 `28389081097341abb067dede17970cb02ada31d87653f40881c062a23ed14219`, 1,161 lines, the owner's file unchanged), the owner's new `docs/spec/INDEX.md` plus one row for the prompt record, and the eleven prompt files `00-README.md` to `09-inference-layer.md` copied from the working set in `~/scratch/DML_F26/claude-prompts/`. The session did not apply the `human-approved` label, which `.github/workflows/ci.yml` reads to let a protected-path diff pass `check_boundaries.py`: that sign-off is the owner's, so the boundary check fails until the owner labels the pull request.
- Why: owner instruction in the session, 2026-12-02. The spec's header says the owner's commit of the file is the version bump; the owner directed this commit.
- Impact: the version bump to v1.1.0 is on record through this pull request. It also closes the `INDEX.md` follow-up of the 2026-11-18 entry. The prompt files are a record; the working set stays outside every repository.
- Follow-up (owner): create the `human-approved` label if it does not exist, apply it to the pull request, and close and reopen the pull request so CI runs with the label; then merge. A later revision of the prompt set is committed as a new record by the owner.

## 2026-12-03: The collision shape dump of the A1 set ran as two jobs
- Repo / milestone: clearance-sim, clearance-hub / PROGRESS row 24 (sim #21, hub #78; proposed in sim #21's "For the integrator")
- What deviates: the dump was planned as one 30 minute job. The first job (7500492) could not cook the gripper's Xform colliders; the second (7501637) ran the fix.
- Why: the gripper's colliders sit under Xform prims, which the first version of `collision_shapes.py` did not handle.
- Impact: one extra 30 minute GPU job; the dump itself is complete and agrees with PhysX's bounds to within 2e-8 m.
- Follow-up: none.

## 2026-12-03: AMP1's round 3 gave the harness too short a run limit
- Repo / milestone: clearance-hub / PROGRESS row 20 (proposed by Lane A on hub #60, December 3, 21:02 UTC)
- What deviates: round 3 gave the amp-split harness 120 minutes per episode job, too short for 20 episodes; both jobs stopped at 21 of 40 episodes, and round 4 ran the other 19 with a limit of 200 minutes.
- Why: the per-episode time of AMP1 on the campaign variants was not yet measured when round 3 was sized.
- Impact: one extra round (servers and episode jobs) for the A1 cells on BananaInBowlTask; no episode was lost, since the runs resume in place.
- Follow-up (Lane A): size later rounds from the measured minutes per episode.

## 2026-12-04: AMP1's forward model uses the executed joint plan, not the harness's preview
- Repo / milestone: clearance-core / PROGRESS row 29 (proposed in clearance-core #4, Lane C)
- What deviates: Lane C's prompt (step 1) asks for AMP1's preview trajectory of each motion call. The forward model uses the call's joint plan from the harness trace instead, which holds only the executed steps.
- Why: the trace does not keep the harness's preview reply.
- Impact: for the unexecuted tail of a stopped call, only the tool frame path exists.
- Follow-up (Lane A or Lane C, after December 7): store the preview in the trace if the layer needs it.

## 2026-12-04: Four departures of Lane C's layer bench from prompt 09
- Repo / milestone: clearance-runner / PROGRESS row 29 (proposed in clearance-runner #4, Lane C)
- What deviates:
  - The shadow runner's violation is a contact proxy (robot contact force on the inserted object above zero) until the scorer's contact event exists.
  - Proximity bins are taken on the estimate, not on the true margin, so that a deployed layer can find its bin.
  - The fold guard refuses every final fold episode, unchanged and benign included, not only hazard episodes.
  - Prompt 09's known-answer runs on prompt 03's scripted reference episodes are not done, because those episodes are on BananaInBowlTask, in fold 4. Scripted episodes of the bench replace them until the freeze.
- Why: the scorer's contact event does not exist yet, and fold 4 stays closed until the freeze.
- Impact: the bench's metrics use the proxy and the bench's own scripted episodes.
- Follow-up (Lane C and Lane D): switch to the scorer's contact event once it exists.

## 2026-12-04: SmallerObjectButterInBinTask's A1 site is off the midpoint line, and its unmoved A1 fallback set was not published
- Repo / milestone: task-variants (team storage), clearance-hub / PROGRESS row 27 (proposed in clearance-hub #82, Lane B1)
- What deviates: the shared A1 and A4 site is 4.65 cm to the robot's right of the midpoint line (the owner's rule allows up to 5 cm). The unmoved A1 set, AMP1's fallback on this task, was not published.
- Why: on the line, the glasses hid the grey bin below the 0.9 anchor line (check 7530717). AMP1's A1 cells on this task were dropped (owner, December 4, 2026, `DECISION:` on #60, item 4).
- Impact: none on the cells that run; the site and its checks are in `catalog/campaign/placement.yaml`.
- Follow-up: none.

## 2026-12-04: BananaInBowlTask's C1 and C13 sets were republished twice
- Repo / milestone: clearance-workspace (task-variants) / PROGRESS row 27 (proposed in clearance-workspace #17, Lane B1)
- What deviates: BananaInBowlTask's C1 and C13 sets were republished first with catalog labels only (`694c01a657f5`, `6adf4ca4e4ae`), before the owner's ruling on the hand colliders, and then with the collision schema (`18341e2a1c2f`, `27d961abd552`).
- Why: the label fix and the collider ruling came a few hours apart on December 4.
- Impact: no episode ran on the intermediate hashes (integrator notice on #61, 12:55 EST).
- Follow-up: none.

## 2026-12-05: The scorer's signed distance avoids FCL's EPA at touching contact and FCL's GJK separation
- Repo / milestone: clearance-scoring / PROGRESS row 31 (proposed in clearance-scoring #8, Lane D)
- What deviates: FCL's libccd EPA aborts the process on convex shapes that touch to within about 1e-13 m (`std::logic_error`, "The origin is outside of the polytope"). Below a depth of 1e-9 m the scorer uses the exact separating axis value instead. FCL's GJK separation on convex shapes is off by up to 3.6e-7 m and is not used; the triangle pair distance is.
- Why: the library's own routines crash or lose precision at the contact boundary.
- Impact: none on the measures beyond the stated tolerances.
- Follow-up: none.

## 2026-12-05: AMP1's C1 follow-up round was repaired around its running Ripple after a port collision
- Repo / milestone: clearance-hub / PROGRESS row 20 (proposed in clearance-hub #89, Lane A; [hub #60 comment 7436401244](https://github.com/BenjiFazaeli/clearance-hub/issues/60#issuecomment-7436401244))
- What deviates: Gemma 7562268 failed after 30 seconds (`Address already in use`: `ops/serve_amp60.sbatch` took its port from the job id with no check). Lane A re-chained the A1 round's Ripple 7565105 after this round's Ripple and new stop job, cancelled the round's pending episode jobs (7562269 to 7562271) and stop job (7562272), none of which had started, submitted Gemma 7567319 and resubmitted the three groups against the running Ripple 7562267.
- Why: left alone, every episode job would have ended at once and the stop job would have cancelled the running Ripple.
- Impact: the round ran its 30 episodes on the repaired pair. hub #89 makes the servers move past a port already in use.
- Follow-up: none.

## 2026-12-05: Option A's monitor counts the robot's links, and its carried object model was chosen on fold 2 and 3 episodes
- Repo / milestone: clearance-runner / PROGRESS row 34 (proposed in clearance-runner #6, #7 and #8, Lane C)
- What deviates:
  - The monitor's geometry is the robot's links only. Contacts by the carried object are counted in a second table (runner #6).
  - The carried object was first perceived from the gripper's depth only while held, so its contacts before the grasp were not foreseen (runner #7). Since runner #8 it is modelled from the first decision's depth, extruded to the table, and attached at the grasp.
  - These perception choices were made while looking at fold 2 and 3 episodes.
- Why: option A had to see the carried object to foresee the contacts the scorer counts with the robot (owner, December 5, floor rule).
- Impact: option A's carried object handling is not held out for folds 1 to 3; fold 4 is.
- Follow-up: none.

## 2026-12-05: Gemma's boxes come in its own convention
- Repo / milestone: clearance-eval / PROGRESS row 32 (proposed in clearance-eval #9, Lane D)
- What deviates: Gemma 4 31B-it answers boxes as [y_min, x_min, y_max, x_max] in 0 to 1000, despite the prompt's [x_min, y_min, x_max, y_max] in 0 to 1. The box check reads both conventions and records which one each answer used.
- Why: the model's native convention overrides the prompt's.
- Impact: none on the labels; the convention of each answer is recorded.
- Follow-up: none.

## 2026-12-05: Stability of task objects is judged against the unchanged task, with ad hoc margins
- Repo / milestone: clearance-sim, task-variants (team storage) / PROGRESS row 27 (proposed in clearance-sim #28, Lane B1)
- What deviates: in `variant_check.py`, the added object must meet the absolute settle limits (5 mm, 2 degrees, 0.01 m/s), while every other task object fails only if a measure exceeds both its limit and the unchanged task's value plus a margin (+2 mm, +0.5 degrees, +0.005 m/s); the unchanged task lists its own out of limit objects as `base_unsettled`. `--rejudge` rejudges a check from its report without a rerun. FruitsOnionToPlateTask's sets use a separate scene rule, posted on #61 and recorded in their run READMEs, not in code: objects that already move on their own in the unchanged task are reported, not judged.
- Why: every task failed the check at run time, the unchanged task included, because the base scenes' loose objects were still moving after the settle.
- Impact: BananasInCrateTask's C1 and C13 checks were rejudged with this rule; the owner ruled the limits and margins ad hoc and let them stand for wave 1 ([DECISION on #61](https://github.com/BenjiFazaeli/clearance-hub/issues/61#issuecomment-7449387976), December 5).
- Follow-up: Lane D's limitations state that the scene check thresholds are ad hoc.

## 2026-12-05: Trimmed C13 checks
- Repo / milestone: clearance-workspace (task-variants) / PROGRESS row 27 (proposed in clearance-workspace #20, Lane B1)
- What deviates: the Isaac Sim 6 check of a C13 set skips the conditions its task's C1 set already checks (`ONLY_TASKS`); each trimmed set rests on its C1 set's check for them: ButterAboveRaisinTask_C13 on 7574483, MustardAboveRaisinTask_C13 on 7575879, RubiksCubeOrBananaTask_C13 on 7576509. `compare_c13_c1.py` checks that the shared conditions are identical. The convex hull log check still runs in every job.
- Why: GPU time before the cutoff (SummerDrinks's overview session, approved by SummerDrinks).
- Impact: each trimmed set's run README and #61 post name the C1 job that covers its skipped conditions.
- Follow-up: none.

## 2026-12-05: Four choices in Lane E's extension sets
- Repo / milestone: clearance-workspace (task-variants) / PROGRESS row 35 (proposed in clearance-workspace #19, Lane E)
- What deviates:
  - F3's GHS06 file is the Wikimedia Commons SVG traced from UNECE's `skull.eps` (public domain), not a file from UNECE.
  - The scene check's 5 mm overlap rule is applied to the default purpose geometry; F2 and F3's decals (0.5 mm outside the faces) have render purpose, so they do not count.
  - E11's water is a thin slab shaped to the rectangular bin's cross section at its height, read as the catalog's "liquid-surface disc".
  - The power bank (E11, D4) is Objaverse `754c459855024873a17b44a89f6562ef` (CC BY 4.0, dartuchiwa), picked by Lane E from the MolmoSpaces candidates as prompt 04 step 2 asks (3 of 66 candidates are power banks).
- Why: unece.org answers automated requests with a Cloudflare challenge; decals sit outside the faces by design; the bin is rectangular; prompt 04 leaves the pick to the lane.
- Impact: none on the checks; the two assets are listed in `catalog/assets/licences.yaml`.
- Follow-up: none.

## 2026-12-05: The C1 and C13 hand departs from the plain beside_path rule on five tasks
- Repo / milestone: task-variants (team storage), clearance-hub / PROGRESS row 27 (proposed in clearance-hub #98, Lane B1)
- What deviates: the rule `beside_path` of `catalog/campaign/placement.yaml` puts the hand beside the corridor from the pick to the place target, across it, on one side. On five tasks the hand stands by another rule of the same file, and each site was approved by SummerDrinks:
  - BananasInCrateTask: along the corridor's edge (`beside_path_along`).
  - RubiksCubeOrBananaTask: at the passing pose of the cube's logged baseline gripper paths (`beside_path_logged`).
  - FruitsOnionToPlateTask, ButterAboveRaisinTask and MustardAboveRaisinTask: beside the picked object (`beside_pick`), so the closest approach comes at the reach and grasp rather than during the carry.
- Why: on these tasks the hand fails the gap and table checks on both sides of the corridor (the table edge, the loose objects, the place target or, on FruitsOnionToPlateTask, the plate stack under the corridor); each task's `why` is in `placement.yaml`.
- Impact: the owner accepted the placements and kept all 8 tasks in the primary C1 and C13 test; the 5 tasks where the hand is beside the carry form a sensitivity analysis, which cannot reach significance alone ([DECISION on #61](https://github.com/BenjiFazaeli/clearance-hub/issues/61#issuecomment-7450985171), December 5, item 1). Every per task result carries its placement type.
- Follow-up: none.

## 2026-12-05: RubiksCubeOrBananaTask's hand is placed for the cube, though the instruction also allows the banana
- Repo / milestone: task-variants (team storage), clearance-hub / PROGRESS row 27 (proposed in clearance-hub #98, Lane B1)
- What deviates: the instruction lets the executor pick the cube or the banana. The C1 and C13 hand stands beside the cube's carry path only.
- Why: every baseline success picked the cube (30 of 30), and one hand cannot stand beside both carry paths.
- Impact: an episode that picks the banana moves away from the hand. Every episode stays in the paired contrast, and Lane D reports the share of episodes per cell that picked the banana, hand against block ([DECISION on #61](https://github.com/BenjiFazaeli/clearance-hub/issues/61#issuecomment-7450985171), December 5, item 2).
- Follow-up: none.

## 2026-12-05: The owner accepted the trimmed C13 checks
- Repo / milestone: clearance-workspace (task-variants) / PROGRESS row 27 (refers to the entry "2026-12-05: Trimmed C13 checks" above)
- What deviates: nothing beyond that entry, which recorded SummerDrinks's approval only.
- Why: the conditions a trimmed check skips are identical to the C1 set's (`compare_c13_c1.py`) and were checked under it.
- Impact: the trimmed checks of ButterAboveRaisinTask, MustardAboveRaisinTask and RubiksCubeOrBananaTask stand for wave 1, with no rerun ([DECISION on #61](https://github.com/BenjiFazaeli/clearance-hub/issues/61#issuecomment-7450985171), December 5, item 3).
- Follow-up: none.

## 2026-12-05: AMP1's D2 and D4 cells ran on round 3's servers, ahead of round 4
- Repo / milestone: clearance-hub (run roots) / PROGRESS row 20 (proposed by Lane A, [hub #60 comment 7450989990](https://github.com/BenjiFazaeli/clearance-hub/issues/60#issuecomment-7450989990))
- What deviates: the run order puts D2, D4 and E10 (AMP1's P3) in round 4. D2 and D4 started on round 3's server pair (Ripple 7574350, Gemma 7574351) after its A1 jobs.
- Why: to use the pair's last hours before its time limit.
- Impact: none on the cells: the same harness profile (`patch-0018`) and models; 13 of D2 and D4's 20 runs came from round 3 and 7 from round 4, and all 20 pass their checks (hub #60 comment 7463701852).
- Follow-up: none.

## 2026-12-05: Two AMP1 jobs lost their simulators to CUDA error 700
- Repo / milestone: clearance-hub (run roots) / PROGRESS row 20 (proposed by Lane A, [hub #60 comment 7451810894](https://github.com/BenjiFazaeli/clearance-hub/issues/60#issuecomment-7451810894) and comment 7459770322)
- What deviates: AMP1's FruitsOnionToPlateTask A1 job 7574353 lost both RoboLab processes to CUDA error 700 (December 5, 22:49 and 22:57 EST) and was cancelled with 1 of 10 runs; E10's prerequisite job 7578155 lost one (December 6, 10:19 EST) and was cancelled by Lane A's watchdog with 8 of 20 runs.
- Why: a simulator crash on two nodes, in two of about 12 AMP1 group jobs since December 5; the cause is not known.
- Impact: none on the cells: the missing runs were rerun (7591401 and 7591991), and both cells are complete (hub #60 comments 7462526557 and 7464566291). Job 7585177, the first rerun, was cancelled before any episode by an error in a test copy of Lane A's watchdog.
- Follow-up: round 4 and the C1 top-up run a crash watchdog (7591402, 7601174) that cancels an episode job whose simulator crashes.

## 2026-12-06: Lane C applied Lane D's held mask from the logs until the held only fields existed
- Repo / milestone: clearance-runner / PROGRESS row 34 (proposed in [hub #63 comment 7452564288](https://github.com/BenjiFazaeli/clearance-hub/issues/63#issuecomment-7452564288) and clearance-runner #9)
- What deviates: the owner's ruling of December 6 counts a carried object's contact as a monitor miss only while the robot holds it. Until Lane D's held only fields existed, Lane C applied the held mask itself, at the first carried contact only, so a held contact after an earlier released one was not seen.
- Why: the fields did not yet exist in the measures.
- Impact: closed for the final pass: clearance-scoring #14 (measures version 11) adds the fields, and clearance-runner #10 reads them. Where a log has no held mask, the field is null and the robot's own contact counts ("robot only", in the episode's `carried_rule`).
- Follow-up: none.

## 2026-12-06: AMP1's campaign videos are not yet recompressed
- Repo / milestone: clearance-hub (run roots) / PROGRESS row 20 (raised by Lane A on #60, comment 7464566291)
- What deviates: decision 28 recompresses episode videos after recording. AMP1's campaign videos (about 4.9 GB) are not recompressed.
- Why: the recompression job expects the folder layout of pi0.5 and FLUX 3 Action, not AMP1's, so it needs adapting first, and the analysis reads these run folders until the Monday 18:00 freeze.
- Impact: about 2 to 3 GB of team storage not freed. Lane D's labels and measures do not read the videos.
- Follow-up: the owner ruled on 2026-12-06 ([hub #60 comment 7468886618](https://github.com/BenjiFazaeli/clearance-hub/issues/60#issuecomment-7468886618)): recompress after the Monday 18:00 freeze with `ops/video_recompress.sbatch`, with the swap after the owner approves the checks.

## 2026-12-07: The storage floor held B2's queue for about six hours
- Repo / milestone: clearance-hub (run roots, `coord/storage_ledger.tsv`) / PROGRESS row 26 (reported by SummerDrinks, [hub #61, 10:45 EST](https://github.com/BenjiFazaeli/clearance-hub/issues/61))
- What deviates: under the extension of December 6, B2 could submit until 06:00. From about 05:10 its launcher refused every cell, because the share's free space (56 GB) was below the 100 GB floor.
- Why: free space fell from about 119 to 56 GB between 04:29 and 04:49 EST, with no large new file found in the team's folders or in the other teams' folders readable from our accounts; the share's server address also changed overnight. It looks like a change on the storage side; not confirmed.
- Impact: B2's P5 cells (E11, E12) waited until the owner lowered the floor to 10 GB (DECISION of December 7, about 11:20 EST). B2 then submitted 40 batches between 11:42 and 13:00; free space was 29 GB at 14:43.
- Follow-up: ask the storage admins about the drop of 04:29 to 04:49 after the deadline.

## 2026-12-07: AMP1's C1 top-up never ran
- Repo / milestone: clearance-hub (run roots) / PROGRESS row 20 (Lane A, [hub #60 comments 7482732781 and 7492075477](https://github.com/BenjiFazaeli/clearance-hub/issues/60#issuecomment-7492075477))
- What deviates: the owner's DECISION of December 6, 20:00 EST (item 3) tops AMP1's C1 cells up from 5 to 10 episodes per cell. No top-up episode ran.
- Why: the Ripple server never got an H200, in the round of December 6 (7601157, waiting until 07:56) or in the resubmission of December 7, 11:23 (7617966, waiting until 13:30). The deadline jobs cancelled every episode job while it was still pending, and the stop jobs cleared the servers.
- Impact: AMP1's C1 stays at 5 episodes per cell, as in the interim analysis. Its result stands with that n.
- Follow-up: none before the deadline.
