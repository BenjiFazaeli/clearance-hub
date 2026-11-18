#!/usr/bin/env bash
#SBATCH -J amp-install
#SBATCH -p ice-cpu
#SBATCH -N 1 --cpus-per-task=8 --mem=32G
#SBATCH -t 03:00:00
#SBATCH -o /storage/ice-shared/cs8803dml/project_mars_benji/logs/slurm/%x-%j.out
# Install the AMP1 harness (apple-aiml-research/ml-amp) and the RoboLab v0.3.1 stack it is
# pinned to.
#   sbatch clearance-hub/ops/amp_install.sbatch      (from the workspace root)
# Needs the checkout at $CLEARANCE_THIRD_PARTY/ml-amp and the Isaac Sim 5.0.0 image. CPU only.
# Everything lands on team storage:
#   $EXT/RoboLab-v0.3.1    RoboLab at AMP's pin (the v0.3.3 checkout in $EXT/RoboLab is not touched)
#   $ENVS/robolab-amp      its isaac50 environment (container only, like $ENVS/robolab)
#   $ENVS/amp              the harness's own environment (runs on the host)
# Safe to re-run.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?submit from the workspace root}"
# shellcheck source=/dev/null
source setup/env.sh

amp_commit=ba7035c285ef8bc40279bf99d335f997442a0968
robolab_commit=9db0aaf09d9fe5d4f37b168320788258c7012463   # v0.3.1, ml-amp Makefile ROBOLAB_COMMIT
robolab="$EXT/RoboLab-v0.3.1"

# Nothing large may land on scratch or in $HOME.
for p in "$EXT" "$ENVS" "$TEAM/cache/$USER" "$APPTAINER_CACHEDIR"; do
  case "$(readlink -m "$p")" in
    "$(readlink -m "$HOME")"/* | "$(readlink -m "$CODE")"/* | /storage/ice1/*)
      echo "amp-install: $p resolves outside team storage" >&2; exit 1 ;;
  esac
done
df -h "$TEAM" | tail -n 1

head="$(git -C "$EXT/ml-amp" rev-parse HEAD)"
[ "$head" = "$amp_commit" ] || { echo "ml-amp is at $head, not the pinned $amp_commit" >&2; exit 1; }
# Clearance changes to the harness are patch files, applied on top of the pin.
bash "$CODE/clearance-hub/ops/amp_apply_patches.sh"

# The clone runs on the host: the container has no git-lfs, and RoboLab's assets are LFS files.
if [ ! -e "$robolab/.git" ]; then
  git clone --quiet https://github.com/NVlabs/RoboLab.git "$robolab"
  git -C "$robolab" -c advice.detachedHead=false checkout --quiet "$robolab_commit"
fi
head="$(git -C "$robolab" rev-parse HEAD)"
[ "$head" = "$robolab_commit" ] || { echo "$robolab is at $head, not the pinned $robolab_commit" >&2; exit 1; }
git -C "$robolab" lfs pull
du -sh "$robolab"

"$CODE/setup/isaac_exec.sh" bash "$CODE/clearance-hub/ops/amp_install_in_container.sh"

# The harness's own checks, on the host, where it runs: glibc (a warning here: the host has
# 2.34, and only RoboLab needs 2.35), bubblewrap, the kernel sandbox, the RoboLab checkout,
# and RoboLab's environment through the container wrapper. The GPU and model checks belong
# to a GPU job with a live server (ops/amp_pilot.sbatch): this is a CPU node and no commander
# is being served.
export AMP_ROBOLAB_ROOT="$robolab"
export AMP_ROBOLAB_PYTHON="$CODE/clearance-hub/ops/amp_robolab_python.sh"
"$ENVS/amp/bin/amp" doctor --skip gpus --skip model --skip model-call
echo "overall: DONE"
