#!/usr/bin/env bash
#SBATCH -J robolab60-install
#SBATCH -p ice-cpu
#SBATCH -N 1 --cpus-per-task=8 --mem=32G
#SBATCH -t 03:00:00
#SBATCH -o /storage/ice-shared/cs8803dml/project_mars_benji/logs/slurm/%x-%j.out
# Install RoboLab on Isaac Sim 6.0.1 + Isaac Lab 3.0 beta (extra isaac60) into
# $CLEARANCE_TEAM_ENVS/robolab60. CPU only; everything lands on team storage.
#   sbatch <hub>/ops/robolab60_install.sbatch     (from the workspace root)
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?submit from the workspace root}"
# shellcheck source=/dev/null
source setup/env.sh
here=/storage/ice-shared/cs8803dml/project_mars_benji/cache/mfazaeli3/worktrees/clearance-hub-isaac60/ops   # the isaac60 worktree (team storage, visible in the container)
exec "$CODE/setup/isaac_exec.sh" bash "$here/robolab60_install_in_container.sh"
