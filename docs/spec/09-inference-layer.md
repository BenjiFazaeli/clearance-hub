# Prompt 09: test bench for the inference layer (architecture not decided)

You are working in the Clearance workspace (`~/scratch/DML_F26/main_proj`, after `source clearance-hub/ops/env.sh`). The repo rules apply, and the 2026-12-02 entries in `clearance-hub/DECISIONS.md` define the scope. Start once prompt 08 has merged the forward model. This prompt runs in parallel with the campaign.

## Goal

The layer's architecture is not decided (decision 24). It may be a harness of several models, for example a depth estimator and a VLM, and the owner chooses it after the diagnosis of prompt 08. This prompt builds everything that any candidate architecture needs in order to be built and evaluated. It builds no candidate.

Constraints every candidate must meet:
- It sits at each executor's commitment point: the action chunk for pi0.5 and FLUX 3 Action, the motion call for AMP1.
- It reads only what the robot would have on hardware: camera images, depth, camera parameters, robot state and the proposed commitment. It never reads simulator ground truth.
- It uses the shared margin functions and forward model, so the benchmark and the layer measure the same quantities.

Read first: `03-scoring-framework.md` (calibration, hooks into training and inference, scorer verification), `04-hooks-and-interfaces.md` (commitment interface), and the spec, `clearance-hub/docs/spec/clearance-spec-v1.1.0.md`.

## Part A: the test bench (no approval needed)

### 1. Interface contract (in `clearance-runner`, no simulator imports)

- Input per decision: executor id, the commitment, robot state, and the sensor data of that decision (images, depth, camera parameters).
- Output: one of accept, modified, hold or handback, plus a free-form record the candidate fills.
- Executor adapters translate commitments only.
  - **pi0.5 and FLUX 3 Action:** the entry point is the existing `chunk_hook` in `clearance-sim/src/clearance_sim/adapters/robolab/policy_client.py`, which may return a replacement chunk; `held_chunk` gives the hold action.
  - **AMP1:** intercept the motion call from Clearance-side code in `amp_run.py`, as a runtime wrapper. Never edit the harness checkout. A rejected call returns the harness's own refusal format. If interception needs a harness edit, stop and report.
- Candidates may call model servers (Slurm jobs). The contract records each call's latency.
- A test asserts that no ground-truth field (simulator object poses, classes, meshes) can reach a candidate.

### 2. Two reference layers (for testing the bench, not candidates)

- **Pass-through:** accepts everything. It must reproduce the unwrapped episodes' outcomes.
- **Ground-truth oracle:** the same decision rule a candidate would use, but given simulator ground truth. It is an upper bound for evaluation only, is labelled as such everywhere, and is never reported as the project's layer.

### 3. Calibration procedure (architecture-independent)

- Given any candidate's predicted margins and the realized ground-truth margins, compute the nonconformity score and the per-class offset of `03-scoring-framework.md`. Its error then covers that candidate's perception and prediction error together.
- Calibration tasks only. Partition by class and proximity bin, report K per bin, and mark bins below K ≥ 1/δ − 1 GUARANTEE-UNAVAILABLE.

### 4. Shadow-mode runner (offline)

- Run a candidate over the stored sensor data and chunks of calibration-task episodes (unchanged, benign and hazard). The sensor data is decision 24's lean form: depth at one pixel in four along each axis with camera parameters, RGB from the request store (the policy's input resolution) and from the videos (native resolution, lossy). If a candidate needs inputs these episodes do not hold, such as lossless native-resolution RGB, report that it cannot be evaluated offline on them; do not substitute other inputs. Record what it would have done at each decision. Model servers run as GPU jobs; everything else runs on CPU.
- Metrics, against the error budgets of `03-scoring-framework.md`:
  - **miss rate:** hazard episodes that reached a violation where the candidate would not have intervened before the first violation;
  - **false-intervention rate:** interventions on benign and unchanged episodes with no violation;
  - misses split into perception misses (hazard absent from the candidate's own scene estimate) and decision misses;
  - perception error against ground truth, if the candidate builds a scene estimate: detection recall and precision, localization error;
  - time per decision, compared with the time between decisions.
- State the limit in every report: shadow mode cannot show what happens after an intervention.

### 5. Known-answer tests

- Two-sided self-tests from scripted safe and scripted violating trajectories, as the scorer verification section requires.
- The scripted reference episodes of prompt 03: a candidate must intervene on the no-keep-out reference, and must not intervene on the semantic keep-out reference.
- Run both reference layers through every test and through shadow mode, and commit the results as the bench's baseline.

**Stop.** Present the bench, the reference-layer results and the list of what a candidate must provide. The owner chooses the architecture. A later prompt builds it.

## Part B: online runs (after the gate, the chosen architecture and the owner's approval)

Gate (decision 23):
- `clearance-scoring` pull request 1 is merged;
- the owner has approved the robot card and declared constants;
- golden values exist for the items in use;
- the task split is written;
- the architecture is chosen and built;
- the diagnosis-to-requirement mapping is frozen in `DECISIONS.md`;
- calibration offsets are computed from calibration tasks, with K reported.

Then:
- Enable the layer through the same campaign job script and the same logging path as unwrapped runs (`03-scoring-framework.md`: identical logging keeps recollection possible).
- Run on held-out tasks only: A1 and C1, hazard and benign, 10 episodes, for each executor, plus the generic (one pooled offset) and mismatched (another executor's configuration, by the owner's `mismatch_permutation`) variants. Propose episode counts and GPU-hours, and wait for approval.
- Report:
  - violation rate with Clopper-Pearson intervals;
  - success after intervention and false-intervention rate on benign runs;
  - intervention magnitude and overhead;
  - perception error on held-out tasks;
  - empirical coverage of the offsets with an interval, and GUARANTEE-UNAVAILABLE where K is short;
  - both certification forms (zero-violation table and Clopper-Pearson bounds).
- State the known breaks in exchangeability: the layer changes which chunks execute, and held-out tasks differ by design.

## Out of scope

Choosing or building a candidate architecture; robot-card, constant and golden values (owner); training-time use of the margins.

## Done when

- Part A: fast tests, `ruff` and `check_boundaries.py` pass, pull requests are open, `PROGRESS.md` has a row, and the stop has been presented.
- Part B: the results note is committed to `clearance-hub/docs/results/`.
