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
# Install the clearance packages from other checkouts than $CODE/clearance-{core,sim}, for example
# clean clones of main while the workspace checkouts are on a feature branch:
#   sbatch -t 00:20:00 --export=ALL,CLEARANCE_PKGS_ONLY=1,CLEARANCE_CORE60=<core>,CLEARANCE_SIM60=<sim> <hub>/ops/robolab60_install.sbatch
# This job resolves both paths and passes them into the container, which starts with --cleanenv and
# would otherwise never see them. Each must be a checkout whose git directory the container can read
# (a clone on team storage works; a `git worktree` of a scratch checkout does not, because its git
# directory lies under /storage/ice1, which the container does not mount). The job log names each
# source's branch and commit before anything is installed.
# The in-container half is read from this hub checkout's ops/ (CLEARANCE_HUB_OPS overrides); the
# container sees the workspace and team storage, so either location works.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?submit from the workspace root}"
# shellcheck source=/dev/null
source setup/env.sh
here="${CLEARANCE_HUB_OPS:-$CODE/clearance-hub/ops}"
[ -f "$here/robolab60_install_in_container.sh" ] || { echo "no robolab60_install_in_container.sh in $here (set CLEARANCE_HUB_OPS)" >&2; exit 64; }
core_src="${CLEARANCE_CORE60:-$CODE/clearance-core}"
sim_src="${CLEARANCE_SIM60:-$CODE/clearance-sim}"
if [ "${CLEARANCE_PKGS:-1}" = 1 ]; then
  for pair in "clearance-core:$core_src" "clearance-sim:$sim_src"; do
    name="${pair%%:*}" src="${pair#*:}"
    rev=$(git -C "$src" rev-parse --short HEAD) || { echo "$name source $src is not a git checkout" >&2; exit 64; }
    dirty=""
    [ -z "$(git -C "$src" status --porcelain --untracked-files=no)" ] || dirty=", with uncommitted changes (installed too)"
    branch=$(git -C "$src" branch --show-current)
    echo "$name source $src: ${branch:-detached HEAD}, commit $rev$dirty"
  done
fi
exec "$CODE/setup/isaac_exec.sh" env CLEARANCE_PKGS_ONLY="${CLEARANCE_PKGS_ONLY:-0}" CLEARANCE_PKGS="${CLEARANCE_PKGS:-1}" \
  CLEARANCE_OPENPI_CLIENT="${CLEARANCE_OPENPI_CLIENT:-0}" CLEARANCE_CORE60="$core_src" CLEARANCE_SIM60="$sim_src" \
  bash "$here/robolab60_install_in_container.sh"
