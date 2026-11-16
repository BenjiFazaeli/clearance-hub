#!/usr/bin/env bash
# Build the team RoboLab environment. Runs INSIDE the Isaac Sim 5.0.0 container:
#   setup/isaac_exec.sh bash clearance-hub/ops/robolab_install_in_container.sh
# Isaac Lab 2.2.0 and Isaac Sim 5.0.0 wheels are manylinux_2_35; the PACE hosts have
# glibc 2.34, the container has 2.35. The environment is therefore only usable inside
# the container, like $ENVS/simevals. Safe to re-run.
set -euo pipefail
# The container starts with a clean environment, so this uses the container-safe
# setup/env.sh (absolute paths), not ops/env.sh (which resolves $HOME/scratch).
# shellcheck source=/dev/null
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)/setup/env.sh"

export PATH="$ENVS/uv-bin:$PATH"              # the host's uv is not bound into the container
# uv caches each interpreter's platform tags by path. The host probes these same paths as
# glibc 2.34, so a cache shared with the host makes uv reject the manylinux_2_35 wheels here.
export UV_CACHE_DIR="$TEAM/cache/$USER/uv-isaac-container"
mkdir -p "$UV_CACHE_DIR"
export UV_PYTHON_INSTALL_DIR="$ENVS/python"
export UV_PYTHON_DOWNLOADS=never
export UV_BUILD_CONSTRAINT="$CODE/setup/build-constraints.txt"   # setuptools<81 for flatdict
export UV_PROJECT_ENVIRONMENT="$ENVS/robolab"
python="$ENVS/python/cpython-3.11-linux-x86_64-gnu/bin/python3.11"

cd "$EXT/RoboLab"
echo "RoboLab $(git rev-parse HEAD), $(uv --version), glibc $(ldd --version | head -n 1 | awk '{print $NF}'), cache $UV_CACHE_DIR"
[ -x "$UV_PROJECT_ENVIRONMENT/bin/python" ] || uv venv --python "$python" "$UV_PROJECT_ENVIRONMENT"

# isaac50 is the Isaac Sim 5.0.0 / Isaac Lab 2.2.0 stack; the project has no Isaac without an extra.
GIT_LFS_SKIP_SMUDGE=1 uv sync --frozen --extra isaac50 --extra test
# The pi0-family client reaches the openpi server through openpi-client (policies/pi0_family/README.md).
# It is outside RoboLab's lock, so later runs use the env's python directly or `uv run --no-sync`.
uv pip install --python "$UV_PROJECT_ENVIRONMENT/bin/python" -e "$EXT/openpi/packages/openpi-client"
# The state logger (clearance-sim) and the episode log format (clearance-core), editable from the
# workspace. --no-deps: they need only numpy and h5py, which RoboLab's lock already pins.
uv pip install --python "$UV_PROJECT_ENVIRONMENT/bin/python" --no-deps -e "$CODE/clearance-core" -e "$CODE/clearance-sim"

uv pip list --python "$UV_PROJECT_ENVIRONMENT/bin/python" --format=freeze | grep -Ei '^(isaacsim|isaaclab|robolab|torch|numpy|openpi-client|warp-lang|imageio-ffmpeg)=' || true
"$UV_PROJECT_ENVIRONMENT/bin/python" -c "import isaaclab, robolab, clearance_core, clearance_sim; print('import ok:', isaaclab.__file__, robolab.__file__, clearance_sim.__file__)"
du -sh "$UV_PROJECT_ENVIRONMENT"
