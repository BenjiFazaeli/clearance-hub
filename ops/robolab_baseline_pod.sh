#!/usr/bin/env bash
# One baseline "pod": two RoboLab simulator halves and the policy server they share, allocated
# together as a heterogeneous Slurm job (components 0 and 1: one rtx_6000 each; component 2:
# the server GPU). The server lives exactly as long as its simulators, so no server idles or
# dies under a running batch, and the pod's GPU time is 3 GPUs x its time limit, which is what
# the QOS cap counts (docs/throughput.md). Used for executors whose server carries about two
# jobs (MolmoAct2, FLUX 3 Action); pi0.5 shares one server across a plain array instead.
#
# Submit through ops/submit_pod.sh, from the workspace root:
#   clearance-hub/ops/submit_pod.sh <molmoact2|flux3|pi05> <batch file> <line a> <line b> [minutes]
# Arguments here: <policy> <batch file> <line a> <line b>; lines are 1-based lines of the batch
# file (tasks separated by spaces); <line b> may be 0 for a pod with one half.
set -uo pipefail
policy="${1:?policy}"; batch_file="${2:?batch file}"; line_a="${3:?line a}"; line_b="${4:?line b}"
cd "${SLURM_SUBMIT_DIR:?submit from the workspace root}"
# shellcheck source=/dev/null
source clearance-hub/ops/env.sh
logs="$CLEARANCE_TEAM/logs/slurm"
records="$CLEARANCE_TEAM/runs/baseline/$policy/records"
mkdir -p "$records"

case "$policy" in
  pi05|molmoact2|flux3) launcher="clearance-policies/servers/$policy/serve_clearance.sh" ;;
  *) echo "unknown policy '$policy'" >&2; exit 64 ;;
esac
server_host="${SLURM_JOB_NODELIST_HET_GROUP_2:?not a three-component heterogeneous job}"
port=$((8000 + SLURM_JOB_ID % 1000))
echo "pod $SLURM_JOB_ID: $policy, lines $line_a and $line_b of $batch_file, server on $server_host:$port"

# Absolute /bin/bash: a step on another component does not resolve a bare "bash" (job 7135141).
srun --het-group=2 -N1 -n1 --export=ALL /bin/bash -c "export PATH=/usr/local/bin:/usr/bin:/bin:\$PATH; source clearance-hub/ops/env.sh && nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader && exec bash $launcher --port $port --record-dir $records" \
  > "$logs/baseline-pod-$SLURM_JOB_ID-server.out" 2>&1 &
server=$!
trap 'kill "$server" 2>/dev/null' EXIT TERM INT
up=1
for _ in $(seq 1 240); do
  sleep 5
  kill -0 "$server" 2>/dev/null || { echo "server step ended before listening"; tail -n 20 "$logs/baseline-pod-$SLURM_JOB_ID-server.out"; exit 1; }
  if python3 -c "import socket,sys; s=socket.socket(); s.settimeout(3); sys.exit(s.connect_ex(('$server_host',$port)))"; then up=0; break; fi
done
[ "$up" = 0 ] || { echo "server did not listen within 20 minutes"; exit 1; }
echo "server listening after ${SECONDS}s"

# Every step of a heterogeneous job sees the leader's job id, so the halves get their own run
# ids (<job id>a, <job id>b): separate output folders and separate batch tags.
half() {  # half <het group> <line> <suffix>: one simulator process on that component
  local group="$1" line="$2" tasks
  tasks="$(sed -n "${line}p" "$batch_file")"
  [ -n "$tasks" ] || { echo "line $line of $batch_file is empty"; return 64; }
  # shellcheck disable=SC2086
  srun --het-group="$group" -N1 -n1 --export="ALL,CLEARANCE_POLICY=$policy,CLEARANCE_SERVER=$server_host:$port,CLEARANCE_RUN_ID=${SLURM_JOB_ID}$3" \
    /bin/bash -c 'export PATH=/usr/local/bin:/usr/bin:/bin:$PATH; exec /bin/bash clearance-hub/ops/robolab_baseline.sbatch "$@"' pod-half $tasks > "$logs/baseline-pod-$SLURM_JOB_ID-half$group.out" 2>&1
}
half 0 "$line_a" a & pid_a=$!
rc_b=0
if [ "$line_b" != 0 ]; then half 1 "$line_b" b & pid_b=$!; wait "$pid_b"; rc_b=$?; fi
wait "$pid_a"; rc_a=$?
for group in 0 1; do
  [ -f "$logs/baseline-pod-$SLURM_JOB_ID-half$group.out" ] && grep -hE "^policy |episode\(s\)|^batch:|^overall" "$logs/baseline-pod-$SLURM_JOB_ID-half$group.out" | sed "s/^/half $group: /"
done
echo "pod $SLURM_JOB_ID: half 0 exit $rc_a, half 1 exit $rc_b"
[ "$rc_a" = 0 ] && [ "$rc_b" = 0 ]
