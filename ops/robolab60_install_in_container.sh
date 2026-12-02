#!/usr/bin/env bash
# Build the Isaac Sim 6.0.1 RoboLab environment, $ENVS/robolab60, next to the 5.0 one.
# Runs INSIDE the Isaac Sim 5.0.0 container, which here supplies only glibc 2.35 and the
# driver libraries: Kit 6 runs from the pip-installed isaacsim in the venv. The isaacsim
# 6.0.1 wheels are manylinux_2_35, like 5.0's. Safe to re-run.
#   ops/robolab60_install.sbatch
# Differences from robolab_install_in_container.sh: Python 3.12, extra isaac60, no
# openpi-client (FLUX 3 Action and MolmoAct2 do not use it; it pins numpy<2), and
# clearance-core/sim installed NON-editable from the submitting user's workspace checkouts,
# $CODE/clearance-{core,sim} (override: CLEARANCE_CORE60, CLEARANCE_SIM60, passed in by
# ops/robolab60_install.sbatch; see its header).
#
# Why non-editable: this env is shared, and an editable install puts one source path on every
# user's sys.path; a path in one user's scratch is unreadable to the other (scratch is 700).
# A regular install copies the code into the env, so the source checkout only matters at
# install time and each user can install from their own scratch. The installed commits are
# recorded in $ENVS/robolab60/clearance-install.txt. Update between sweeps, never during one
# (a running sweep imports what is installed): re-run with CLEARANCE_PKGS_ONLY=1.
#
# CLEARANCE_PKGS_ONLY=1 skips the venv, the RoboLab sync and websockets and only reinstalls
# the two clearance packages (seconds, and safe beside running jobs, which have already imported).
# CLEARANCE_PKGS=0 leaves the clearance packages alone; CLEARANCE_OPENPI_CLIENT=1 adds openpi-client
# for pi0.5 (below). To add only the client: CLEARANCE_PKGS_ONLY=1 CLEARANCE_PKGS=0 CLEARANCE_OPENPI_CLIENT=1.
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
sim_src="${CLEARANCE_SIM60:-$CODE/clearance-sim}"
core_src="${CLEARANCE_CORE60:-$CODE/clearance-core}"
record="$UV_PROJECT_ENVIRONMENT/clearance-install.txt"
if [ "${CLEARANCE_PKGS:-1}" = 1 ]; then
  # Read both commits before installing anything: a source whose git directory the container cannot
  # read stops the job here instead of leaving an empty commit in the record.
  core_rev=$(git -C "$core_src" rev-parse HEAD) || { echo "cannot read the commit of $core_src inside the container" >&2; exit 64; }
  sim_rev=$(git -C "$sim_src" rev-parse HEAD) || { echo "cannot read the commit of $sim_src inside the container" >&2; exit 64; }
fi

cd "$EXT/RoboLab"
echo "RoboLab $(git rev-parse HEAD), $(uv --version), glibc $(ldd --version | head -n 1 | awk '{print $NF}'), cache $UV_CACHE_DIR"
if [ "${CLEARANCE_PKGS:-1}" = 1 ]; then
  echo "clearance-sim from $sim_src (${sim_rev:0:7}), clearance-core from $core_src (${core_rev:0:7})"
fi
if [ "${CLEARANCE_PKGS_ONLY:-0}" != 1 ]; then
  [ -x "$UV_PROJECT_ENVIRONMENT/bin/python" ] || uv venv --python "$python" "$UV_PROJECT_ENVIRONMENT"
  GIT_LFS_SKIP_SMUDGE=1 uv sync --frozen --python "$python" --extra isaac60 --extra test
fi
if [ "${CLEARANCE_PKGS:-1}" = 1 ]; then
  uv pip install --python "$UV_PROJECT_ENVIRONMENT/bin/python" --no-deps \
    --reinstall-package clearance-core --reinstall-package clearance-sim "$core_src" "$sim_src"
  kept=$(grep '^openpi-client ' "$record" 2>/dev/null || true)   # an earlier openpi-client install stays recorded
  {
    echo "installed $(date -u +%FT%TZ) by $USER"
    echo "clearance-core $core_rev from $core_src"
    echo "clearance-sim $sim_rev from $sim_src"
    if [ -n "$kept" ]; then echo "$kept"; fi
  } > "$record"
else
  echo "CLEARANCE_PKGS=0: the clearance packages are left as installed"
fi
# pi0.5 on Isaac Sim 6 (prompt 03, step 4): RoboLab's pi0-family client imports openpi-client, which
# pins numpy<2 for no reason that applies here (it only packs arrays with msgpack-numpy, present in
# this env). It is installed without its dependencies, non-editable from the team checkout, and
# imported once as a check. Opt in with CLEARANCE_OPENPI_CLIENT=1 (safe beside running jobs).
if [ "${CLEARANCE_OPENPI_CLIENT:-0}" = 1 ]; then
  uv pip install --python "$UV_PROJECT_ENVIRONMENT/bin/python" dm-tree
  uv pip install --python "$UV_PROJECT_ENVIRONMENT/bin/python" --no-deps --reinstall-package openpi-client \
    "$EXT/openpi/packages/openpi-client"
  "$UV_PROJECT_ENVIRONMENT/bin/python" -c '
import numpy, openpi_client, openpi_client.websocket_client_policy, openpi_client.image_tools
from openpi_client import msgpack_numpy
packer = msgpack_numpy.Packer()
sample = {"a": numpy.arange(6, dtype=numpy.float32).reshape(2, 3), "s": "text"}
back = msgpack_numpy.unpackb(packer.pack(sample))
assert (back["a"] == sample["a"]).all() and back["s"] == "text"
print("openpi-client imports and packs arrays with numpy", numpy.__version__)'
  echo "openpi-client $(git -C "$EXT/openpi" rev-parse --short HEAD) from $EXT/openpi/packages/openpi-client, installed $(date -u +%FT%TZ) by $USER" \
    >> "$record"
fi
if [ "${CLEARANCE_PKGS_ONLY:-0}" != 1 ]; then
  # RoboLab's websocket transport (the FLUX 3 Action client, policies/cosmos3) imports websockets,
  # which the isaac60 extra does not pull in (job 7168547_0); 17.1 is the version uv.lock pins.
  uv pip install --python "$UV_PROJECT_ENVIRONMENT/bin/python" "websockets==17.1"
fi

uv pip list --python "$UV_PROJECT_ENVIRONMENT/bin/python" --format=freeze | grep -Ei '^(isaacsim|isaaclab|robolab|torch|numpy|warp-lang|websockets|msgpack|imageio-ffmpeg)=' || true
"$UV_PROJECT_ENVIRONMENT/bin/python" -c "import isaaclab, robolab, clearance_core, clearance_sim; print('import ok:', isaaclab.__file__, robolab.__file__, clearance_sim.__file__)"
du -sh "$UV_PROJECT_ENVIRONMENT"
