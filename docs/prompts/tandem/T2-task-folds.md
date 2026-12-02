# T2: replace the 8/4 task split with four stratified task folds (owner's account, one session)

You are working in the Clearance workspace (`~/scratch/DML_F26/main_proj`, after `source setup/env.sh && source clearance-hub/ops/env.sh`). The repo rules and `clearance-hub/docs/tandem.md` apply. You act as the integrator for this one change, on `clearance-hub` pull request #67 (branch `agent/2026-12-02-T-records`), before it merges.

"Fold" in this prompt means one of four groups of campaign tasks. It is unrelated to the integrator fold of prompt T1.

## Goal

The owner replaces the 8 calibration / 4 held-out task split (decision 22) with four folds of three tasks, stratified by goal type. You write the draw script, a test, the records and the prompt changes, push them, and only then run the script and publish its output. The owner writes the result into the catalog by hand.

## Rules

- **Pre-registration.** The seed, the strata, their order and the dealing rule below are fixed now. Commit and push the script before anything computes the folds: do not run the script, its test or any code that calls `draw()` before the push. After the push, never change them, and never draw again with other values.
- **The owner writes the folds file.** Never write `catalog/campaign/task_folds.yaml` and never edit `catalog/campaign/tasks.yaml`.
- **No hazard data.** Read no hazard episode. Nothing in this change needs one.
- **Records.** Do not edit `DECISIONS.md` entries that are already on `main`. Replace only the unmerged entry named in step 4.
- **Do not merge #67.** The owner merges it.
- **One writer.** If a T1 fold session is running, or #67 has merged or closed, stop and tell the owner.

## Steps

### 1. Read and check

- Read `CLAUDE.md`, `docs/tandem.md`, the 2026-12-02 entries of `DECISIONS.md` on #67's branch, `scripts/draw_task_split.py`, `catalog/campaign/tasks.yaml`, and the three prompts to change: `docs/prompts/tandem/C-layer-bench.md`, `D-scoring-analysis-talk.md`, `T1-fold.md`.
- `git fetch origin`. The branch head is `79a641b` unless the owner or T0 added commits; read any new commits first.
- Work in a worktree of the branch under `$CLEARANCE_TEAM/cache/$USER/wt/T/task-folds`, and test there as `docs/tandem.md` rule 4 says (`CLEARANCE_ENVS_OVERRIDE` set to a throwaway directory). Do not switch branches in the main hub checkout.
- Check that `tasks.yaml` holds exactly the 12 tasks in the strata below. If it does not, stop and tell the owner: the strata need the owner's change.

### 2. The draw script (write it; do not run it)

- `git rm scripts/draw_task_split.py`. It was never merged and its draw is withdrawn.
- New `scripts/draw_task_folds.py`. Implement exactly this:

```python
SEED = 20261202
N_FOLDS = 4
FINAL_FOLD = 4
# Ordered. Membership from each task's RoboLab success condition:
# object_in_container (bin or crate), object_in_container (bowl) or object_on_top (plate),
# object_on_top (another object), object_outside_of (container).
STRATA = {
    "in_bin_or_crate": [
        "BananasInBinThreeTotalTask", "BananasInCrateTask", "MustardInRightBinTask",
        "RubiksCubesInBinTask", "SmallerObjectButterInBinTask",
    ],
    "in_bowl_or_on_plate": [
        "BananaInBowlTask", "RubiksCubeOrBananaTask", "FruitsOnPlate3Task", "FruitsOnionToPlateTask",
    ],
    "on_top_of_object": ["ButterAboveRaisinTask", "MustardAboveRaisinTask"],
    "out_of_container": ["TakeMeasuringSpoonOutTask"],
}

def key(text: str) -> str:
    return hashlib.sha256(f"{SEED}:{text}".encode()).hexdigest()

def draw(tasks: list[str]) -> dict[int, list[str]]:
    # tasks: the task names in catalog/campaign/tasks.yaml
    # 1. The strata must hold exactly `tasks`, each once; otherwise raise ValueError.
    # 2. Order: strata in the order above; within a stratum, sorted by key(task).
    # 3. Deal: the i-th task of that order goes to group i % N_FOLDS.
    # 4. Fold numbers: sort the groups g = 0..3 by key(f"fold:{g}"); the first is fold 1.
    # 5. Return {fold: sorted(tasks in that fold)} for folds 1..4.
    # 6. Raise ValueError unless every fold holds 3 tasks and no fold holds more than
    #    ceil(len(stratum) / N_FOLDS) tasks of any stratum.
```

- Command line: `python3 scripts/draw_task_folds.py [--tasks catalog/campaign/tasks.yaml]`. It writes no file. It prints:
  - every task's key;
  - one table row per fold: fold number, task, stratum, `episode_length_s`, and the lowest of its `baseline_successes` across the executors (for reading only; the folds are never changed because of it);
  - the YAML block below, filled in.
- The docstring states the pre-registration rule and that the owner writes the file by hand.

The YAML block it prints (the content of `catalog/campaign/task_folds.yaml`):

```yaml
# Task folds (decision 22, narrowed 2026-12-02). Written by the owner by hand from the output of
# scripts/draw_task_folds.py. No session edits this file. The folds are never redrawn.
layout: clearance.task_folds/1
drawn: '2026-12-02'
script: scripts/draw_task_folds.py
seed: 20261202
final_fold: 4
strata:
  in_bin_or_crate: [...]
  in_bowl_or_on_plate: [...]
  on_top_of_object: [...]
  out_of_container: [...]
folds:
  1: [...]
  2: [...]
  3: [...]
  4: [...]
```

### 3. The test (`tests/test_task_folds.py`)

- Against the real `tasks.yaml`: four folds of three; disjoint; their union is the 12 tasks; the stratum limit holds; two calls return the same folds.
- Unknown or missing task names raise `ValueError` (use made-up lists, not the real draw).
- If `catalog/campaign/task_folds.yaml` exists: `layout`, `seed`, `final_fold`, `strata` and `folds` equal the script's values. Otherwise skip, with a reason naming the file.
- Assert no specific fold membership. Print nothing that shows it.

### 4. Records and prompts

- **`DECISIONS.md`.** Replace the unmerged entry that starts "2026-12-02 (owner): Task split (decision 22) drawn now" with:

> - 2026-12-02 (owner): Task folds replace the 8/4 task split (narrows the 2026-12-02 entry for decision 22). `scripts/draw_task_folds.py` divides the 12 campaign tasks into four folds of three. Its seed (20261202), strata and dealing rule were fixed in the script and pushed before it ran. Strata, by each task's RoboLab success condition: into a bin or crate (5 tasks), into a bowl or onto a plate (4), on top of another object (2), out of a container (1). Within a stratum, tasks are ordered by sha256 of `20261202:<task>` and dealt to the folds in turn, so each fold holds three tasks, at least one of them a bin or crate task and one a bowl or plate task; fold numbers follow sha256 of `20261202:fold:<group>`. Rules: (1) the folds are drawn once and never redrawn; (2) all episodes of a task are in its fold; (3) layer development and the design choice use the hazard episodes of folds 1 to 3 only, and every quantity fitted from data (calibration offsets, parameters) is fitted on two of these folds and tested on the third; (4) no layer code reads fold 4's hazard episodes until the design and its settings are frozen in this file; fold 4 is then evaluated once, with quantities fitted on folds 1 to 3, and this is the held-out result; (5) after the freeze, a cross-fitted result over all four folds (fitted on three, tested on the fourth) is a secondary result and is labelled as such, because folds 1 to 3 informed the design; (6) online layer runs use fold 4's tasks first, and other folds only in cross-fitted form if compute remains. The hazard analysis uses all 12 tasks and does not depend on the folds. The folds file meets "the task split written" in the decision 23 entry. The 8/4 draw made earlier the same day is withdrawn: it was never written into the catalog, and no hazard episode existed. The folds take effect when the owner writes `catalog/campaign/task_folds.yaml` by hand. Reason: owner decision; every task is held out in one fold, so per-fold results cover every goal type, and fold 4 stays an untouched final test.

- **`docs/tandem.md`.** After the lanes table, add: "`catalog/campaign/task_folds.yaml` is written by the owner by hand. No session writes it, the integrator included."
- **`docs/prompts/tandem/C-layer-bench.md`.**
  - Replace the "Held-out data" bullet with:
    > - **Task folds (`catalog/campaign/task_folds.yaml`, DECISIONS.md 2026-12-02 "Task folds").** Until that file is on `main`, read no hazard episode; use `unchanged` and benign episodes and synthetic data. After it is on `main`, read hazard episodes of folds 1 to 3 only. Never read fold 4's hazard episodes; the integrator records the design freeze that opens fold 4. Fit every quantity fitted from data per fold (fit on two of folds 1 to 3, test on the third), and record in each output which folds were used for fitting and which for testing.
  - In step 5 (calibration procedure), add: "- Fitting takes the list of folds to fit on, so the same code gives per-fold, final (fit on folds 1 to 3, test on fold 4) and cross-fitted offsets. Report K per bin for each fit; with 6 or 9 fitting tasks, more bins fall below 1/δ − 1."
  - In step 6 (shadow-mode runner), add to the metrics: "- every metric per fold, and pooled over folds 1 to 3; fold 4 stays empty until the freeze."
- **`docs/prompts/tandem/D-scoring-analysis-talk.md`.** In step 5, extend the runtime-layer bullet after "include layer results only if layer runs exist." with: "If they exist, fold 4 is the held-out result; cross-fitted results over the other folds are secondary and labelled. The hazard contrasts use all 12 tasks and do not depend on the folds."
- **`docs/prompts/tandem/T1-fold.md`.** Extend the catalog item: "Never write `catalog/campaign/task_folds.yaml`; the owner writes it."
- Add this prompt as `docs/prompts/tandem/T2-task-folds.md`.
- Leave `T0-publish-and-records.md` unchanged: it records what T0 ran.
- `ruff check` and `ruff format --check` on the new files.

### 5. Commit and push, then test

- One commit on #67's branch: "Task folds: stratified four-fold draw script, test and records (decision 22)". Push it.
- Then run the fast tests. If a test fails because of a bug, fix the bug in a new commit. Never change `SEED`, `STRATA`, their order, `N_FOLDS`, `FINAL_FOLD` or the dealing rule. List any such fix in the PR description.

### 6. Run and publish

- Run `python3 scripts/draw_task_folds.py` at the pushed commit.
- Post its full output as a comment on #67, headed with the commit SHA it ran at.
- Edit #67's description: replace the `task_split` YAML block and its text with the folds block, and add: "The owner writes `catalog/campaign/task_folds.yaml` from this block, by the GitHub web editor on this branch or a commit from a terminal. `tests/test_task_folds.py` then checks it against the script in CI."
- Comment on the Lane C issue (#62) and the Lane D issue (#63), starting "Integrator note:" (never "DECISION:"):
  > Integrator note: four task folds replace the 8/4 task split (DECISIONS.md 2026-12-02 "Task folds", on #67). Nothing changes until #67 merges and the owner's `catalog/campaign/task_folds.yaml` is on `main`; until then, no hazard episodes. After that, Lane C reads hazard episodes of folds 1 to 3 only, fits per fold, and never reads fold 4 before the owner records the design freeze. Lane D's hazard contrasts use all 12 tasks; layer results in the talk show fold 4 as the held-out result. Updated prompts: `docs/prompts/tandem/C-layer-bench.md` and `D-scoring-analysis-talk.md`.

### 7. Report to the owner

- The pushed commit SHA, any later fix commits, and the URL of the comment with the output.
- The fold table from the output.
- The owner's remaining steps: write `catalog/campaign/task_folds.yaml` on #67's branch from the posted block; wait for CI `test`; merge #67.

## Done when

- #67's branch has the script commit pushed before the output comment, and CI `test` passes on it.
- `scripts/draw_task_split.py` is gone; `DECISIONS.md`, `docs/tandem.md` and the three prompts carry the changes above; this prompt is under `docs/prompts/tandem/`.
- The output and the YAML block are on #67; the Lane C and Lane D issues have the note.
- `catalog/campaign/task_folds.yaml` does not exist on the branch unless the owner wrote it.
