# Clearance workspace environment. Source this file; do not execute it.
#
# Nothing lives in $HOME. Repos, tool configs, secrets and workbench state are on
# scratch; environments, package caches, third-party checkouts, checkpoints and
# datasets are on team storage, because scratch is near its size and file-count
# quota (DECISIONS.md, 2026-11-16). The workspace root is the directory that
# holds the clearance-* checkouts, found from this file's location.

CLEARANCE_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
export CLEARANCE_ROOT
export SCRATCH_ROOT="${SCRATCH_ROOT:-$(readlink -f "$HOME/scratch")}"

# Team storage
export CLEARANCE_TEAM="${CLEARANCE_TEAM:-/storage/ice-shared/cs8803dml/project_mars_benji}"
export CLEARANCE_TEAM_ENVS="$CLEARANCE_TEAM/envs"
export CLEARANCE_THIRD_PARTY="$CLEARANCE_TEAM/third_party"
export CLEARANCE_TEAM_CACHE="$CLEARANCE_TEAM/cache/${USER:-$(id -un)}"

# Clearance state and secrets
# CLEARANCE_ENVS_OVERRIDE, not ${CLEARANCE_ENVS:-...}: a shell that sourced an older
# env.sh still exports the old scratch value, which must not win.
export CLEARANCE_ENVS="${CLEARANCE_ENVS_OVERRIDE:-$CLEARANCE_TEAM_ENVS/clearance-${USER:-$(id -un)}}"
export CLEARANCE_STATE_DIR="$SCRATCH_ROOT/.clearance"          # workbench_jobid, workbench_endpoint
export CLEARANCE_CONFIG_DIR="$SCRATCH_ROOT/.config/clearance"   # secrets.env, claude-token.env (mode 600)

# Tools and caches that default to $HOME
export XDG_CACHE_HOME="$SCRATCH_ROOT/.cache"
export XDG_CONFIG_HOME="$SCRATCH_ROOT/.config"
export XDG_DATA_HOME="$SCRATCH_ROOT/.local/share"
export UV_CACHE_DIR="$CLEARANCE_TEAM_CACHE/uv"
export PIP_CACHE_DIR="$CLEARANCE_TEAM_CACHE/pip"
export UV_LINK_MODE=copy
export UV_PYTHON_INSTALL_DIR="$XDG_DATA_HOME/uv/python"
export UV_PYTHON_BIN_DIR="$SCRATCH_ROOT/.local/bin"
export UV_TOOL_DIR="$XDG_DATA_HOME/uv/tools"
export UV_TOOL_BIN_DIR="$SCRATCH_ROOT/.local/bin"
export HF_HOME="$XDG_CACHE_HOME/huggingface"
export HF_HUB_CACHE="$CLEARANCE_TEAM/hf-cache"
export OPENPI_DATA_HOME="$CLEARANCE_TEAM/checkpoints/openpi"
export MLSPACES_ASSETS_DIR="$CLEARANCE_TEAM/data/molmospaces/assets"
export MLSPACES_CACHE_DIR="$CLEARANCE_TEAM/data/molmospaces/cache"
export GH_CONFIG_DIR="$XDG_CONFIG_HOME/gh"
export CLAUDE_CONFIG_DIR="$SCRATCH_ROOT/.claude"
export LIBERO_CONFIG_PATH="$SCRATCH_ROOT/.libero"
export MPLCONFIGDIR="$XDG_CONFIG_HOME/matplotlib"
export TRITON_HOME="$SCRATCH_ROOT/.triton"
export TRITON_CACHE_DIR="$TRITON_HOME/cache"
export CUDA_CACHE_PATH="$XDG_CACHE_HOME/nv/ComputeCache"
export WANDB_DIR="$SCRATCH_ROOT/wandb"
export WANDB_CONFIG_DIR="$XDG_CONFIG_HOME/wandb"
export WANDB_CACHE_DIR="$XDG_CACHE_HOME/wandb"
export PYTHONNOUSERSITE=1

export MUJOCO_GL=egl
export PYOPENGL_PLATFORM=egl

case ":$PATH:" in
  *":$SCRATCH_ROOT/.local/bin:"*) ;;
  *) export PATH="$SCRATCH_ROOT/.local/bin:$PATH" ;;
esac

# Environments (DECISIONS.md, 2026-10-26), all under $CLEARANCE_ENVS:
#   dev       Python 3.13  hub, core, sim, scoring, vlm, runner, eval (editable), numpy>=2, pytest, ruff   project: clearance-hub/envs/dev
#   policies  Python 3.11  clearance-policies and openpi-client (numpy<2), pytest, ruff   project: clearance-policies
#             clearance-policies never uses dev: `clearance_activate clearance-policies` gives this one.
#   libero  Python 3.11  LIBERO stack + clearance-core/-sim                 project: clearance-sim/envs/libero
#   openpi  Python 3.11  pi0.5 policy server (synced on demand)             project: clearance-policies/envs/openpi
#   serve   Python 3.13  vLLM server                                        project: clearance-vlm/serve
# Team environments, under $CLEARANCE_TEAM_ENVS. They are installed by hand from the
# third-party checkouts (setup/install-log.md), have no uv project here, and
# bootstrap.sh refuses their names, so `uv sync` never rewrites them:
#   robolab      Python 3.11  RoboLab, Isaac Sim 5.0, Isaac Lab 2.2.0
#   molmospaces  Python 3.11  MolmoSpaces (MuJoCo) + openpi-client
#   simevals     Python 3.11  DROID sim-evals, used inside the Isaac Sim 5.0.0 image (deleted 2026-12-02;
#                setup/setup_simevals_in_container.sh in clearance-workspace rebuilds it)
#   molmoact2    Python 3.11  MolmoAct2 policy server (torch 2.11), ops/molmoact2_install.sbatch
#   flux3        Python 3.12  FLUX 3 Action policy server (torch 2.10), ops/flux3_install.sbatch
#   libero_team  Python 3.8   upstream LIBERO                              dir: libero
#   openpi_team  Python 3.11  openpi policy server                         dir: openpi
# UV_PROJECT_ENVIRONMENT is set per environment by clearance_activate, not globally:
# `uv sync` against the shared dev env from a single repo would remove the other packages.

# clearance_project_dir <repo> [env]: the uv project that defines an environment.
clearance_project_dir() {
  local repo="$1" env="${2:-dev}"
  [ "$repo" = clearance-policies ] && [ "$env" = dev ] && env=policies
  case "$env" in
    dev) echo "$CLEARANCE_ROOT/clearance-hub/envs/dev" ;;
    policies) echo "$CLEARANCE_ROOT/clearance-policies" ;;
    serve) echo "$CLEARANCE_ROOT/$repo/serve" ;;
    *) echo "$CLEARANCE_ROOT/$repo/envs/$env" ;;
  esac
}

# clearance_env_path <repo> [env]: where that environment lives.
clearance_env_path() {
  local repo="$1" env="${2:-dev}"
  # clearance-policies left the shared dev environment (DECISIONS.md, 2026-11-16).
  [ "$repo" = clearance-policies ] && [ "$env" = dev ] && env=policies
  case "$env" in
    dev) echo "$CLEARANCE_ENVS/dev" ;;
    policies) echo "$CLEARANCE_ENVS/policies" ;;
    robolab|molmospaces|simevals|molmoact2|flux3) echo "$CLEARANCE_TEAM_ENVS/$env" ;;
    libero_team|openpi_team) echo "$CLEARANCE_TEAM_ENVS/${env%_team}" ;;
    *) echo "$CLEARANCE_ENVS/$repo-$env" ;;
  esac
}

# clearance_activate <repo> [env]: activate an environment and point uv at it.
clearance_activate() {
  local path
  path="$(clearance_env_path "$@")"
  if [ ! -x "$path/bin/python" ]; then
    echo "clearance: no environment at $path; run clearance-hub/ops/bootstrap.sh" >&2
    return 1
  fi
  export UV_PROJECT_ENVIRONMENT="$path"
  # shellcheck source=/dev/null
  source "$path/bin/activate"
}
