---
name: clearance-run
description: (PARTLY BUILT) Run rollouts. Built - the per-executor baseline filter on RoboLab (shared policy servers, batched logged runs, the filter table with its sanity check against published success). Not built - priority-test rollouts across scene templates and the instruction ladder, AMP1 episodes. Use to serve a policy for several RoboLab jobs, run or resume a baseline sweep, or build an executor's filter table.
---

# clearance-run

## What exists: the baseline filter (RoboLab)

Protocol (DECISIONS 2026-11-17): 10 episodes per task at L0, clearance logging on, no activation capture. A task passes at 60 percent or more; the threshold is a parameter. The 40 percent fallback column is informational only: a thin pass set stops and reports, and the owner decides.

| Piece | Where | What it does |
| --- | --- | --- |
| Shared policy server | `clearance-hub/ops/serve_policy.sbatch <pi05\|molmoact2\|flux3> [--record-dir DIR]` | Starts a clearance server on a non-Isaac GPU and announces `<host> <port>` in `$CLEARANCE_TEAM/runs/servers/<name>_<jobid>`. Requests are keyed and episode ids carry the client's job id, so several RoboLab jobs share one server. |
| Baseline job | `clearance-hub/ops/robolab_baseline.sbatch` | One rtx_6000, one Isaac process, a batch of tasks, 10 environments x 1 run each, every rigid object tracked. Runs `check_robolab_log.py` on every task. As a job array it takes line (array index + 1) of `CLEARANCE_BATCH_FILE`. `CLEARANCE_SERVER_FILE` may be a glob; the job uses one of the servers that answer. |
| Pods (MolmoAct2, FLUX 3 Action) | `clearance-hub/ops/submit_pod.sh`, `ops/robolab_baseline_pod.sh`, `ops/pod_driver.sbatch` | One heterogeneous job = two rtx_6000 simulators + their server. The driver (a CPU job) feeds a sweep's pods three at a time, stops if the first pod fails at start, records them in `runs/baseline/<policy>/pods.tsv` and builds the table. `ops/array_table.sbatch` builds the table of an array sweep. |
| Task list and batches | `clearance-hub/catalog/baselines/robolab_tasks.txt`, `robolab_batches.txt`; `scripts/baseline_batches.py` | The 120 benchmark tasks, packed into jobs by summed episode horizon. |
| Filter table | `clearance-hub/scripts/baseline_table.py`, `src/clearance_hub/baselines.py` | Reads every job folder of a sweep and writes `catalog/baselines/<executor>.yaml`: successes out of 10 per task, pass, the informational fallback column, incomplete tasks by name, and aggregate success beside the published figure. |
| Throughput | `clearance-hub/docs/throughput.md` | Measured step times, the job shape, and the time and storage projection. |

Run a sweep from the workspace root:

```bash
source clearance-hub/ops/env.sh
sbatch -p ice-gpu --gres=gpu:l40s:1 clearance-hub/ops/serve_policy.sbatch pi05 \
  --record-dir "$CLEARANCE_TEAM/runs/baseline/pi05/records"
sbatch --array=0-36%6 -t 03:00:00 -p ice-gpu --gres=gpu:rtx_6000:1 \
  --export="ALL,CLEARANCE_POLICY=pi05,CLEARANCE_SERVER_FILE=$CLEARANCE_TEAM/runs/servers/pi05_*,CLEARANCE_BATCH_FILE=$PWD/clearance-hub/catalog/baselines/robolab_batches.txt,CLEARANCE_RUN_MINUTES=170,CLEARANCE_SERVER_WAIT_MINUTES=10" \
  clearance-hub/ops/robolab_baseline.sbatch
python3 clearance-hub/scripts/baseline_table.py pi05 "$CLEARANCE_THIRD_PARTY/RoboLab/output/baseline_pi05" \
  --threshold 0.6 --fallback 0.4 --threshold-source "docs/context/05" --published 0.28 \
  --task-list clearance-hub/catalog/baselines/robolab_tasks.txt --out clearance-hub/catalog/baselines/pi05.yaml
```

Rules that bind a sweep:

- Isaac runs only on the rtx_6000 nodes; the H100 probe crashed (job 7132030). Name an NVIDIA GPU type for every server job.
- Cap an array at 6 jobs (three rtx_6000 pairs); one pair stays free for smokes. When other users hold half the rtx_6000 GPUs, free the pair with `scontrol update JobId=<array> ArrayTaskThrottle=2` and restore it afterwards.
- QOS `coc-ice` caps a user's running GPU jobs at 1920 GPU-minutes of remaining time limit, servers and OnDemand sessions included. Give every job a time limit close to its need (`clearance-hub/docs/throughput.md`).
- Every job passes its batch tag (`--clearance-batch "$SLURM_JOB_ID"`; the baseline job does) and the log check fails without it. The same task run in two jobs draws different sampling noise.
- A task counts only with exactly 10 episodes from one job. To rerun incomplete tasks, write them to a new batch file and submit again; the table takes the latest complete job.
- A large gap between aggregate success and the published figure (pi0.5 28.0 percent, FLUX 3 Action 38.3 percent, MolmoAct2 none) is a serving bug to chase, not a finding.
- Each task that enters a pass set gets a repeatability floor: `clearance-hub/ops/robolab_repeatability.sbatch` (policy-hooks skill).
- MolmoSpaces baselines are pi0.5 only, success counts without clearance logs, and marked so. LIBERO is retired.

## Not built

- Priority-test rollouts (21 tests x `defaults.template_count` scene templates x the instruction ladder, on tasks in the pass set), with per-chunk predicted and realized margins. Blocked: Block B transforms are on hold, the margin module is under review, and `python3 scripts/validate_catalog.py --strict-heldout` fails until a human fills the held-out fields.
- AMP1 episodes: no harness installed; they need an explicit episode and API budget from the owner.

If a task needs an unbuilt part: tell the user it is not built and what blocks it, and stop. Do not improvise the behaviour.
