#!/usr/bin/env bash
# Run a command inside the workbench allocation (see ops/workbench.sbatch):
#   ops/in-workbench.sh <repo> [env] -- <command...>
# env: omitted or "dev" -> shared dev env (for clearance-policies: its own "policies" env);
#      "libero"/"openpi" -> <repo>/envs/<env>; "serve" -> <repo>/serve.
# Exits with the command's exit code.
set -euo pipefail
hub="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=/dev/null
source "$hub/ops/env.sh"

usage() { echo "usage: $0 <repo> [env] -- <command...>" >&2; exit 64; }
[ $# -ge 3 ] || usage
repo="$1"; shift
env="dev"
if [ "$1" != "--" ]; then env="$1"; shift; fi
[ "${1:-}" = "--" ] || usage
shift
[ $# -gt 0 ] || usage
[[ "$repo" =~ ^clearance-[a-z]+$ ]] || { echo "bad repo name: $repo" >&2; exit 64; }
[[ "$env" =~ ^[a-z0-9_]+$ ]] || { echo "bad env name: $env" >&2; exit 64; }

jobfile="$CLEARANCE_STATE_DIR/workbench_jobid"
[ -s "$jobfile" ] || { echo "no workbench: $jobfile missing; sbatch ops/workbench.sbatch" >&2; exit 69; }
jobid="$(cat "$jobfile")"
if [ "$(squeue -h -j "$jobid" -o %T 2>/dev/null)" != "RUNNING" ]; then
  echo "workbench job $jobid is not running" >&2
  exit 69
fi

workspace="$(printf '%q' "$CLEARANCE_ROOT")"
cmd="$(printf '%q ' "$@")"
read -r -d '' inner <<SCRIPT || true
cd $workspace || exit 66
source clearance-hub/ops/env.sh
for f in "\$CLEARANCE_CONFIG_DIR/claude-token.env" "\$CLEARANCE_CONFIG_DIR/secrets.env"; do
  if [ -f "\$f" ]; then set -a; source "\$f"; set +a; fi
done
cd "$repo" || exit 66
clearance_activate $repo $env || exit 69
$cmd
SCRIPT

exec srun --jobid="$jobid" --overlap --ntasks=1 bash -c "$inner"
