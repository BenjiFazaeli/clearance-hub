#!/usr/bin/env bash
#SBATCH -J amp-pilot
#SBATCH -N 1 --cpus-per-task=8 --mem=48G
#SBATCH -t 01:00:00
#SBATCH -o /storage/ice-shared/cs8803dml/project_mars_benji/logs/slurm/%x-%j.out
# Run AMP1 episodes on RoboLab v0.3.1 against a commander served by ops/serve_commander.sbatch.
#   sbatch -p ice-gpu --gres=gpu:rtx_6000:1 -t <limit> clearance-hub/ops/amp_pilot.sbatch <model> <tasks> [runs] [reasoning]
#     model      a key of ops/amp-models.yaml (inkling-2-small, inkling-small)
#     tasks      comma-separated RoboLab task names (e.g. BananaInBowlTask)
#     runs       episodes per task (default 1)
#     reasoning  low, high or max (default: the model's, high)
# Submit from the workspace root. One Isaac process per GPU, so N rtx_6000 run N episodes at
# a time against the same commander. Isaac renders only on the rtx_6000 nodes.
#
# Layout: the harness, its kernel sandbox (bubblewrap) and its robot server run on the host;
# the RoboLab process it starts runs inside the Isaac container through
# ops/amp_robolab_python.sh, because bubblewrap cannot create namespaces in the container and
# Isaac Lab cannot run outside it.
#
# Environment (optional):
#   CLEARANCE_COMMANDER_FILE   the server's announcement file (default: the newest
#                              $CLEARANCE_TEAM/runs/servers/commander-<model>_*)
#   CLEARANCE_AMP_OUTPUT       the run folder (default $CLEARANCE_TEAM/runs/amp1_pilot/<model>/<jobid>);
#                              reuse it to resume
#   CLEARANCE_COMMANDER_WAIT_MIN  minutes to wait for the announcement (default 60)
#   CLEARANCE_COMMANDER_STUB=1 a pipeline test without a commander: the job starts
#                              scripts/stub_commander.py (a fixed script, not a model: look, lift
#                              the tool 5 cm, end) and points <model> at it. Its episodes are
#                              not results; the default output is .../amp1_pilot/stub/<jobid>.
# Outputs: RoboLab's results under <output>/robolab/, and the harness's per-episode records and
# traces (trace/{agent,eval,kernel,robot__robolab}.jsonl: the HK21 material) under
# <output>/<config>/agentic/. Everything is on team storage.
set -euo pipefail
model="${1:?usage: amp_pilot.sbatch <model> <tasks> [runs] [reasoning]}"
tasks="${2:?usage: amp_pilot.sbatch <model> <tasks> [runs] [reasoning]}"
runs="${3:-1}"
reasoning="${4:-}"
cd "${SLURM_SUBMIT_DIR:?submit from the workspace root}"
# shellcheck source=/dev/null
source setup/env.sh

stub="${CLEARANCE_COMMANDER_STUB:-0}"
label="$model"; [ "$stub" = 1 ] && label=stub
out="${CLEARANCE_AMP_OUTPUT:-$TEAM/runs/amp1_pilot/$label/$SLURM_JOB_ID}"
home="$TEAM/cache/$USER/amp-home"
for p in "$out" "$home"; do
  case "$(readlink -m "$p")" in
    "$(readlink -m "$TEAM")"/*) ;;
    *) echo "amp-pilot: $p is not on team storage" >&2; exit 1 ;;
  esac
done
mkdir -p "$out" "$home"

if [ "$stub" = 1 ]; then
  host=127.0.0.1
  port=$((40000 + SLURM_JOB_ID % 10000))
  python3 "$CODE/clearance-hub/scripts/stub_commander.py" --port "$port" > "$out/stub_commander.log" 2>&1 &
  trap 'kill %1 2>/dev/null' EXIT
  sleep 2
  echo "STUB commander (a fixed script, not a model) at http://$host:$port/v1; output $out"
else
  # Wait for the commander's announcement, as the baseline jobs wait for their policy server.
  dir="$TEAM/runs/servers"
  file=""
  for _ in $(seq 1 $(( ${CLEARANCE_COMMANDER_WAIT_MIN:-60} * 6 ))); do
    candidate="${CLEARANCE_COMMANDER_FILE:-$(ls -t "$dir"/commander-"${model}"_* 2>/dev/null | head -n 1 || true)}"
    if [ -n "$candidate" ] && [ -s "$candidate" ]; then file="$candidate"; break; fi
    sleep 10
  done
  [ -n "$file" ] || { echo "no commander announced for $model in $dir" >&2; exit 1; }
  read -r host port < "$file"
  echo "commander $model at http://$host:$port/v1 (from $file); output $out"
fi
nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv

export AMP_ROBOLAB_ROOT="$EXT/RoboLab-v0.3.1"
export AMP_ROBOLAB_PYTHON="$CODE/clearance-hub/ops/amp_robolab_python.sh"
export AMP_MODELS_FILE="$CODE/clearance-hub/ops/amp-models.yaml"
export CLEARANCE_COMMANDER_URL="http://$host:$port/v1"
# The harness's temporary files (its driver socket among them) go inside the folder the
# container sees as /tmp; ops/amp_robolab_python.sh maps the paths.
export CLEARANCE_AMP_TMP_BASE="${TMPDIR:-/tmp}"
tmp_in="$CLEARANCE_AMP_TMP_BASE/$USER/isaac-tmp-$SLURM_JOB_ID"
mkdir -p "$tmp_in/amp"
export TMPDIR="$tmp_in/amp"
export HOME="$home"            # nothing the harness or its children write reaches the real $HOME
amp="$ENVS/amp/bin/amp"
# Two jobs on one node must not share the harness's ports.
gateway=$((20000 + SLURM_JOB_ID % 10000))
servers=$((30000 + SLURM_JOB_ID % 10000))

cd "$out"
echo "ml-amp $(git -C "$EXT/ml-amp" rev-parse HEAD) ($(git -C "$EXT/ml-amp" status --short | wc -l) patched files), RoboLab $(git -C "$AMP_ROBOLAB_ROOT" rev-parse HEAD)"

# GPUs, bubblewrap, the kernel sandbox, RoboLab, and one short real call to the commander.
"$amp" doctor --model "$model"

args=(--harness amp1_basic --prompt amp1 --model "$model" --task "$tasks" --num-runs "$runs"
      --gpus auto --output "$out" --gateway-port "$gateway" --server-base-port "$servers")
[ -n "$reasoning" ] && args+=(--reasoning "$reasoning")
start=$SECONDS
rc=0
"$amp" eval robolab "${args[@]}" || rc=$?
echo "amp eval robolab exited with status $rc after $((SECONDS - start)) s"
du -sh "$out"
# Unit records, the four trace streams and RoboLab's own files, per episode.
check=0
"$ENVS/amp/bin/python" "$CODE/clearance-hub/scripts/check_amp_episode.py" "$out" || check=$?
echo "overall: $([ "$rc" -eq 0 ] && [ "$check" -eq 0 ] && echo PASS || echo FAIL) (eval $rc, log check $check)"
[ "$rc" -ne 0 ] && exit "$rc"
exit "$check"
