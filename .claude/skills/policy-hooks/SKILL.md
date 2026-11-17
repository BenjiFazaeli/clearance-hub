---
name: policy-hooks
description: (PARTLY BUILT) Model hooks and chunk interception in the policy servers and clients. Built for pi0.5 (openpi): fixed per-decision sampling noise (HK17), the request store and replay (HK18), activation capture (HK16), a RoboLab client that keys requests and exposes each chunk before execution, and the closed-loop repeatability floor. Not built: input masking (HK19), patching and steering (HK20), AMP1 transcripts (HK21), margin logging. Use to serve pi0.5 reproducibly, replay stored decisions, capture activations, check policy determinism, or measure a task's repeatability floor.
---

# policy-hooks

Policies run as standalone servers; simulators connect through inference clients. Model hooks are policy-server changes, instruction and image hooks are client wrappers, and no simulator code changes for any of them (`docs/context/04-hooks-and-interfaces.md`).

## What exists

| Piece | Where | What it does |
| --- | --- | --- |
| Noise definition | `clearance-core/src/clearance_core/decision.py` | `decision_noise(seed, episode, decision, shape)` and the request keys. Same values in any process. |
| Server (pi0.5) | `clearance-policies/servers/pi05/serve_clearance.sh` (`serve_clearance.py`, `seeded_policy.py`) | Serves openpi's pi0.5 unmodified, sampling each keyed request from its fixed noise (HK17). `--record-dir` stores every decision's request, noise and chunk (HK18). |
| Server (FLUX 3 Action) | `clearance-policies/servers/flux3/serve_clearance.sh` (`serve_clearance.py`, `seeded_flux3.py`) | The upstream RoboLab adapter with the sampler seed fixed per decision (`decision_seed`; video and action noise are drawn from one CPU generator, so the seed is the noise hook). `--record-dir` stores decisions; `scripts/check_seeded_flux3.py` checks and replays. PASS on an L40S incl. replay across a restart (job 7130443). |
| Server (MolmoAct2) | `clearance-policies/servers/molmoact2/serve_clearance.sh` (`serve_clearance.py`, `seeded_molmoact2.py`) | The same `SeededPolicy` over MolmoAct2's HTTP wire protocol; the fixed noise replaces the model's one trajectory draw. Checks: `ops/molmoact2_determinism.sbatch`, `scripts/check_seeded_molmoact2.py`, `scripts/replay_decisions_http.py`; PASS on an L40S incl. replay across a restart (job 7122409). |
| Replay | `clearance-policies/scripts/replay_decisions.py` | Sends stored requests again and compares the chunks. |
| Activation capture | `clearance-policies/servers/pi05/activation_capture.py`, `scripts/check_activation_capture.py` | With `--activations-dir`, stores per-layer activations of requests that carry `clearance/capture` (HK16): pooled per token group at every layer, full per-token at all layers (`--capture-mode pilot`) or chosen layers (`production --capture-layers ...`). The RoboLab run asks with `--clearance-capture-activations`. |
| Checks | `clearance-policies/servers/pi05/check_determinism.sh`, `scripts/check_seeded_server.py`, `scripts/compare_records.py` | Policy-side determinism, including across a server restart; what differed between two runs' requests. |
| RoboLab client | `clearance-sim/src/clearance_sim/adapters/robolab/policy_client.py` | Keys every request, exposes every chunk to a `chunk_hook` before it executes, and feeds the decisions into the episode log. |
| Run comparison | `clearance-sim/scripts/compare_chunks.py` | Compares the chunks of two logged runs. |
| Repeatability floor | `clearance-hub/ops/robolab_repeatability.sbatch`, `clearance-sim/src/clearance_sim/repeatability.py`, stored in `clearance-hub/catalog/repeatability/<Task>.json` | Fresh simulator starts of one task, same seed: how far the images and the first chunk differ. J1 chunk distances are reported against it. |

Start from `clearance-hub/ops/robolab_logged_smoke.sbatch`: it launches the server, the logged run, the log check and the replay.

Read these before relying on reproducibility:

- `clearance-policies/servers/pi05/README.md`, section Determinism. Fixed noise is bit-exact across server restarts only with the XLA flags the launcher sets, and has been measured on one GPU model.
- `clearance-sim/src/clearance_sim/adapters/robolab/README.md`, section "What is and is not repeatable". Closed-loop RoboLab runs are **not** bit-reproducible: the renderer differs between runs and the policy reacts to it. Exact pairing needs stored frames. No render setting fixes it; the search is closed (`DEVIATIONS.md`, 2026-11-16). A task without a stored floor needs one before J1 distances on it are reported.

Activation capture rules (owner decision, `DECISIONS.md` 2026-11-16):

- Priority-test episodes only. Never capture on baseline filter runs.
- Pilot: about 50 priority episodes per open-weight executor, all layers, for the J4 layer sweep (start around layers 8, 12, 17). Production: pooled at every layer, full per-token at the 2 to 4 layers the pilot selects.
- pi0.5 costs 47.75 MB per decision in pilot mode and 8.55 MB in production with three layers; the pi05 server README has the table. If a pilot projects above about 1 TB, halve the episode count, not the layer coverage.
- Stored values are float16 with a per-layer exponent; read them with `activation_capture.from_float16`.
- The store is a deliverable. Do not prune it without a human decision.

## What does not exist

- **The capture pilot.** The code is checked on the model, but no priority-test episode exists yet (Block B is on hold).
- **HK19 input masking, HK20 patching and steering, HK21 AMP1 transcripts.** J6 and J9 run their own forward passes at the chosen layers; `activation_capture.make_capture_pass` shows how to run the layers one at a time.
- **The FLUX 3 Action server** (executor `flux3_action`; chosen 2026-11-16 — the checkpoint repos are gated, so the owner's Hugging Face account must accept the gate and the owner runs `bash clearance-hub/ops/flux3_fetch.sh` at a terminal, which prompts for the HF token and never stores it), and both models' activation capture and sizes. Each server must pass the determinism check before its rollouts.
- **Margins per chunk** (predicted and realized) and the forward model. The margin module is in `clearance-scoring` awaiting the owner's review; nothing imports it until its pull request is merged (`DECISIONS.md`, 2026-11-16). The chunk hook is in place; nothing is attached to it.

If a task needs one of these: say it is not built and what blocks it, and stop. Do not improvise. Where the context documents are silent, leave a stub that cites the section and raises `NotImplementedError`, and add an entry to `clearance-hub/DEVIATIONS.md`.
