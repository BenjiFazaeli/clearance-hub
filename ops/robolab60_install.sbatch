#!/usr/bin/env bash
#SBATCH -J robolab60-install
#SBATCH -p ice-cpu
#SBATCH -N 1 --cpus-per-task=8 --mem=32G
#SBATCH -t 03:00:00
#SBATCH -o /storage/ice-shared/cs8803dml/project_mars_benji/logs/slurm/%x-%j.out
# Install RoboLab on Isaac Sim 6.0.1 + Isaac Lab 3.0 beta (extra isaac60) into
# $CLEARANCE_TEAM_ENVS/robolab60. CPU only; everything lands on team storage.
#   sbatch <hub>/ops/robolab60_install.sbatch     (from the workspace root)
# Only reinstall the clearance-core/sim packages from the workspace checkouts (minutes):
#   sbatch -t 00:20:00 --export=ALL,CLEARANCE_PKGS_ONLY=1 <hub>/ops/robolab60_install.sbatch
# Only add openpi-client for pi0.5 (prompt 03, step 4), touching nothing else:
#   sbatch -t 00:20:00 --export=ALL,CLEARANCE_PKGS_ONLY=1,CLEARANCE_PKGS=0,CLEARANCE_OPENPI_CLIENT=1 <hub>/ops/robolab60_install.sbatch
# The in-container half is read from this hub checkout's ops/ (CLEARANCE_HUB_OPS overrides); the
# container sees the workspace and team storage, so either location works.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?submit from the workspace root}"
# shellcheck source=/dev/null
source setup/env.sh
here="${CLEARANCE_HUB_OPS:-$CODE/clearance-hub/ops}"
[ -f "$here/robolab60_install_in_container.sh" ] || { echo "no robolab60_install_in_container.sh in $here (set CLEARANCE_HUB_OPS)" >&2; exit 64; }
exec "$CODE/setup/isaac_exec.sh" env CLEARANCE_PKGS_ONLY="${CLEARANCE_PKGS_ONLY:-0}" CLEARANCE_PKGS="${CLEARANCE_PKGS:-1}" \
  CLEARANCE_OPENPI_CLIENT="${CLEARANCE_OPENPI_CLIENT:-0}" bash "$here/robolab60_install_in_container.sh"
