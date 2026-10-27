# Clearance setup report

Workspace setup on PACE ICE, 2026-10-26. Owner: `BenjiFazaeli`. Partner: none given.

**Layout:** everything is on scratch. Repos: `/storage/ice1/5/6/mfazaeli3/DML_F26/main_proj/clearance-*`; environments, caches, tools, configs and state under `/storage/ice1/5/6/mfazaeli3/` (see "Relocation to scratch" below). Run commands from the workspace directory after `source clearance-hub/ops/env.sh`.

**Status:** scaffold pushed (Phase 5 done). LIBERO determinism (check 4.4) fails and is recorded as a blocker (`PROGRESS.md`, clearance-sim issue #1); `clearance-sim` is not tagged. CI for the six repos that depend on `clearance-core` waits on the `CLEARANCE_CI_TOKEN` secret.

## Phase 0: Preflight

| Check | Result | Evidence |
|---|---|---|
| Not on a login node | PASS | `hostname` = `atl1-1-03-009-23-0.pace.gatech.edu` |
| Slurm job context | PASS | `SLURM_JOB_ID=6614933` |
| GPU visible | PASS | `NVIDIA RTX PRO 6000 Blackwell Server Edition, 97887 MiB` |
| uv installed | PASS | `uv 0.13.0` |
| gh installed | PASS (installed) | Not present; installed `gh 2.103.3` linux_amd64 to `~/.local/bin/gh` (on PATH) |
| gh authenticated | PASS (after human action) | First run: not logged in. Rerun: logged in as `BenjiFazaeli` (scopes gist, read:org, repo, workflow) |
| git identity | PASS (after human action) | First run: unset. Rerun: `BenjiFazaeli` <mfazaeli3@gatech.edu> |
| Quotas | recorded | Home 16.7 / 30.0 GB (13.3 GB free); scratch `/storage/ice1/5/6/mfazaeli3` 57.0 / 300.0 GB, 360,698 / 1,000,000 files |
| Partitions, GPUs, walltime | recorded | See below |
| srun overlap support | PASS | `slurm 26.05.4` (>= 20.11) |
| Outbound network | PASS | api.anthropic.com `HTTP/2 404` (reachable; no route at `/`), huggingface.co `HTTP/2 200`, github.com `HTTP/2 200` |
| Claude Code headless auth file | MISSING | `~/.config/claude-token.env` not found. Human action item; not created |
| Secrets file | created | `~/.config/clearance/secrets.env`, empty, mode 600 |
| Spec inputs | MISSING | `~/clearance-specs-in/` does not exist |

## Storage decision

Home has 13.3 GB free (< 50 GB), so all virtual environments go on scratch via a
per-project `UV_PROJECT_ENVIRONMENT=$SCRATCH_ROOT/clearance-envs/<repo>-<project>`.
`UV_CACHE_DIR` and `HF_HOME` go on scratch. `SCRATCH_ROOT=/storage/ice1/5/6/mfazaeli3`
(`~/scratch` symlink target).

## Workbench GPU candidate (for Phase 2.10)

GPU types with >= 40 GB and the longest limit: `rtx_pro_6000_blackwell` (96 GB) on
`ice-bw-gpu`, 18:00:00. Alternatives at 16:00:00 on `ice-gpu`: h200, h100, a100,
l40s, a40. This session already runs on an RTX PRO 6000 Blackwell node.

Full `sinfo` output, quotas and network results: `docs/ice-facts.md`.

Note: the session moved from job 6614933 (ice-bw-gpu, RTX PRO 6000 Blackwell) to job 6619907 (ice-gpu, H200) partway through Phase 1/2. All Phase 4 checks ran on the H200 node.

## Phase 1: Repositories

| Check | Result | Evidence |
|---|---|---|
| Repos created (private, under BenjiFazaeli) | PASS | `gh repo create` for all 8; none existed before |
| Repos cloned to `~/clearance/<repo>` | PASS | 8 clones; empty repos, local branch set to `main` |
| Collaborator invites | SKIPPED | No partner username given |
| Default branch `main` | PENDING | Becomes `main` on the first push (Phase 5) |

| Repo | URL |
|---|---|
| clearance-hub | https://github.com/BenjiFazaeli/clearance-hub |
| clearance-core | https://github.com/BenjiFazaeli/clearance-core |
| clearance-sim | https://github.com/BenjiFazaeli/clearance-sim |
| clearance-policies | https://github.com/BenjiFazaeli/clearance-policies |
| clearance-vlm | https://github.com/BenjiFazaeli/clearance-vlm |
| clearance-scoring | https://github.com/BenjiFazaeli/clearance-scoring |
| clearance-runner | https://github.com/BenjiFazaeli/clearance-runner |
| clearance-eval | https://github.com/BenjiFazaeli/clearance-eval |

## Phase 2: Scaffold

| Check | Result | Evidence |
|---|---|---|
| Common files in every repo | PASS | README, pyproject (src layout), uv.lock, .gitignore, CLAUDE.md (first line `@../clearance-hub/agents/SHARED_RULES.md`, 11 to 13 lines), `.claude/settings.json`, `protect.sh`, `post_edit.sh`, `ci.yml`, `check_boundaries.py`, `tests/test_smoke.py` |
| Spec inputs copied | NOT POSSIBLE | `~/clearance-specs-in/` does not exist. `docs/spec/INDEX.md` lists all 7 expected documents as missing. `docs/runbook.md` not created |
| Spec-dependent interfaces | STUBBED | Without the spec: `clearance_core.types` dataclasses have no fields, protocols have no members, `HazardRecord` has no fields, templates F1 to F7 raise `NotImplementedError`. Each docstring cites the section |
| Infrastructure implemented | PASS | `episode_log` (HDF5, versioned, deterministic), `scene_spec` hashing, `run_config`, VLM cache and client plumbing, Slurm helpers, run config loader |
| Policy facts | RECORDED | `clearance-policies/servers/*/README.md`, from official sources with commits/revisions; unconfirmed items marked "unverified". Sizes: pi0.5 12.44 GB, MolmoAct2-LIBERO 21.78 GB, OpenWAM-Alpha-Sim-LIBERO 24.84 GB. No checkpoints downloaded |
| Workbench GPU | CHOSEN | `ice-bw-gpu`, `gpu:rtx_pro_6000_blackwell:1`, 18:00:00 (longest limit with >= 40 GB); alternatives in `ops/workbench.sbatch` |
| Decisions | RECORDED | `DECISIONS.md` (environment layout, Python versions, protected paths, CI token, ruff rules, and others) |

## Phase 3: Cross-repo dependencies

| Check | Result | Evidence |
|---|---|---|
| `clearance-core` path source in dependent repos | PASS | `[tool.uv.sources] clearance-core = { path = "../clearance-core", editable = true }` in sim, policies, vlm, scoring, runner, eval; `../../../clearance-core` in `envs/*` and `clearance-hub/envs/dev` |
| `repos.yaml` records `clearance-core v0.0.1` | PASS | `pinned_tag: v0.0.1` for clearance-core |
| `uv lock` in every project | PASS | 13 projects locked: 8 repo roots, `clearance-hub/envs/dev`, `clearance-sim/envs/libero`, `clearance-policies/envs/openpi` (219 packages; openpi `215abfb`, lerobot `0cf8648`), `clearance-vlm/serve` (207 packages) |
| Lockfiles committed | NOT DONE | Phase 5 |

## Phase 4: Environments and checks

Environments (owner approved four shared environments instead of one per project; see `DECISIONS.md`):

| Env | uv project | Python | Path | Sync | Size |
|---|---|---|---|---|---|
| dev | `clearance-hub/envs/dev` (all 8 packages, editable) | 3.13.16 | `$SCRATCH_ROOT/clearance-envs/dev` | PASS, 120 s | 218 MB |
| libero | `clearance-sim/envs/libero` | 3.11.17 | `$SCRATCH_ROOT/clearance-envs/clearance-sim-libero` | PASS, 32 s (+13 s after adding CPU torch; assets 26 s) | 2.2 GB |
| serve | `clearance-vlm/serve` (vllm 0.32.0) | 3.13.16 | `$SCRATCH_ROOT/clearance-envs/clearance-vlm-serve` | PASS, 34 s | 7.9 GB |
| openpi | `clearance-policies/envs/openpi` | 3.11 | `$SCRATCH_ROOT/clearance-envs/clearance-policies-openpi` | NOT SYNCED (locked only; on demand, by owner's choice) | n/a |

Checks:

| # | Check | Result | Evidence |
|---|---|---|---|
| 4.1 | `clearance-core` tests | PASS | 15 passed (round trip byte-identical, deterministic write, unknown/missing version rejected, hash, key order, protocols, run config). Python 3.13; Python 3.8 runs in CI only |
| 4.2 | Fast tests, other repos | PASS | sim 9 passed (4 conformance deselected); policies 5; vlm 8; scoring 9 passed, 1 skipped (no golden cases); runner 3; eval 1; hub 1 |
| 4.2b | `ruff check` (all repos) | PASS | Rules pinned to E4, E7, E9, F, W, I, B |
| 4.3 | `scripts/check_boundaries.py` (all repos) | PASS | `check_boundaries: ok`; protected-diff check skipped locally (`origin/main` does not exist before the first push) |
| 4.4 | LIBERO smoke: render | PASS | Install path 1 worked: Python 3.11 + `rlinf-libero==0.1.3` (robosuite 1.4.1, mujoco 3.3.7, numpy 1.26.4), plus CPU `torch` 2.14.1 and `libero-download-assets --no-cache`. `libero_spatial` task 0, init state 0, `MUJOCO_GL=egl`, 10 zero actions, 256x256 frame saved to `clearance-sim/runs/setup/libero_frame.png`, not blank |
| 4.4 | LIBERO smoke: determinism | **FAIL** | After save state, 20 actions, restore, same 20 actions: all 20 steps differ, max abs diff 0.189 (`qvel[7]` at step 0). Report: `clearance-sim/runs/setup/libero_smoke.json` |
| 4.5 | `import vllm` in `serve` | PASS | `0.32.0`. Server not started: VLM model ID not confirmed |
| 4.6 | Hook test, `clearance-scoring` | PASS | `protect.sh` with a Write to `tests/golden/case_001.json`: exit 2, stderr `BLOCKED: clearance-scoring/tests/golden/case_001.json is a protected path (tests/golden/). Humans edit protected paths outside agent sessions. If this blocks a milestone, record it in clearance-hub/DEVIATIONS.md and move on.` Also blocked: `thresholds/`, `registry/releases/`, cross-repo `clearance-hub/docs/spec/`; allowed: `src/clearance_scoring/scorer.py`. Run by piping hook JSON into the script; no live Claude Code session (no `claude` CLI on ICE) |
| 4.6b | PostToolUse hook | PASS | `post_edit.sh` exit 0 on clean tree; exit 2 with the ruff F401 message after adding an unused import |
| n/a | `ops/in-workbench.sh` | NOT TESTED | Needs a running workbench job (`ops/workbench.sbatch`), not submitted during setup |

### LIBERO determinism failure: diagnosis

Diagnostic scripts ran outside the repos, so no repo code changed.

- Two fresh `reset` + `set_init_state` + identical actions replay bit-identically. MuJoCo/robosuite stepping is deterministic.
- After `set_init_state(saved)`, `get_sim_state()` equals the saved state exactly, yet the next step diverges.
- Cause: robosuite keeps state outside MuJoCo's flattened state. The `OperationalSpaceController` caches `ee_pos`, `ee_ori_mat`, velocities, Jacobians, `mass_matrix`, `torques`, `goal_pos`, `goal_ori`, and `PandaGripper.current_action` accumulates gripper commands.
- Restoring the controller attributes and `gripper.current_action` together with the simulator state makes the replay bit-identical (max diff 0.0). Restoring the gripper alone does not.
- Impact: LIBERO's own `get_sim_state`/`set_init_state` is not a complete clone. `LiberoBackend`'s save/restore must also capture controller and gripper state. That is part of the conformance requirement "determinism / clone includes hazard state" and is spec-governed adapter work. It was not patched during setup.

## Relocation to scratch (owner requirement: nothing in `$HOME`)

The first pass put the clones in `~/clearance` and some tool state in home. All of it was moved; no symlinks were created.

| Item | Was | Now |
|---|---|---|
| Repo clones | `~/clearance/clearance-*` | `/storage/ice1/5/6/mfazaeli3/DML_F26/main_proj/clearance-*` (copied, verified identical with `diff -r`, home copy deleted) |
| `gh` binary | `~/.local/bin/gh` | `$SCRATCH_ROOT/.local/bin/gh` |
| `gh` login | `~/.config/gh` | `$SCRATCH_ROOT/.config/gh` (`GH_CONFIG_DIR`); `gh auth status` OK |
| Git credential helper | `~/.gitconfig` (added by `gh auth setup-git`) | each repo's `.git/config`, with identity; removed from `~/.gitconfig`. `git ls-remote` works with `GIT_CONFIG_GLOBAL=/dev/null` |
| Secrets file | `~/.config/clearance/secrets.env` | `$SCRATCH_ROOT/.config/clearance/secrets.env` (dir 700, file 600) |
| Claude token file (expected) | `~/.config/claude-token.env` | `$SCRATCH_ROOT/.config/clearance/claude-token.env` |
| Workbench state | `~/.workbench_jobid`, `~/.workbench_endpoint` | `$SCRATCH_ROOT/.clearance/workbench_jobid`, `workbench_endpoint` |
| LIBERO config | `~/.libero/config.yaml` | `$SCRATCH_ROOT/.libero` (`LIBERO_CONFIG_PATH`) |
| LIBERO assets | symlink into the HF cache | plain copy in the env (`--no-cache`) |
| Python 3.11/3.13 for the envs | `~/.local/share/uv/python` | `$SCRATCH_ROOT/.local/share/uv/python` |
| Python 3.10, 3.11, 3.12 | `~/.local/share/uv/python`, installed by my resolution checks at 19:08 | uninstalled |
| `uv`/`uvx` | `~/.local/bin` (pre-existing) | copied to `$SCRATCH_ROOT/.local/bin` |
| Spec input folder (expected) | `~/clearance-specs-in/` | `clearance-specs-in/` in the workspace directory |

`ops/env.sh` now also sets `XDG_CACHE_HOME`, `XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `HF_HOME`, `CLAUDE_CONFIG_DIR`, `MPLCONFIGDIR`, `TRITON_HOME`, `CUDA_CACHE_PATH`, `WANDB_*` and `PYTHONNOUSERSITE` so tools do not write to home. `in-workbench.sh` runs `bash -c` (not a login shell).

After the move, the environments were rebuilt (dev 5 s, libero 6 s, serve 8 s, from the scratch uv cache) and all Phase 4 checks reran from the workspace with the same results as above. LIBERO determinism still fails, identically. `find ~ -newermt <start>` over the full rerun found no new or modified files in home outside Claude Code's and VS Code's own state.

Left in home, not created by this setup: your `~/.gitconfig` `[user]` block, `~/.local/bin/uv`, uv Python 3.13.16 in `~/.local/share/uv/python`, `~/.cache/uv` (12 GB), and Claude Code / VS Code state (`~/.claude*`, `~/.vscode*`). The project does not use them.

Afterwards the workspace parent folder was renamed to `DML_F26`; the old name contained a space (owner request: spaces break quoting through Hermes SSH and `srun`, and Slurm output paths). All environments were rebuilt and Phase 4 rerun; results below.

## Rename (spaces removed from the workspace path)

| Check | Result | Evidence |
|---|---|---|
| Folder renamed | PASS | Workspace now `/storage/ice1/5/6/mfazaeli3/DML_F26/main_proj` |
| Old path absent | PASS | Searching every repo (including `.git`) and every environment for the old folder name finds nothing |
| Environments rebuilt | PASS | dev 4 s, libero 5 s (+ asset copy), serve 7 s |
| Phase 4 rerun | same as above | All fast tests, ruff, boundaries, hooks, `import vllm` pass; LIBERO render passes; determinism fails identically (step 0, max abs diff 0.189, 20/20 steps) |
| Entry points cd + source `env.sh` | PASS | `in-workbench.sh` remote shell runs `cd <workspace> && source clearance-hub/ops/env.sh`; `workbench.sbatch` does `cd` to the workspace and sources it; `AGENTS.md`, `cron.md` and the hub README start every shell with `cd <workspace> && source clearance-hub/ops/env.sh` |
| `in-workbench.sh` live test | PASS | Run from `/tmp` under `env -i` (no env vars beyond HOME/PATH/USER), against this session's job 6619907 as a stand-in workbench (state file removed afterwards): landed in `clearance-sim` with the libero env and scratch `HF_HOME`; an argument with a space arrived intact; exit code 7 propagated |

Not touched: `/storage/ice1/5/6/mfazaeli3/DML_F26/hybrid-control-demo` (a separate project that moved with the parent folder). Its `.venv` records the old absolute path and needs `uv sync` in that project.

## Phase 5: Commit and report

| Check | Result | Evidence |
|---|---|---|
| Blocker recorded | DONE | `PROGRESS.md` rows 1 and 2; issue https://github.com/BenjiFazaeli/clearance-sim/issues/1; `clearance-sim/README.md` status line (conformance suite not passing for LIBERO) |
| Commit `Initial scaffold` on `main`, push | PASS | core `a6529f2`, hub `c08f429`, sim `21811bd`, policies `19bd8f8`, vlm `7034e69`, scoring `dedd756`, runner `523b4a9`, eval `028b519`; remote heads match; default branch `main` everywhere |
| CI: clearance-core | PASS | run 40426601077 (Python 3.8) |
| CI: clearance-hub | PASS | run 40426600979 |
| CI: sim, policies, vlm, scoring, runner, eval | FAIL (setup, not code) | Fails at the sibling `actions/checkout` of `clearance-core`: `Input required and not supplied: token`. Needs secret `CLEARANCE_CI_TOKEN` (human action item). Runs: sim 40426606594, policies 40426608606, vlm 40426613206, scoring 40426614715, runner 40426618536, eval 40426622232 |
| Tag `clearance-core v0.0.1` | PASS | annotated tag on `a6529f2`, pushed |
| Tag `clearance-sim` | NOT TAGGED (by decision) | Blocked until LIBERO determinism passes |

## Human action items

1. LIBERO determinism: diagnosis in progress (clearance-sim issue #1).
2. Export the 7 spec documents as Markdown into `clearance-specs-in/` in the workspace directory. None exist yet. Then rerun Phase 2.3 (copy, `chmod a-w`, `INDEX.md`) and fill the stubbed interfaces from the spec.
3. Write the Stage A golden cases in `clearance-scoring/tests/golden/`.
4. Create `/storage/ice1/5/6/mfazaeli3/.config/clearance/claude-token.env` (mode 600) for headless Claude Code. Also install the `claude` CLI on ICE: it is not on PATH.
5. **Blocks CI for 6 repos:** create a GitHub secret `CLEARANCE_CI_TOKEN` (fine-grained token with read access to `clearance-core`) in the 7 repos that depend on `clearance-core`. Without it their CI cannot check out the sibling repo.
6. Configure Hermes on the laptop: terminal backend SSH to ICE, starting from a local clone of `clearance-hub` (`AGENTS.md`).
7. Confirm the VLM model ID (`CLEARANCE_VLM_MODEL` for `ops/workbench.sbatch`).
8. Partner: give their GitHub username to invite them, then confirm they accepted the invitations.
9. Run `uv sync` in `DML_F26/hybrid-control-demo` (its `.venv` has the old path).
