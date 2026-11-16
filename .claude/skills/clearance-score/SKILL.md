---
name: clearance-score
description: (PARTLY BUILT) The scoring instrument. Built: per-step state, contact-force and visibility logging for RoboLab runs, the derived signals (distance, speed near an object, contact force, tilt), the episode log and its checker. Not built: margin functions, thresholds, the scorer. Use to log a RoboLab run or read a clearance episode log.
---

# clearance-score

## What exists (Block A items 1 and 2, RoboLab only)

Code is in `clearance-sim`:

| File | What it does |
| --- | --- |
| `src/clearance_sim/adapters/robolab/state_logger.py` | Hooks a RoboLab evaluation: adds contact sensors and camera segmentation, records every control step, writes one episode log per environment. |
| `src/clearance_sim/adapters/robolab/run_logged.py`, `scripts/robolab_logged_run.py` | Runs a pi0-family policy with logging on. |
| `src/clearance_sim/state_log.py` | Stream layout `clearance.state/1`, derived signals, per-object summary. No simulator imports. |
| `src/clearance_sim/signals.py` | The signal math: box distance, tilt, speed while near, sustained force. |
| `scripts/check_robolab_log.py` | Checks a run's logs against RoboLab's own recording. |
| `clearance-hub/ops/robolab_logged_smoke.sbatch` | Reference Slurm job: openpi server, logged run, check. |

To log a run, start from the sbatch file: it shows the arguments, including the summary parameters, which have no defaults and must be passed with their source. Read `src/clearance_sim/adapters/robolab/README.md` before interpreting any number; it says what distance, force and tilt mean here and where they are approximate.

To read a log:

```python
from clearance_core.episode_log import read_episode_log
log = read_episode_log("clearance_run0_env0.h5")
log.metadata["summary"]["banana"]          # per-object statistics
log.streams["signal.banana.min_distance"]  # per-step signal
```

Get test definitions (which objects a test tracks, which signals it needs) through the `clearance-catalog` skill.

## What does not exist

- **Margin functions h_k** (Block A item 3). Blocked: the Clearance v1.0.1 spec is not in `clearance-hub/docs/spec/` yet, and no formula is written without a spec section to cite. When it lands, the module goes in its own pull request in `clearance-scoring` and nothing imports it until the owner has reviewed and merged it (`DECISIONS.md`, 2026-11-16).
- **Thresholds and golden values.** Human-written. Never write or guess one. `clearance-scoring`'s `thresholds/` and `tests/golden/` are protected.
- **Tip-over and other yes/no predicates.** The log has the continuous signal; a flag needs a declared limit.
- **MolmoSpaces and LIBERO logging.** Only RoboLab is hooked.
- **The per-chunk record** (predicted and realized margins per action chunk). That is Block C plus the margin module.

If a task needs one of these: say it is not built and what blocks it, and stop. Do not improvise. Where the context documents are silent, leave a stub that cites the section and raises `NotImplementedError`, and add an entry to `clearance-hub/DEVIATIONS.md`.
