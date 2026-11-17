# RoboLab rollout throughput

Measured 2026-11-17, before the baseline sweeps, to fix their job shape. All runs: RoboLab
`dc338388` in the Isaac Sim 5.0.0 container on one rtx_6000 (24 GB, driver 580.178.04),
6 CPUs, pi0.5 DROID joint-position, video mode `all`.

## Measurements

"Step" is one control step of the whole vectorized run (all environments together); a run
lasts until its last episode ends, so a task with any failed episode runs to its horizon.

| Configuration | Job | Envs | Step (ms) | Per env-step (ms) | Inference per step (ms) | Run wall (s) |
| --- | --- | --- | --- | --- | --- | --- |
| No clearance logging, server on a second rtx_6000 of the node, BananaInBowlTask | 7110177 | 10 | 901 | 90 | 370 | 986 |
| Logging (2 tracked objects), server on the node, BananaInBowlTask | 7120392 | 2 | 328 | 164 | 109 | 336 |
| Logging (every rigid object), remote server, BananaInBowlTask (750-step horizon) | 7132092 | 10 | 881 | 88 | 109 | 771 |
| Same job, second task: AppleAndYogurtInBowlTask (1800-step horizon, more objects) | 7132092 | 10 | 1418 | 142 | 198 | 3037 |
| Two jobs at once on one shared pi0.5 server, BananaInBowlTask | 7133648, 7133649 | 10 each | 928, 874 | 93, 87 | 98, 95 | 795, 751 |
| MolmoAct2, server on an A40, one job, BananaInBowlTask | 7133637 | 10 | 927 | 93 | 606 | 1194 |
| FLUX 3 Action, server on an H200, one job, three cameras, BananaInBowlTask (all 10 episodes done by step 128) | 7133761 | 10 | 786 | 79 | 510 | 183 |
| MolmoAct2, two jobs at once on one H100 server, BananaInBowlTask | 7134162, 7134163 | 10 each | 640, 643 | 64 | 642, 687 | 1017, 1058 |
| FLUX 3 Action, two jobs at once on one H100 server, BananaInBowlTask (runs ended at steps 371 and 212) | 7134164, 7134165 | 10 each | 1094, 946 | 109, 95 | 254, 353 | 522, 295 |
| pi0.5 sweep, six jobs on one shared server (progress bars, first batches) | array 7134089 | 10 each | | | | 1.2 to 1.7 s per step all told |

Job 7132092 as a whole: 4233 s for 2 tasks (20 episodes), of which 3809 s inside the two
runs and 424 s outside them (container and Kit start, the two simulation starts of 23 s and
110 s, shutdown, log checks).

## Findings

1. **Clearance logging costs nothing measurable.** 881 ms per step with every rigid object
   tracked against 901 ms with no logging, same task and environment count.
2. **Ten environments per run is the efficient shape.** 88 ms per environment-step at 10
   environments against 164 ms at 2. The protocol is 10 episodes per task, so 10 environments
   in one run is also the largest layout it allows; nothing larger was tried.
3. **Batching tasks in one job amortizes the start.** Container and Kit start once per job
   (about 1 minute to the first scene); each further task still pays its own simulation start
   (23 to 110 s).
4. **A remote policy server frees the second rtx_6000.** Inference is 11 to 12 percent of a
   run's wall time, and a server on another node type (here a Blackwell RTX Pro 6000) answers
   faster than one on the node's second rtx_6000 (109 against 370 ms per step). The 8
   Isaac-capable GPUs can then all run simulators.
5. **The simulator is CPU-bound at the node's share.** CPU time over wall time was 6.0 on 6
   CPUs. The rtx_6000 nodes have 24 CPUs for 4 GPUs, so 6 per GPU is all there is; asking for
   more per job would only take them from the neighbouring GPU.
6. **Two jobs sharing one pi0.5 server do not slow each other.** Inference stayed at 95 to
   98 ms per step with two jobs against 109 ms with one.
7. **A MolmoAct2 server carries two jobs; a FLUX 3 Action server carries a few more.** MolmoAct2
   inference is about 650 ms per step (0.9 s per request), half of each job's wall time, so two
   jobs keep one H100 server busy nearly all the time. FLUX 3 Action inference was 250 to
   350 ms per step with two jobs on one H100, about a quarter of each job's time. pi0.5 is
   100 ms per step and six jobs share one server without slowing.
8. **Isaac Sim 5.0 does not run on the H100 nodes.** Probe job 7132030 (h100, driver
   615.71.09, the same driver as the l40s and a40 nodes) crashed in Kit start-up with exit
   139 after 1:46. Capacity stays at the two rtx_6000 nodes (8 GPUs). H200 and A100 nodes
   were not probed; the probe was bounded to one job.

## The GPU-time cap

QOS `coc-ice` sets `MaxTRESRunMinsPerUser gres/gpu=1920`: over a user's running jobs, GPUs x
remaining time limit may not exceed 1920 GPU-minutes (32 GPU-hours). Further jobs wait with
reason `MaxGRESRunMinsPerUser`. An OnDemand session counts, and so does every policy server.
What throttles a sweep is therefore the time limits asked for, not only the 8 GPUs: six jobs
with 8 h limits alone would be 2880. Limits are set close to need, and batches are kept
short so the limit can be short.

## Job shape for the sweeps

- One job = one rtx_6000, 6 CPUs, one Isaac process, a batch of tasks, 10 environments x 1 run
  per task, policy from a shared server (`ops/serve_policy.sbatch`, request store on).
- Batches: `scripts/baseline_batches.py` packs the 120 tasks into 37 jobs whose summed episode
  horizons are at most 300 s (`catalog/baselines/robolab_batches.txt`). At the slower measured
  rate (1.69 s per step with inference and video) a 300 s batch is 2.1 h plus about 2 minutes
  per task, so each job asks for 3 h (`CLEARANCE_RUN_MINUTES=170`).
- Concurrency: a job array capped at 6 (three rtx_6000 pairs), leaving one pair for smokes.
  Six 3 h jobs are 1080 GPU-minutes, which leaves room under the cap for one server.
- pi0.5 needs one shared server. MolmoAct2 and FLUX 3 Action run as **pods**
  (`ops/submit_pod.sh`, `ops/robolab_baseline_pod.sh`): one heterogeneous job holding two
  rtx_6000 simulators and the server they share, so a server lives exactly as long as its
  simulators and never idles or stops under a running batch. A pod's GPU time is 3 GPUs x its
  limit: three pods of 190 minutes are 1710 GPU-minutes, just under the cap, and use the same
  three rtx_6000 pairs. Their batches are packed to 240 s of horizon
  (`catalog/baselines/robolab_batches_240.txt`, 46 lines, 23 pods) because their steps are
  slower. `ops/pod_driver.sbatch`, a CPU job, feeds the pods to the queue three at a time
  (MaxSubmit is 50 and a pod is three jobs) and builds the filter table at the end.
- Any other GPU job of the same user counts against the cap. A 16-hour OnDemand session with
  one GPU is 960 GPU-minutes at its start and leaves room for one pod, not three.

## Projection for one executor (120 tasks, 1200 episodes)

The horizons of the 120 tasks sum to 10 940 s, which is 164 100 control steps if every run
goes to its horizon (an upper bound: a run stops early only when all 10 episodes succeed).

| Quantity | Basis | Upper bound |
| --- | --- | --- |
| GPU time | 1.03 to 1.69 s per step, plus about 2 min per task and 3 min per job | 52 to 82 GPU-hours |
| Wall time at 6 concurrent jobs | the same | 9 to 14 hours |
| Videos (two mp4 per episode) | 40 KB per episode-step, both tasks alike | 66 GB |
| State logs and RoboLab recording | 3.5 to 5.6 KB per episode-step | 9 GB |
| Request store (HK18) | 0.3 MB per decision (job 7120392), one decision per 8 steps | 62 GB |
| **Storage total** | | **137 GB** (under the 200 GB line; team share has 1.5 TB free) |

Episodes that end early store less, so the expected figure is lower. MolmoAct2 (15-step
chunks) and FLUX 3 Action (32-step chunks) make fewer decisions per episode, so their request
stores are smaller. Their GPU time is
about 1.5 times pi0.5's at the measured inference rates (1.6 against 1.03 s per step on
BananaInBowlTask), before any server sharing.
