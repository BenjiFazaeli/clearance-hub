#!/usr/bin/env bash
# Build the AMP1 environments. Runs INSIDE the Isaac Sim 5.0.0 container, from
# ops/amp_install.sbatch:
#   setup/isaac_exec.sh bash clearance-hub/ops/amp_install_in_container.sh
# Two environments:
#   $ENVS/robolab-amp   RoboLab v0.3.1 with its isaac50 extra, usable only inside the container
#                       (glibc 2.35); the harness starts it as a separate process through
#                       ops/amp_robolab_python.sh ($AMP_ROBOLAB_PYTHON)
#   $ENVS/amp           the harness itself (ml-amp, from its own uv.lock); it runs on the host
# Safe to re-run.
set -euo pipefail
# shellcheck source=/dev/null
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)/setup/env.sh"

export PATH="$ENVS/uv-bin:$PATH"              # the host's uv is not bound into the container
# Not the host's uv cache: see ops/robolab_install_in_container.sh.
export UV_CACHE_DIR="$TEAM/cache/$USER/uv-isaac-container"
mkdir -p "$UV_CACHE_DIR"
export UV_PYTHON_INSTALL_DIR="$ENVS/python"
export UV_PYTHON_DOWNLOADS=never
export UV_BUILD_CONSTRAINT="$CODE/setup/build-constraints.txt"   # setuptools<81 for flatdict
python="$ENVS/python/cpython-3.11-linux-x86_64-gnu/bin/python3.11"
robolab="$EXT/RoboLab-v0.3.1"
record="$TEAM/runs/amp1_pilot/install"
mkdir -p "$record"

echo "ml-amp $(git -C "$EXT/ml-amp" rev-parse HEAD), RoboLab $(git -C "$robolab" rev-parse HEAD), $(uv --version), glibc $(ldd --version | head -n 1 | awk '{print $NF}')"

# ---- RoboLab v0.3.1 -------------------------------------------------------------------
# v0.3.1 has no uv.lock, so the first install resolves as ml-amp's docs/quickstart.md does, and
# the freeze is the record of what was installed. A re-run would resolve again and could move
# versions, so an environment that already imports is left alone; CLEARANCE_AMP_REINSTALL=1
# rebuilds it on purpose.
export UV_PROJECT_ENVIRONMENT="$ENVS/robolab-amp"
cd "$robolab"
if [ "${CLEARANCE_AMP_REINSTALL:-0}" = 1 ] || ! "$UV_PROJECT_ENVIRONMENT/bin/python" -c "import isaaclab, robolab" 2>/dev/null; then
  [ -x "$UV_PROJECT_ENVIRONMENT/bin/python" ] || uv venv --python "$python" "$UV_PROJECT_ENVIRONMENT"
  GIT_LFS_SKIP_SMUDGE=1 uv sync --extra isaac50
  uv pip freeze --python "$UV_PROJECT_ENVIRONMENT/bin/python" > "$record/robolab-freeze.txt"
else
  echo "$UV_PROJECT_ENVIRONMENT already imports isaaclab and robolab: left as installed"
fi
uv pip freeze --python "$UV_PROJECT_ENVIRONMENT/bin/python" > "$record/robolab-freeze.now.txt"
cmp -s "$record/robolab-freeze.txt" "$record/robolab-freeze.now.txt" || { echo "the environment differs from its recorded freeze" >&2; exit 1; }
rm -f "$record/robolab-freeze.now.txt"
grep -Ei '^(isaacsim|isaaclab|torch|numpy|warp-lang)==' "$record/robolab-freeze.txt"
# Standing rule: Isaac Sim 5.0 and Isaac Lab 2.2.0 only.
grep -q '^isaacsim==5\.0\.0' "$record/robolab-freeze.txt" || { echo "isaacsim is not 5.0.0" >&2; exit 1; }
grep -q '^isaaclab==2\.2\.0$' "$record/robolab-freeze.txt" || { echo "isaaclab is not 2.2.0" >&2; exit 1; }
"$UV_PROJECT_ENVIRONMENT/bin/python" -c "import isaaclab, robolab; print('import ok:', isaaclab.__file__, robolab.__file__)"

# ---- the harness ----------------------------------------------------------------------
export UV_PROJECT_ENVIRONMENT="$ENVS/amp"
cd "$EXT/ml-amp"
[ -x "$UV_PROJECT_ENVIRONMENT/bin/python" ] || uv venv --python "$python" "$UV_PROJECT_ENVIRONMENT"
uv sync --frozen
uv pip freeze --python "$UV_PROJECT_ENVIRONMENT/bin/python" > "$record/amp-freeze.txt"
du -sh "$UV_PROJECT_ENVIRONMENT"

"$ENVS/amp/bin/amp" --help | head -n 5
# The harness's own checks (amp doctor) run on the host, after this script: bubblewrap cannot
# create its namespaces inside this container, so the harness runs on the host and reaches
# this environment through ops/amp_robolab_python.sh.
