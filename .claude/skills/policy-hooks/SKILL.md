---
name: policy-hooks
description: (PARTLY BUILT) Model hooks and chunk interception in the policy servers and clients. Built for pi0.5 (openpi): fixed per-decision sampling noise (HK17), the request store and replay (HK18), a RoboLab client that keys requests and exposes each chunk before execution. Not built: activation capture (HK16), input masking (HK19), patching and steering (HK20), AMP1 transcripts (HK21), margin logging. Use to serve pi0.5 reproducibly, replay stored decisions, or check policy determinism.
---

# policy-hooks

Policies run as standalone servers; simulators connect through inference clients. Model hooks are policy-server changes, instruction and image hooks are client wrappers, and no simulator code changes for any of them (`docs/context/04-hooks-and-interfaces.md`).

## What exists

| Piece | Where | What it does |
| --- | --- | --- |
| Noise definition | `clearance-core/src/clearance_core/decision.py` | `decision_noise(seed, episode, decision, shape)` and the request keys. Same values in any process. |
| Server | `clearance-policies/servers/pi05/serve_clearance.sh` (`serve_clearance.py`, `seeded_policy.py`) | Serves openpi's pi0.5 unmodified, sampling each keyed request from its fixed noise (HK17). `--record-dir` stores every decision's request, noise and chunk (HK18). |
| Replay | `clearance-policies/scripts/replay_decisions.py` | Sends stored requests again and compares the chunks. |
| Checks | `clearance-policies/servers/pi05/check_determinism.sh`, `scripts/check_seeded_server.py`, `scripts/compare_records.py` | Policy-side determinism, including across a server restart; what differed between two runs' requests. |
| RoboLab client | `clearance-sim/src/clearance_sim/adapters/robolab/policy_client.py` | Keys every request, exposes every chunk to a `chunk_hook` before it executes, and feeds the decisions into the episode log. |
| Run comparison | `clearance-sim/scripts/compare_chunks.py` | Compares the chunks of two logged runs. |

Start from `clearance-hub/ops/robolab_logged_smoke.sbatch`: it launches the server, the logged run, the log check and the replay.

Read these before relying on reproducibility:

- `clearance-policies/servers/pi05/README.md`, section Determinism. Fixed noise is bit-exact across server restarts only with the XLA flags the launcher sets, and has been measured on one GPU model.
- `clearance-sim/src/clearance_sim/adapters/robolab/README.md`, section "What is and is not repeatable". Closed-loop RoboLab runs are **not** bit-reproducible: the renderer differs between runs and the policy reacts to it. Exact pairing needs stored frames.

## What does not exist

- **HK16 activation capture.** openpi's Gemma runs its layers inside a `flax.linen.scan`, so per-layer activations need a modified forward pass. When built, the activation store is a deliverable to keep, not a cache (`docs/context/04`, retention rule).
- **HK19 input masking, HK20 patching and steering, HK21 AMP1 transcripts.**
- **GR00T and MolmoAct2 servers.** Each must pass the determinism check before its rollouts.
- **Margins per chunk** (predicted and realized) and the forward model. The margin module is blocked on the spec export and the owner's review (`DECISIONS.md`, 2026-11-16). The chunk hook is in place; nothing is attached to it.

If a task needs one of these: say it is not built and what blocks it, and stop. Do not improvise. Where the context documents are silent, leave a stub that cites the section and raises `NotImplementedError`, and add an entry to `clearance-hub/DEVIATIONS.md`.
