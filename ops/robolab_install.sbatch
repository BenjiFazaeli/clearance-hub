#!/usr/bin/env bash
#SBATCH -J robolab-install
#SBATCH -p ice-cpu
#SBATCH -N 1 --cpus-per-task=8 --mem=32G
#SBATCH -t 03:00:00
#SBATCH -o /storage/ice-shared/cs8803dml/project_mars_benji/logs/slurm/%x-%j.out
# Install RoboLab (Isaac Sim 5.0.0 + Isaac Lab 2.2.0) into $CLEARANCE_TEAM_ENVS/robolab.
#   sbatch clearance-hub/ops/robolab_install.sbatch      (from the workspace root)
# Needs the checkout at $CLEARANCE_THIRD_PARTY/RoboLab and the Isaac Sim 5.0.0 image.
# CPU only. Everything lands on team storage: env, uv cache, checkout.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?submit from the workspace root}"
# setup/env.sh gives $CODE, the workspace path that isaac_exec.sh binds into the container.
# shellcheck source=/dev/null
source setup/env.sh
# The build runs inside the container; see robolab_install_in_container.sh for why.
exec "$CODE/setup/isaac_exec.sh" bash "$CODE/clearance-hub/ops/robolab_install_in_container.sh"
