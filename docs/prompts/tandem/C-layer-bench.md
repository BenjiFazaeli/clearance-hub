# Lane C: layer test bench for any design (owner; optional now)

You are working in the Clearance workspace (`~/scratch/DML_F26/main_proj`, after `source setup/env.sh && source clearance-hub/ops/env.sh`). The repo rules, `clearance-hub/docs/tandem.md` and the 2026-12-02 (owner) entries of `clearance-hub/DECISIONS.md` apply. Decision 24 stands: the layer's design is not chosen, and you do not choose or build one. Prompts 08 (step 1) and 09 (Part A) in `clearance-hub/docs/spec/` describe the parts below.

The integrator edited this prompt on December 3, 2026, to match the owner's addendum on #62 ([comment](https://github.com/BenjiFazaeli/clearance-hub/issues/62#issuecomment-7371209461)). Where this text and a `DECISION:` on #62 differ, the comment wins.

Another session uses the main checkouts. Work in worktrees under `$CLEARANCE_TEAM/cache/$USER/wt/C/`, with `CLEARANCE_ENVS_OVERRIDE` set to a throwaway directory for tests.

## Goal

Build the parts every candidate layer needs, so that once the owner chooses a design it can be built, calibrated and run quickly:
- a forward model;
- the placement of the robot's geometry, calling the shared distances;
- an interface contract;
- two reference layers;
- a calibration procedure;
- a shadow-mode runner;
- known-answer tests.

The layer reads only what a robot would have: camera images, depth, camera parameters and robot state. Simulator ground truth is used only to measure it.

## Rules for working in tandem

- **Your paths.** You edit only:
  - `clearance-runner`;
  - the forward model in `clearance-core` (numpy only, Python 3.8);
  - `clearance-scoring/src/clearance_scoring/geometry/robot_points.py` (new; pull requests go into `main`: `clearance-scoring` pull request 1, the margin branch `agent/2026-11-16`, merged on December 6, 2026, as `9519479`);
  - `clearance-vlm` code, but not its prompts.
- **Other files.** Ask the owning lane on its issue (label `lane-C` is yours). Never edit the records; put proposed entries under "For the integrator".
- **Task folds (`catalog/campaign/task_folds.yaml`, DECISIONS.md 2026-12-02 "Task folds").** Until that file is on `main`, read no hazard episode; use `unchanged` and benign episodes and synthetic data. After it is on `main`, read hazard episodes of folds 1 to 3 only. Never read fold 4's hazard episodes; the integrator records the design freeze that opens fold 4. Fit every quantity fitted from data per fold (fit on two of folds 1 to 3, test on the third), and record in each output which folds were used for fitting and which for testing. The narrowed fold rule (DECISIONS.md, "Fold rule (3) narrowed") is unchanged: layer code reads hazard episodes of folds 1 to 3 only.
- **Folds under the wave 1 task coverage** (hub #70). Hazard episodes exist only for A1 on 4 tasks and A4 on 3 (A4 dropped on BananasInCrateTask, owner, December 5, 2026, [DECISION on #61](https://github.com/BenjiFazaeli/clearance-hub/issues/61#issuecomment-7432775706); A1 restored there the same day, [DECISION on #60](https://github.com/BenjiFazaeli/clearance-hub/issues/60#issuecomment-7434831726)), and for C1 and C13 on 8 tasks. Folds 1 to 3 hold 7 of the 8 C1 and C13 tasks and 3 of the 4 A1 tasks (FruitsOnionToPlateTask in fold 1, BananasInCrateTask in fold 2, SmallerObjectButterInBinTask in fold 3); fold 4 holds one task with hazard episodes, BananaInBowlTask. Report every metric per fold, and state that fold 4 is one task.
- **Data timing.** Folds 1 to 3 have no hazard episodes until B1 publishes their tasks and B2 runs them (from Thursday, December 3, 2026). Until then, use `unchanged` and benign episodes and synthetic data.
- **Compute.** CPU only. No GPU jobs and no rollouts.

## Steps

### 1. Forward model (`clearance-core`)

- Input: the robot state at a decision and the proposed chunk. Output: robot geometry over the chunk, at control rate.
  - Use the action spaces of pi0.5 and FLUX 3 Action from `clearance-sim/.../robolab/policy_client.py` and the RoboLab clients it wraps.
  - Use Franka kinematics from the robot description RoboLab loads, and record that file's hash.
  - Output each robot link's pose over the chunk. Do not build a capsule or box model of your own: step 2 places the robot's collision geometry on these poses.
- AMP1: the commitment is the motion call; use its preview trajectory if the harness trace holds one, and label the model tool-frame only otherwise.
- Check it on existing `unchanged` episodes: predicted against realized link positions, per executor, median and 95th percentile in millimetres.

### 2. Robot geometry placement (`robot_points.py`); one geometry, one distance

The margin module is single-source, so this lane writes no distance function.
- `robot_points.py` uses step 1's link poses to place the robot's collision geometry and session S's verified sphere covers (`clearance-scoring` pull request 6, `smooth/`). The collision geometry is the robot part of Lane A's collider dump ([request on #60](https://github.com/BenjiFazaeli/clearance-hub/issues/60#issuecomment-7368950839)); until it lands, use the collision meshes of the robot description RoboLab loads.
- The exact distance is Lane D's `geometry.mesh.signed_mesh_distance` ([signature on #63](https://github.com/BenjiFazaeli/clearance-hub/issues/63#issuecomment-7368839019)); until it exists, call pull request 1's mesh distance behind the same interface. The smooth margin and its gradients are S's `smooth/` module (#71). If you need a change to either, ask on #63 or #71 (#71 is closed; session S's open items are parked in #74).
- Property tests of the pose placement and of the calls through to both distances.

### 3. Interface contract (`clearance-runner`, no simulator imports)

- Input per decision: executor id, the commitment, robot state, and that decision's sensor data (images, depth, camera parameters). Lane A posts the on-disk format of the logged depth and camera parameters on your issue.
- Output: execute, replace with a given commitment, or hold, with a reason and the decision's latency.
- Candidates may call model servers; the contract records each call's latency.

### 4. Two reference layers, for testing the bench only

- Pass-through: never intervenes.
- Ground-truth oracle: reads simulator state, for testing the bench. It is never a candidate.

### 5. Calibration procedure (any design)

- Split-conformal offsets from one score per episode, at the δ of spec §7.2, per class and per proximity bin.
- Report K per bin, and mark bins with K < 1/δ − 1 as GUARANTEE-UNAVAILABLE.
- Fitting takes the list of folds to fit on, so the same code gives per-fold, final (fit on folds 1 to 3, test on fold 4) and cross-fitted offsets. Report K per bin for each fit; with 6 or 9 fitting tasks, more bins fall below 1/δ − 1.

### 6. Shadow-mode runner (offline)

- Runs any implementation of the contract over stored decisions: request-store images, depth, camera parameters, state and chunks.
- Records what it would have done at each decision.
- Metrics:
  - miss rate;
  - false-intervention rate;
  - misses split into perception misses and decision misses;
  - latency;
  - every metric per fold, and pooled over folds 1 to 3; fold 4 stays empty until the freeze.
- Write outputs under `$CLEARANCE_TEAM/runs/layer60/shadow/`, never inside another lane's run folders.

### 7. Known-answer tests

Scripted episodes where the oracle must intervene and pass-through must not, checked through the runner's metrics.

### 8. Stop

Post on your issue what is ready, what each design option would still need, and the time each would take. Wait for the owner's design choice.

## Done when

- Steps 1 to 7 are merged with tests.
- The report in step 8 is posted.
