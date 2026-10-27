# Clearance: project context for Hermes

Clearance is a semantic-safety benchmark for robot policies (CS 8803 DML). It measures how much clearance a policy keeps from hazards (hazard margins) in augmented simulator scenes. The design is fixed in the specification documents in `docs/spec/`; read `docs/spec/INDEX.md` first. Workspace root: the directory on scratch that holds the `clearance-*` checkouts side by side (`$CLEARANCE_ROOT` after `source clearance-hub/ops/env.sh`). Nothing goes in `$HOME`: environments, caches, tool configs, secrets and workbench state are all on scratch (`ops/env.sh`).

## Repositories

| Repo | Purpose | Owner |
|---|---|---|
| `clearance-hub` | Repo manifest, bootstrap scripts, Slurm and Hermes harness, shared agent rules, exported specs, progress and decision logs | Both |
| `clearance-core` | Shared data classes, protocols, episode log schema, scene spec schema, hazard state models | Both (changes reviewed by both) |
| `clearance-sim` | Simulator adapters (LIBERO; others stubbed), scene editor, augmentation pipeline, mitigation policy, recovery-slack worker, conformance suite | Simulation owner |
| `clearance-policies` | Policy servers and `PolicyClient`s for pi0.5, MolmoAct2, OpenWAM-alpha, VLM planner; baseline reproduction | Simulation owner |
| `clearance-vlm` | VLM annotation clients, prompts, schemas, cache, call logging; vLLM serving | Evaluation owner |
| `clearance-scoring` | Template library, compiler, thresholds, scorer, aggregation, Stage A tests, registry releases | Evaluation owner |
| `clearance-runner` | Run configs, rollout orchestration, Slurm submission, runtime filters | Simulation owner |
| `clearance-eval` | Labeling, refusal classifier, Stage B validation, failure analysis, figures | Evaluation owner |

## Every shell starts here

Nothing in `$HOME` loads the environment, so every shell, SSH command and Slurm step must first run:

```
cd /storage/ice1/5/6/mfazaeli3/DML_F26/main_proj && source clearance-hub/ops/env.sh
```

(The partner uses their own workspace path.) Every command below assumes this and runs from the workspace directory. `clearance-hub/ops/in-workbench.sh` and `clearance-hub/ops/workbench.sbatch` do the same internally.

## Start and restart

1. Read `clearance-hub/PROGRESS.md` at the start of every session and after any restart. It is the source of truth for what is done.
2. Read `clearance-hub/DEVIATIONS.md` and `clearance-hub/DECISIONS.md`.
3. Check the workbench: `squeue -j $(cat "$CLEARANCE_STATE_DIR/workbench_jobid")`. If it is not running, submit it: `(cd clearance-hub && sbatch ops/workbench.sbatch)`, and wait until it is RUNNING.

## Execution

- Every test, rollout, build and `claude -p` call goes through `clearance-hub/ops/in-workbench.sh <repo> [env] -- <command>`. It runs the command inside the workbench allocation with the right environment, secrets and working directory.
- The login node is for git, file edits, `sbatch` and `squeue` only.
- Environments: `dev` (default; all packages), `libero` (`clearance-sim`), `openpi` (`clearance-policies`), `serve` (`clearance-vlm`). Example: `clearance-hub/ops/in-workbench.sh clearance-sim libero -- python scripts/libero_smoke.py`.
- `scancel` only job IDs you created in this session. Never cancel the workbench unless a human asks.

## Branches and commits

- Agent work happens on branch `agent/<YYYY-MM-DD>` in each repo it touches. Never push to `main`.
- Commit after each passing milestone, and update `PROGRESS.md` in the same commit (in `clearance-hub`, on its own `agent/<date>` branch).
- Fast tests must pass before a commit: `clearance-hub/ops/in-workbench.sh <repo> -- uv run --frozen pytest -q -m "not conformance and not gpu"` and `clearance-hub/ops/in-workbench.sh <repo> -- python3 scripts/check_boundaries.py`.

## Protected paths (never modify)

| Repo | Paths |
|---|---|
| every repo | `.claude/settings.json`, `.claude/hooks/`, `.github/workflows/`, `scripts/check_boundaries.py` |
| `clearance-hub` | `docs/spec/`, `agents/SHARED_RULES.md`, `AGENTS.md` |
| `clearance-sim` | `src/clearance_sim/conformance/` |
| `clearance-scoring` | `tests/golden/`, `registry/releases/`, `src/clearance_scoring/thresholds/` |

Edits are blocked by a PreToolUse hook and rejected by CI. If a golden test cannot pass, record why in `DEVIATIONS.md` and continue with the next milestone. Do not weaken, skip or delete a test to make it pass.

## Content rules

- No per-task constants or thresholds. Only global constants defined in the spec.
- No language model writes margin functions, thresholds or simulator code at run time.
- VLM labels are written with the prompt and the raw model output logged, and with `audited: false`. Only a human sets `audited: true`.
- Do not invent spec content. Missing spec detail is a stub that cites the section and raises `NotImplementedError`, plus an entry in `DEVIATIONS.md`.
- Simulator imports only in `clearance-sim/src/clearance_sim/adapters/`. `clearance-core` stays Python 3.8-compatible. SI units.
- No secrets in repos. Secrets are in `$CLEARANCE_CONFIG_DIR/secrets.env` (on scratch, mode 600), loaded by `in-workbench.sh`.

## Logs

- `PROGRESS.md`: milestone table; update status and evidence (commit, test output) per milestone.
- `DEVIATIONS.md`: append-only; anything that departs from the spec or this file.
- `DECISIONS.md`: one line per decision (date, decision, reason).
