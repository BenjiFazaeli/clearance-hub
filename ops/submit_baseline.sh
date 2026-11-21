#!/usr/bin/env bash
# Submit baseline RoboLab jobs by hand on either simulator stack. Run from the workspace root
# after `source clearance-hub/ops/env.sh`.
#
#   clearance-hub/ops/submit_baseline.sh --stack isaac5|isaac6 --policy pi05|molmoact2|flux3 \
#       [--server] [--server-file GLOB | --server-addr HOST:PORT] [-t MINUTES] [--render R] \
#       [--retry-wait MINUTES] [--array SPEC] (--batch-file FILE | TASK...)
#
#   --stack isaac5   Isaac Sim 5.0: $ENVS/robolab, rtx_6000 only, ops/robolab_baseline.sbatch,
#                    output baseline_<policy>/, servers announced in runs/servers/.
#   --stack isaac6   Isaac Sim 6.0.1: $ENVS/robolab60, l40s or a40, ops/robolab60_baseline.sbatch,
#                    output baseline60_<policy>/, servers in runs/servers60/, render ngx_dlssq.
#   --server         also start a policy server for this stack (ops/serve_policy*.sbatch) and point
#                    the simulators at it; otherwise they take any announced server of the policy.
#   --batch-file F   one batch line per array element (--array SPEC, default every line, %4 at once).
#   --retry-wait M   isaac6 only: minutes a failed run holds its GPU for a signalled retry (default 0
#                    for hand sweeps; 20 when debugging, see the GPU-hold rule in the clearance-run skill).
#   --dry-run        print the sbatch commands (one per line, on stderr) instead of submitting.
# Job names stay the scripts' defaults (robolab-baseline / baseline60), so the sweep feeder never
# takes hand-submitted jobs for its own.
set -euo pipefail
stack=isaac5 policy="" server=0 server_file="" server_addr="" minutes="" render="" retry="" array="" batch="" dry=0
tasks=()
while [ $# -gt 0 ]; do
  case "$1" in
    --stack) stack=$2; shift 2 ;;
    --policy) policy=$2; shift 2 ;;
    --server) server=1; shift ;;
    --server-file) server_file=$2; shift 2 ;;
    --server-addr) server_addr=$2; shift 2 ;;
    -t) minutes=$2; shift 2 ;;
    --render) render=$2; shift 2 ;;
    --retry-wait) retry=$2; shift 2 ;;
    --array) array=$2; shift 2 ;;
    --batch-file) batch=$2; shift 2 ;;
    --dry-run) dry=1; shift ;;
    -h|--help) sed -n '2,20p' "$0"; exit 0 ;;
    --*) echo "unknown option $1" >&2; exit 64 ;;
    *) tasks+=("$1"); shift ;;
  esac
done
[ -n "$policy" ] || { echo "--policy is required" >&2; exit 64; }
[ -n "$batch" ] || [ ${#tasks[@]} -gt 0 ] || { echo "give tasks or --batch-file" >&2; exit 64; }
[ -f setup/env.sh ] || { echo "run from the workspace root" >&2; exit 64; }
T="${CLEARANCE_TEAM:?source clearance-hub/ops/env.sh first}"
if [ "$dry" = 1 ]; then sbatch() { echo "sbatch $*" >&2; echo "DRY-$RANDOM"; }; fi
case "$stack" in
  isaac5) script=clearance-hub/ops/robolab_baseline.sbatch; serve=clearance-hub/ops/serve_policy.sbatch
          sim_res=(-p ice-gpu --gres=gpu:rtx_6000:1); servers=servers; minutes=${minutes:-190} ;;
  isaac6) script=clearance-hub/ops/robolab60_baseline.sbatch; serve=clearance-hub/ops/serve_policy60.sbatch
          # Same GPUs as feeder.STACKS["isaac6"] (tests/test_submit_baseline.py checks they agree).
          sim_res=(-p ice-gpu,ice-bw-gpu --gres=gpu:1 "--constraint=gpu-l40s|gpu-a40|gpu-rtxpro-blackwell"); servers=servers60; minutes=${minutes:-190} ;;
  *) echo "--stack must be isaac5 or isaac6" >&2; exit 64 ;;
esac
case "$policy" in
  pi05) srv_con="gpu-l40s|gpu-h100|gpu-h200|gpu-a100" ;;
  molmoact2) srv_con="gpu-l40s|gpu-h100|gpu-h200|gpu-a100|gpu-a40" ;;
  flux3) srv_con="gpu-l40s|gpu-h100|gpu-h200|gpu-a40|A100-80GB" ;;
  *) echo "unknown policy $policy" >&2; exit 64 ;;
esac
exports="ALL,CLEARANCE_POLICY=$policy,CLEARANCE_RUN_MINUTES=$((minutes - 15)),CLEARANCE_SERVER_WAIT_MINUTES=45"
dep=()
if [ "$server" = 1 ]; then
  sid=$(sbatch --parsable -p ice-gpu --gres=gpu:1 --constraint="$srv_con" -t "$((minutes + 60))" "$serve" "$policy")
  sid=$(echo "$sid" | tail -n 1); echo "server $sid ($serve $policy)"
  server_file="$T/runs/$servers/${policy}_${sid}"
  dep=(--dependency=after:"$sid")
fi
if [ -n "$server_addr" ]; then exports="$exports,CLEARANCE_SERVER=$server_addr"
else exports="$exports,CLEARANCE_SERVER_FILE=${server_file:-$T/runs/$servers/${policy}_*}"; fi
[ -n "$render" ] && exports="$exports,CLEARANCE_RENDER=$render"
if [ "$stack" = isaac6 ]; then exports="$exports,CLEARANCE_RETRY_WAIT_MINUTES=${retry:-0}"; fi
if [ -n "$batch" ]; then
  lines=$(grep -c . "$batch")
  jid=$(sbatch --parsable "${dep[@]}" "${sim_res[@]}" -t "$minutes" --array="${array:-0-$((lines - 1))%4}" \
        --export="$exports,CLEARANCE_BATCH_FILE=$batch" "$script")
  jid=$(echo "$jid" | tail -n 1); echo "array $jid: $lines line(s) of $batch on $stack"
else
  jid=$(sbatch --parsable "${dep[@]}" "${sim_res[@]}" -t "$minutes" --export="$exports" "$script" "${tasks[@]}")
  jid=$(echo "$jid" | tail -n 1); echo "job $jid: ${tasks[*]} on $stack"
fi
