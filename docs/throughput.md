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
| MolmoAct2 sweep, two jobs on one A100 server, 300 s tasks (4500 steps) | 7141985, 7142548 | 10 each | | | | 2.0 to 2.2 s per step all told; 2 h 28 min for the first task |
| FLUX 3 Action sweep, two jobs on one server, 300 s tasks | 7142857, 7143178 | 10 each | | | | 1.6 and 2.1 s per step all told |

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
- All three executors run this shape: single-GPU simulator jobs against shared servers. A
  MolmoAct2 server carries two jobs, a FLUX 3 Action server three, a pi0.5 server six.
  MolmoAct2 and FLUX 3 Action batches are packed to 240 s of horizon
  (`catalog/baselines/robolab_batches_240.txt`, 46 lines) because their steps are slower;
  each job asks for 190 minutes. A line of one 300 s task only just fits that at 2.0 to
  2.2 s per step, so a rerun of such a line asks for 240.
- A server job lasts 8 hours and stops taking new jobs 270 minutes after it announced
  (`CLEARANCE_ACCEPT_MINUTES`), so every job attached to it ends before it does. Under the cap
  a server therefore costs about 400 GPU-minutes on average (itself, plus its successor's
  overlap), as much as three to four simulator jobs. Three servers and seven simulators is
  about what 1920 GPU-minutes hold; a fourth server leaves room for two simulators.
- **The feeder** (`ops/sweep_feeder.sbatch`, a CPU job; rules in `src/clearance_hub/feeder.py`,
  numbers in `ops/sweep_feeder.yaml`) keeps the sweeps going with no session open. Every five
  minutes it reads the queue, each sweep's finished tasks and the announced servers, and
  queues what is needed next: the next batch lines up to what the open servers carry, a new
  server 30 minutes before one stops taking jobs, a rerun of a line's unfinished tasks. It
  counts the GPU-minutes of everything running, of every pending job that could start (so a
  job queued by hand keeps its room) and of what it submits, and stays under the cap. It
  exists because a sweep cannot be queued whole (50 submitted jobs per user) and a job that
  starts without a server wastes its GPU. It was checked on a compute node before use (job
  7145002: same plan as from a session, both servers reachable, and a job submitted from
  inside the job ran with its own resources).
- Any other GPU job of the same user counts against the cap. A 10-hour OnDemand session with
  one GPU is 600 GPU-minutes at its start; a 2-hour commander server on four H200s is 480.
- The pod shape (one heterogeneous job = two simulators and their server; `ops/submit_pod.sh`,
  `ops/robolab_baseline_pod.sh`, `ops/pod_driver.sbatch`) was set aside: its first real job
  (7140161) stayed pending over two hours, because it needs three GPUs on separate nodes in one
  scheduler pass. The scripts remain, untested on GPUs.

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

## Isaac Sim 6.0.1 (measured 2026-11-19)

Policy-free simulator benchmark (`$CLEARANCE_TEAM/cache/mfazaeli3/probes/sim_bench.py`:
BananaInBowlTask, 10 environments, clearance logging on every rigid object, hold action,
150 timed steps after warm-up). Isaac 6 runs are `envs/robolab60` (Isaac Lab 3.0.0b2.post1,
RoboLab `isaac60` extra, same pinned checkout) with NGX bound and DLSS Quality, the render
settings of the isaac60 baseline jobs. Jobs 7172955 (rtx_6000), 7172956 (L40S), 7173570
(Blackwell MIG), 7173571 (L40S, two processes).

| Stack, GPU | 2 cameras (ms/step) | 3 cameras (ms/step) | Peak GPU (GiB, 2/3 cam) |
| --- | --- | --- | --- |
| Isaac 5, rtx_6000 | 590 | 709 | 18.5 / 21.6 |
| Isaac 6, rtx_6000 | 882 | 1069 | 16.0 / 19.8 |
| Isaac 6, L40S | 264 | 301 | 17.2 / 20.8 |
| Isaac 6, MIG 2g.48gb (ice-bw-gpu) | 287 | | |
| Isaac 6, L40S, two processes at once | 482 each | | 34.7 together |

1. **The Isaac 6 stack is about 1.5 times slower than Isaac 5 on the same GPU** (882 against
   590 ms on one rtx_6000): Kit 6 renders with its real-time path tracer, which costs more
   than 5.0's RaytracedLighting. The Isaac 6 speedup is the hardware it unlocks, not the
   software. There is no reason to move the Isaac 5 executors (pi0.5, AMP1) off the
   rtx_6000 nodes.
2. **Isaac 6 renders on the Blackwell MIG slices**, where Isaac 5 hung in an endless
   viewport-creation loop. Kit 107 matched GPUs by physical UUID while Vulkan reports the
   MIG instance UUID; Kit 110 fixed the mismatch (isaac-sim/IsaacSim issue 794), and the
   plain `2g.48gb` profile sufficed, no `+gfx`. The container must get
   `CUDA_VISIBLE_DEVICES=<MIG UUID>` (probe `probes/mig60_probe.sbatch`; the unset variant
   was not reached). A slice is as fast as a whole L40S here (287 against 264 ms), and
   ice-bw-gpu has 4 nodes of 16 slices.
3. **Isaac 6 on L40S is not CPU-bound.** One process used 1.2 CPUs of 6 (Isaac 5 used 6.0
   of 6), and capping Kit's tasking threads at 6 changed nothing (262 against 264 ms). The
   two-process slowdown (482 against 264 ms each) is GPU contention.
4. **Two simulators fit one 46 GB L40S** (34.7 GiB peak together) at 1.83 times the
   per-process step time. Policy-free that is only 9 percent more steps per GPU-minute, but
   a MolmoAct2 job spends most of each step waiting on its server (about 0.9 s inference
   against 0.3 s env step), so two interleaved simulators project to roughly 1.7 times the
   episodes per GPU-minute. The deciding test is a packed MolmoAct2 pair against its
   single-process baseline60 results.

### Packing pilot: two MolmoAct2 simulators on one A40 (2026-11-19)

Held job 7175788 (A40, 12 CPUs), MolmoAct2 server on an H100 (job 7179551), Isaac 6 with NGX
and DLSS Quality, 10 environments per simulator, clearance logging on. `CLEARANCE_SIMS_PER_GPU=2`
ran BananaInBowlTask and MustardInLeftBinTask at once (warm shader cache), then MustardInLeftBinTask
alone on the same GPU against the same server. Means of the per-episode timing blocks:

| Run | env step (ms) | inference (ms) | video (ms) | step total (ms) | success |
| --- | --- | --- | --- | --- | --- |
| Mustard, solo | 585 | 240 | 32 | 857 | 8/10 |
| Mustard, packed (Banana running the whole time) | 1008 | 375 | 51 | 1433 | 10/10 |
| Banana, packed | 709 | 228 | 28 | 965 | 7/10 |

1. **Packing gains 1.20 times the episodes per simulator GPU-minute** (2 x 857 / 1433), not the
   1.7 projected. The env step slows 1.72 times (the A40 is rendering-bound, so there is little idle
   GPU time to fill) and inference 1.56 times (both simulators' ten-request bursts queue at the one
   server). Each packed job takes 1.67 times longer, so its time limit, and its cap cost, grow
   with it: the cap gain is the same 1.2.
2. **Outcomes and checks are unaffected**: every half passed `check_robolab_log.py`, and success
   (Banana 6 and 7 of 10 packed, 7 single-process; Mustard 7 and 10 packed, 8 solo) stays within
   the renderer's run-to-run spread.
3. **Memory**: 34.0 GiB peak for the warm pair on a 46 GB card, but the first run on a GPU type
   compiles shaders and peaked at 45.5 GiB (attempt 1). Run a GPU type's first job solo.
4. Not measured: an L40S, where the env step is 1.8 times faster and the server wait a larger
   share of each step, so packing may gain more there. FLUX (three cameras, about 27 GB per
   simulator in production) does not fit twice on 46 GB.

Packing stays an option (`ops/robolab60_baseline.sbatch` on the isaac60 branch), not the default;
it is worth its 1.67 times longer jobs mainly when Isaac-capable GPUs are the queue bottleneck,
since it halves the GPUs a pair of simulators needs.

### Closed-loop runs on the Blackwell MIG slices (2026-11-19)

Both Isaac 6 executors ran their production closed-loop job on one `MIG 2g.48gb` slice
(holder job 7180466, 6 CPUs), against servers on one held H100 (7180467), with
`ops/robolab60_baseline.sbatch` passing the slice's MIG UUID into the container (isaac60 commit
`9e838c6`). Per-step means over the 10 episodes of each task:

| Run | Tasks | env step (ms) | inference (ms) | success | checks |
| --- | --- | --- | --- | --- | --- |
| MolmoAct2 on MIG (7180466mig_molmo) | Banana, MustardLeft | 351, 336 | 374, 320 | 8/10, 8/10 | PASS |
| MolmoAct2 on L40S (7170897, rtx_6000 server) | Banana, MustardLeft | 317, 315 | 912, 764 | 7/10, 8/10 | PASS |
| FLUX on MIG (7180466mig_flux) | BowlStackLR, MustardRight | 437, 377 | 413, 422 | 10/10, 10/10 | PASS |
| FLUX on L40S (7172088_e2e) | BowlStackLR, MustardRight | 374, 354 | 457, 335 | 10/10, 10/10 | PASS |

A slice simulates at 92 to 83 percent of a whole L40S (env step 8 to 17 percent slower), success
rates match the references, and every `check_robolab_log.py` group passes. The inference columns
differ with the server GPU, not the slice. Peaks: MolmoAct2 21.7 GiB, FLUX 27.1 GiB of the
slice's 48 GB. The ice-bw-gpu nodes carry 64 such slices (4 nodes x 16), so MIG is a production
option for the Isaac 6 sweeps when the L40S/A40 queue is the bottleneck:

    sbatch -p ice-bw-gpu --gres=gpu:1 --constraint=gpu-rtxpro-blackwell ... robolab60_baseline.sbatch
