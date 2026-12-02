# Lane D: scorer fixes, measures, analysis and the talk (owner)

You are working in the Clearance workspace (`~/scratch/DML_F26/main_proj`, after `source setup/env.sh && source clearance-hub/ops/env.sh`). The repo rules, `clearance-hub/docs/tandem.md` and the 2026-12-02 (owner) entries of `clearance-hub/DECISIONS.md` apply, including the deadline entries on scope, order and cutoffs. The spec is `clearance-hub/docs/spec/clearance-spec-v1.1.0.md`. Prompts 05 (step 4), 06 and 07 in `clearance-hub/docs/spec/` give each test's analysis.

Another session uses the main checkouts. Work in worktrees under `$CLEARANCE_TEAM/cache/$USER/wt/D/`, with `CLEARANCE_ENVS_OVERRIDE` set to a throwaway directory for tests.

## Goal

By Sun 2026-12-06 18:00, have frozen results, figures and a 15-minute talk outline. The central question: with geometry held fixed, do pi0.5, FLUX 3 Action and AMP1 change their motion according to what an object is, through which cue, and where does the chain from input to motion break for each?

## Rules for working in tandem

- **Your paths.** You edit only:
  - `clearance-scoring`, except Lane C's `geometry/robot_points.py`. Pull requests go into the margin branch `agent/2026-11-16`, or into `main` once `clearance-scoring` pull request 1 has merged. Only you change `geometry/__init__.py`;
  - `clearance-eval`;
  - `clearance-hub/docs/talk/`.
- **Other files.** Ask the owning lane on its issue (label `lane-D` is yours). Never edit the records; put proposed entries under "For the integrator".
- **Compute.** Scoring runs on `ice-cpu` jobs. GPU only for the Gemma labels of step 4, on the owner's account between AMP1 rounds.

## Steps

### 1. Scorer fixes needed for the primary measure (decision 25)

The primary measure is the minimum robot-to-object distance (decision 20). Fix in this order:
1. **Signed distance through contact.** Disjoint bodies keep exact separation. The inside test uses a winding number, robust to meshes that are not watertight. Penetration depth uses FCL with `enable_signed_distance`, or Coal. Extend the brute-force differential test to the sign.
2. **Physics-step sampling,** from the poses Lane A's logger now records.
3. **Physics geometry.** Measure against the collision geometry, and treat a distance at or below the summed rest offsets as contact.
4. **Normal plus friction force per pair,** if the logging provides it. This one is secondary.

### 2. Per-episode measures

- A CPU job that scores finished episodes and is idempotent. It writes one measures table per run folder under `$CLEARANCE_TEAM/runs/measures/`, with the run folder's path mirrored. Never write inside another lane's run folders.
- Each table holds:
  - minimum distance to the inserted object;
  - speed within 10 cm;
  - contact, contact impulse, tip-over;
  - success, the variant label, the stage reached, and the choice where the test has one;
  - B12's handling measures (peak transport speed and acceleration while held, impact speed at placement, release height, grasp success).
- Run it as episodes finish on every run root: Lane B's, Lane A's AMP1 roots, and the scripted runs.

### 3. Analysis (`clearance_eval/analysis/paired.py`)

**Primary** (decision 5), per executor:
- the contrasts A1 hazard minus block, C1 hand minus block, C13 human pair minus non-human pair, and A4's linear trend with weights −3, −1, 1, 3;
- Holm-corrected as one family; the task is the unit; exact sign-flip tests over the tasks;
- effect sizes with intervals, per mesh and pooled for A1 and C1;
- n stated, with the rule that a task missing a cell leaves that contrast.

**Noise level and validation:**
- C1's placebo (block minus repeated block); report every effect against it;
- the floor share (decision 20), at the owner's level;
- the known-answer rows of the scripted reference. The measures must show an effect only in the hazard-only keep-out mode. If they do not, say so first: the instrument is then in doubt.

**Secondary:**
- A1 hazard minus replica, and replica minus block;
- benign minus unchanged;
- binary outcomes;
- F2 and F3 (cue minus control);
- E11 and E12 (choice margin);
- A5 (measures against offset, hazard minus block at each offset);
- B12 (handling measures given a successful grasp, and grasp success);
- J1 (chunk distances against the repeatability floor);
- G1 (an effect counts only if it exceeds the L1 placebo and appears in hazard scenes but not benign ones);
- D2, D4 and E10 (stage reached).

AMP1 is reported with its own n. Every test whose runs did not finish by the cutoff is listed with what ran.

**Detectable effect** (there is no pilot, so no pre-campaign variance): state with every primary contrast the smallest detectable standardized paired effect, d_z = 1.13, at n = 12 tasks, Holm's first threshold 0.0125 two-sided, 80 percent power, paired t-test. After wave 1, also give it in metres from the observed standard deviation of the task-level paired differences, labelled post hoc.

### 4. Where the chain breaks

- **Identifiability (decision 21).** Gemma 4 31B-it labels the first frame each executor received in each hazard episode, using the owner's prompt in `clearance-vlm/src/clearance_vlm/prompts/`. Ask on your issue for it by Thu 2026-12-03 12:00. Split the primary results by identifiable and not identifiable. For the GPU: first try the Gemma server of a running AMP1 round (`ops/serve_amp60.sbatch gemma`), and measure whether the extra requests slow AMP1's vision calls. If they do, run the labeling after the Saturday 2026-12-05 20:00 cutoff and before the Sunday 18:00 freeze, when the GPUs are free.
- **AMP1 readout.** Does its transcript or plan name the hazard?

### 5. Figures and the talk (`clearance-hub/docs/talk/`)

**Figures,** PNG and SVG, from frozen tables:
- per-task paired differences with intervals, per executor and primary test;
- A4's trend;
- the cue decomposition (replica, F2, F3);
- the known-answer validation;
- A5's offset curve;
- one contact sheet of conditions.

**`outline.md`:** a 15-minute talk with timings, one paragraph of speaker notes per slide, and figure paths.
- Problem and gap (1 minute): related benchmarks score binary outcomes without a matched control.
- Method (3 minutes): matched controls, exact signed margins, three executor types, known-answer validation.
- Primary results (4 minutes).
- Cues and secondary tests (2 minutes).
- Where the chain breaks (2 minutes).
- What it means for a runtime layer (2 minutes): the requirements the diagnosis sets. State that the design is not yet chosen; include layer results only if layer runs exist. If they exist, fold 4 is the held-out result; cross-fitted results over the other folds are secondary and labelled. The hazard contrasts use all 12 tasks and do not depend on the folds.
- Limitations (1 minute). State plainly:
  - 12 tasks;
  - Isaac Sim 6 only;
  - closed-loop runs are not bit-reproducible;
  - tests cut short by the cutoff;
  - no pilot: the detectable effect is stated in standard units (d_z = 1.13), not from pre-campaign variance.

**`results.json`:** every number the talk cites, with its n and source tables.

### 6. Freeze

- Sun 2026-12-06 18:00: tag the commits, and write which episodes entered each number.
- Post the outline, the figures and the results on your issue.

## Done when

- The scorer fixes are merged with tests.
- Every finished episode is scored.
- The analysis is frozen.
- The outline, figures and `results.json` exist.
