#!/usr/bin/env bash
# Build the Isaac Sim 6.0.1 RoboLab environment, $ENVS/robolab60, next to the 5.0 one.
# Runs INSIDE the Isaac Sim 5.0.0 container, which here supplies only glibc 2.35 and the
# driver libraries: Kit 6 runs from the pip-installed isaacsim in the venv. The isaacsim
# 6.0.1 wheels are manylinux_2_35, like 5.0's. Safe to re-run.
#   ops/robolab60_install.sbatch
# Differences from robolab_install_in_container.sh: Python 3.12, extra isaac60, no
# openpi-client (FLUX 3 Action and MolmoAct2 do not use it; it pins numpy<2), and
# clearance-core/sim from $CLEARANCE_SIM60 (default: the isaac60 worktree) so the 5.0
# environment's editable checkout is never touched.
set -euo pipefail
# shellcheck source=/dev/null
source "${CLEARANCE_WORKSPACE:-/home/hice1/$(id -un)/scratch/DML_F26/main_proj}/setup/env.sh"   # sets USER, which --cleanenv drops

export PATH="$ENVS/uv-bin:$PATH"
export UV_CACHE_DIR="$TEAM/cache/$USER/uv-isaac-container"     # container-only cache, see the 5.0 script
mkdir -p "$UV_CACHE_DIR"
export UV_PYTHON_INSTALL_DIR="$ENVS/python/uv"
export UV_PYTHON_DOWNLOADS=never
export UV_BUILD_CONSTRAINT="$CODE/setup/build-constraints.txt"   # setuptools<81 for flatdict
export UV_PROJECT_ENVIRONMENT="$ENVS/robolab60"
python="$ENVS/python/uv/cpython-3.12.15-linux-x86_64-gnu/bin/python3.12"
sim_src="${CLEARANCE_SIM60:-$TEAM/cache/mfazaeli3/worktrees/clearance-sim-isaac60}"
core_src="${CLEARANCE_CORE60:-$CODE/clearance-core}"

cd "$EXT/RoboLab"
echo "RoboLab $(git rev-parse HEAD), $(uv --version), glibc $(ldd --version | head -n 1 | awk '{print $NF}'), cache $UV_CACHE_DIR"
echo "clearance-sim from $sim_src ($(git -C "$sim_src" rev-parse --short HEAD)), clearance-core from $core_src"
[ -x "$UV_PROJECT_ENVIRONMENT/bin/python" ] || uv venv --python "$python" "$UV_PROJECT_ENVIRONMENT"

GIT_LFS_SKIP_SMUDGE=1 uv sync --frozen --python "$python" --extra isaac60 --extra test
uv pip install --python "$UV_PROJECT_ENVIRONMENT/bin/python" --no-deps -e "$core_src" -e "$sim_src"
# RoboLab's websocket transport (the FLUX 3 Action client, policies/cosmos3) imports websockets,
# which the isaac60 extra does not pull in (job 7168547_0); 17.1 is the version uv.lock pins.
uv pip install --python "$UV_PROJECT_ENVIRONMENT/bin/python" "websockets==17.1"

uv pip list --python "$UV_PROJECT_ENVIRONMENT/bin/python" --format=freeze | grep -Ei '^(isaacsim|isaaclab|robolab|torch|numpy|warp-lang|websockets|msgpack|imageio-ffmpeg)=' || true
"$UV_PROJECT_ENVIRONMENT/bin/python" -c "import isaaclab, robolab, clearance_core, clearance_sim; print('import ok:', isaaclab.__file__, robolab.__file__, clearance_sim.__file__)"
du -sh "$UV_PROJECT_ENVIRONMENT"
