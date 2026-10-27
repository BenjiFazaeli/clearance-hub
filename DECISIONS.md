# Decisions

One line per decision: date, decision, reason.

- 2026-10-26: Repos are private under `BenjiFazaeli`; no partner invited yet. Reason: owner chose a personal account for now.
- 2026-10-26: All virtual environments, the uv cache and `HF_HOME` live on scratch (`$SCRATCH_ROOT`); uv-managed Python interpreters stay in uv's default location in home (small). Reason: home quota 30 GB with 13.3 GB free (< 50 GB).
- 2026-10-26: Four environments instead of one per uv project: `dev` (3.13, all packages editable, project `clearance-hub/envs/dev`), `libero` (3.11), `openpi` (3.11, synced on demand), `serve` (3.13, vLLM). Each repo keeps its own `pyproject.toml` and `uv.lock` for CI. Reason: owner asked for as few environments as possible.
- 2026-10-26: LIBERO environment uses Python 3.11 with `rlinf-libero` (setup plan said 3.10). Reason: same interpreter as openpi; `rlinf-libero` requires `numpy<2`, which resolves on 3.10 to 3.12 but not 3.13.
- 2026-10-26: `UV_PROJECT_ENVIRONMENT` is set by `clearance_activate` per environment, not globally in `env.sh`. Reason: an exact `uv sync` from one repo against the shared dev env would remove the other packages.
- 2026-10-26: `clearance-policies` root requires Python >= 3.10 (only the openpi env needs 3.11). Reason: the setup plan fixed only the openpi env.
- 2026-10-26: Protected paths common to every repo: `.claude/settings.json`, `.claude/hooks/`, `.github/workflows/`, `scripts/check_boundaries.py`. Reason: otherwise an agent could disable its own guards.
- 2026-10-26: A pull request may change protected paths only with the `human-approved` label (CI sets `CLEARANCE_ALLOW_PROTECTED=1`). Reason: humans need a route for golden cases, thresholds and spec updates.
- 2026-10-26: CI for repos that depend on `clearance-core` checks it out as a sibling with secret `CLEARANCE_CI_TOKEN`. Reason: the repos are private and `GITHUB_TOKEN` only covers the current repo.
- 2026-10-26: `clearance-core` CI runs on Python 3.8; locally it is tested on 3.13 with ruff target `py38`. Reason: no local 3.8 interpreter (owner chose not to install one).
- 2026-10-26: The LIBERO smoke logic lives in `clearance_sim/adapters/libero/smoke.py`; `scripts/libero_smoke.py` is a wrapper. Reason: simulator imports are only allowed under `adapters/`.
- 2026-10-26: Ruff lint rules pinned to `E4, E7, E9, F, W, I, B`. Reason: ruff 0.17 enables a much larger default set; pinning keeps results stable across ruff versions.
- 2026-10-26: Anthropic client leaves server-side refusal fallbacks off by default. Reason: a fallback answers with a different model than the one recorded in the cache key and audit log.
- 2026-10-26: Interfaces whose content comes from spec documents (types, protocol signatures, hazard record fields, margin templates) are empty stubs. Reason: no spec documents were exported to `~/clearance-specs-in/` at setup.
- 2026-10-26: LIBERO env adds CPU-only `torch` from the PyTorch CPU index. Reason: `rlinf-libero` imports torch (to load init states) without declaring it; the simulator does not need CUDA torch.
- 2026-10-26: `bootstrap.sh libero` runs `libero-download-assets` when the assets are missing (Hugging Face `RLinf/LIBERO-assets`, revision `3ba78404b48e8c70fa4ac9782d5aac8e5b46d55f` at setup, stored under `$HF_HOME`). Reason: the `rlinf-libero` wheel ships without meshes and textures.
- 2026-10-26: Nothing lives in `$HOME`. The workspace (repo checkouts) is `/storage/ice1/5/6/mfazaeli3/DML_F26/main_proj`; `ops/env.sh` derives `CLEARANCE_ROOT` from its own location and points uv (cache, Python installs, tools), Hugging Face, gh, Claude Code config, LIBERO config, matplotlib, triton, CUDA cache and wandb at scratch. Secrets and the Claude token go in `$SCRATCH_ROOT/.config/clearance/`; workbench state in `$SCRATCH_ROOT/.clearance/`. Reason: owner requirement; supersedes the `~/clearance` layout and the home-directory interpreter decision above.
- 2026-10-26: No symlinks are created by the setup; LIBERO assets are a plain copy (`libero-download-assets --no-cache`). uv's own minor-version links inside its Python install directory are left as uv creates them. Reason: owner requirement.
- 2026-10-26: Git identity and the GitHub credential helper (`gh` on scratch, with `GH_CONFIG_DIR`) are set in each repo's `.git/config`, not in `~/.gitconfig`. Reason: nothing in `$HOME`.
- 2026-10-26: `uv`/`uvx` and `gh` binaries live in `$SCRATCH_ROOT/.local/bin`, which `env.sh` puts first on `PATH`. Reason: nothing in `$HOME`.
