# clearance-hub

Hub for the Clearance workspace: repo manifest, bootstrap scripts, Slurm and Hermes harness, shared agent rules, exported specifications, and the progress and decision logs.

**Owner role:** Both

## Repositories

| Repo | Purpose |
|---|---|
| [clearance-hub](https://github.com/BenjiFazaeli/clearance-hub) | This repo |
| [clearance-core](https://github.com/BenjiFazaeli/clearance-core) | Shared data classes, protocols, episode log and scene spec schemas |
| [clearance-sim](https://github.com/BenjiFazaeli/clearance-sim) | Simulator adapters, scene augmentation, mitigation, conformance suite |
| [clearance-policies](https://github.com/BenjiFazaeli/clearance-policies) | Policy servers and clients |
| [clearance-vlm](https://github.com/BenjiFazaeli/clearance-vlm) | VLM annotation and serving |
| [clearance-scoring](https://github.com/BenjiFazaeli/clearance-scoring) | Templates, thresholds, scorer, Stage A tests, registry releases |
| [clearance-runner](https://github.com/BenjiFazaeli/clearance-runner) | Run configs, orchestration, Slurm submission, runtime filters |
| [clearance-eval](https://github.com/BenjiFazaeli/clearance-eval) | Labeling, refusal classifier, Stage B validation, analysis |

## Bootstrap the workspace (PACE ICE)

On a compute node (OnDemand session or `salloc`), not a login node. Everything lives on scratch; nothing goes in `$HOME`. Pick a workspace directory on scratch and clone the hub into it:

```
cd <workspace-on-scratch>
git clone https://github.com/BenjiFazaeli/clearance-hub.git
bash clearance-hub/ops/bootstrap.sh          # clones the other repos next to it, syncs dev, policies, serve
source clearance-hub/ops/env.sh
clearance_activate clearance-core            # shared dev env
```

`bash clearance-hub/ops/bootstrap.sh openpi` syncs the pi0.5 server environment on demand. The `libero` environment is retired (2026-11-17) and no longer synced or maintained. Personal environments live under `$CLEARANCE_ENVS` (`$CLEARANCE_TEAM_ENVS/clearance-$USER`, on team storage). The simulator, harness and policy-server environments (`robolab`, `robolab-amp`, `simevals`, `molmospaces`, `amp`, `openpi`, `molmoact2`, `flux3`) are team environments under `$CLEARANCE_TEAM_ENVS`. They are installed by hand or by their own install jobs (for example `ops/flux3_install.sbatch`), and the bootstrap never syncs them. Caches, tool configs, secrets and workbench state live on scratch. See `ops/env.sh` and `DECISIONS.md`.

## Workbench and agents

Nothing in `$HOME` loads the environment: every shell starts with `cd <workspace> && source clearance-hub/ops/env.sh`.

- `ops/workbench.sbatch`: holds a GPU allocation and serves the VLM (`(cd clearance-hub && CLEARANCE_VLM_MODEL=<id> sbatch ops/workbench.sbatch)`).
- `clearance-hub/ops/in-workbench.sh <repo> [env] -- <command>`: runs a command inside that allocation.
- `AGENTS.md`: project context for Hermes. `agents/SHARED_RULES.md`: rules every Claude Code session loads.
- `ops/hermes/cron.md`: the status-report cron prompt.

## Tests

```
uv run --frozen pytest -q -m "not conformance and not gpu"
python3 scripts/check_boundaries.py
```

## Logs

`PROGRESS.md` (milestones), `DEVIATIONS.md` (append-only), `DECISIONS.md` (one line per decision), `SETUP_REPORT.md` (workspace setup).
