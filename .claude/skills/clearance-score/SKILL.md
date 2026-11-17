---
name: clearance-score
description: (PARTLY BUILT) The scoring instrument. Built: per-step state, contact-force, visibility and mesh logging for RoboLab runs, the episode log and its checker, and the margin module (F1, F2, F8, F8s, F9, episode statistics, mesh-exact distance), which is under the owner's review and must not be imported until merged. Not built: thresholds, the scorer. Use to log a RoboLab run, read a clearance episode log, or compute the mesh-exact distance of a logged episode.
---

# clearance-score

## What exists: logging (Block A items 1 and 2, RoboLab only)

Code is in `clearance-sim`:

| File | What it does |
| --- | --- |
| `src/clearance_sim/adapters/robolab/state_logger.py` | Hooks a RoboLab evaluation: adds contact sensors and camera segmentation, records every control step, writes one episode log per environment and one geometry file (body meshes) per run. |
| `src/clearance_sim/adapters/robolab/run_logged.py`, `scripts/robolab_logged_run.py` | Runs a pi0-family policy with logging on. |
| `src/clearance_sim/state_log.py` | Stream layout `clearance.state/1`, derived signals, per-object summary. No simulator imports. |
| `src/clearance_sim/signals.py` | The signal math: box distance (the gate), tilt, sustained force. |
| `scripts/check_robolab_log.py` | Checks a run's logs against RoboLab's own recording. |
| `clearance-hub/ops/robolab_logged_smoke.sbatch` | Reference Slurm job: openpi server, logged run, check. |

To log a run, start from the sbatch file: it shows the arguments, including the summary parameters, which have no defaults and must be passed with their source. Read `src/clearance_sim/adapters/robolab/README.md` before interpreting any number; it says what distance, force and tilt mean here and where they are approximate.

To read a log:

```python
from clearance_core.episode_log import read_episode_log
log = read_episode_log("clearance_run0_env0.h5")
log.metadata["summary"]["banana"]         # per-object statistics: tilt, contact force, visibility
log.streams["signal.banana.tilt"]         # per-step signal
log.streams["gate.banana.box_distance"]   # neighbor-selection gate only; never report it
```

The log holds no distance. A reported distance is always mesh-exact and computed offline:

```
cd clearance-scoring
uv run --frozen python scripts/log_mesh_distance.py <clearance_run0_env0.h5> --object banana --cutoff <r_k in metres>
```

It uses python-fcl and costs a few seconds per episode on the Franka meshes.

## What exists: the margin module (Block A item 3), under review

`clearance-scoring/src/clearance_scoring/`: `templates/` (F1, F2, F8, F8s, F9 and the shared forms of spec §4.3, §4.4, §6.1), `episode_stats.py` (spec §8.1), `geometry/` (mesh-exact distance). Its README lists every function with its spec section. Rules:

- **Do not import it or build on it until its pull request is merged.** The owner reviews it against the spec first (`DECISIONS.md`, 2026-11-16).
- Every function cites its section of the v1.0.1 spec (`docs/spec/clearance-spec-v1.0.1.md` in the workspace) and its entry in `docs/context/03-scoring-framework.md`. A formula with no spec section is a stub that raises `NotImplementedError`; two exist (superquadric signed distance, online interval).
- No parameter has a default and no threshold value is in code. Test values are named `TEST_ONLY_*` and live under `tests/`.
- It is agent-written. Independence (spec §10.6) comes in stages: owner-authored golden values in `tests/golden/` are required before any run where margins act online (best-of-N, layer rollouts); offline-scored results need only the stored logs, which must pass `check_robolab_log.py`'s recompute checks (states, chunks, noise, geometry). The full human second implementation is deferred to after rollouts.

Get test definitions (which objects a test tracks, which signals it needs) through the `clearance-catalog` skill.

## What does not exist

- **The scorer, the template compiler, F3 to F7 and F10 to F12, alerts and status rules.**
- **Thresholds and golden values.** Human-written. Never write or guess one. `clearance-scoring`'s `thresholds/` and `tests/golden/` are protected. The tip-over limit `theta_max` is one of them: the log keeps the continuous tilt and no code sets a flag.
- **MolmoSpaces and LIBERO logging.** Only RoboLab is hooked.
- **The per-chunk record** (predicted and realized margins per action chunk). That is Block C plus the margin module.

If a task needs one of these: say it is not built and what blocks it, and stop. Do not improvise. Where the context documents are silent, leave a stub that cites the section and raises `NotImplementedError`, and add an entry to `clearance-hub/DEVIATIONS.md`.
