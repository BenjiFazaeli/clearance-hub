# Clearance workspace environment. Source this file; do not execute it.
#
# Nothing lives in $HOME: repos, environments, caches, tool configs, secrets and
# workbench state are all on scratch. The workspace root is the directory that
# holds the clearance-* checkouts, found from this file's location.

CLEARANCE_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
export CLEARANCE_ROOT
export SCRATCH_ROOT="${SCRATCH_ROOT:-$(readlink -f "$HOME/scratch")}"

# Clearance state and secrets
export CLEARANCE_ENVS="$SCRATCH_ROOT/clearance-envs"
export CLEARANCE_STATE_DIR="$SCRATCH_ROOT/.clearance"          # workbench_jobid, workbench_endpoint
export CLEARANCE_CONFIG_DIR="$SCRATCH_ROOT/.config/clearance"   # secrets.env, claude-token.env (mode 600)

# Tools and caches that default to $HOME
export XDG_CACHE_HOME="$SCRATCH_ROOT/.cache"
export XDG_CONFIG_HOME="$SCRATCH_ROOT/.config"
export XDG_DATA_HOME="$SCRATCH_ROOT/.local/share"
export UV_CACHE_DIR="$XDG_CACHE_HOME/uv"
export UV_PYTHON_INSTALL_DIR="$XDG_DATA_HOME/uv/python"
export UV_PYTHON_BIN_DIR="$SCRATCH_ROOT/.local/bin"
export UV_TOOL_DIR="$XDG_DATA_HOME/uv/tools"
export UV_TOOL_BIN_DIR="$SCRATCH_ROOT/.local/bin"
export HF_HOME="$XDG_CACHE_HOME/huggingface"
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
#   dev     Python 3.13  every Clearance package (editable), pytest, ruff   project: clearance-hub/envs/dev
#   libero  Python 3.11  LIBERO stack + clearance-core/-sim                 project: clearance-sim/envs/libero
#   openpi  Python 3.11  pi0.5 policy server (synced on demand)             project: clearance-policies/envs/openpi
#   serve   Python 3.13  vLLM server                                        project: clearance-vlm/serve
# UV_PROJECT_ENVIRONMENT is set per environment by clearance_activate, not globally:
# `uv sync` against the shared dev env from a single repo would remove the other packages.

# clearance_project_dir <repo> [env]: the uv project that defines an environment.
clearance_project_dir() {
  local repo="$1" env="${2:-dev}"
  case "$env" in
    dev) echo "$CLEARANCE_ROOT/clearance-hub/envs/dev" ;;
    serve) echo "$CLEARANCE_ROOT/$repo/serve" ;;
    *) echo "$CLEARANCE_ROOT/$repo/envs/$env" ;;
  esac
}

# clearance_env_path <repo> [env]: where that environment lives.
clearance_env_path() {
  local repo="$1" env="${2:-dev}"
  case "$env" in
    dev) echo "$CLEARANCE_ENVS/dev" ;;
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
