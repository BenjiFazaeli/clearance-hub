#!/usr/bin/env bash
# FLUX 3 Action smoke and parallelism test on Isaac Sim 6 (L40S/A40): one FLUX server, N simulator
# jobs at once, each a multi-task line (in-process task switches) with 10 envs and the three-camera
# preset, rendered with NGX + DLSS Quality (render sweep, job 7166381).
#   bash <hub-isaac60>/ops/flux60_parallel_test.sh [render: ngx_dlssq|ngx|default] [N parallel]
# Run from the workspace root after `source clearance-hub/ops/env.sh`. Prints the job ids.
# The server is queued first and the simulators only once it runs (after:<server>): if one side
# has to idle while the other waits for a GPU, it is the single server, not N simulators.
set -euo pipefail
render="${1:-ngx_dlssq}"; n="${2:-4}"
HUB60="${CLEARANCE_HUB60:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"   # the hub checkout holding this script
batches=/storage/ice-shared/cs8803dml/project_mars_benji/runs/baseline60/flux3/parallel_test_batches.txt
lines=$(grep -c . "$batches")
server=$(sbatch --parsable -p ice-gpu --gres=gpu:1 --constraint="gpu-h100|gpu-h200|A100-80GB|gpu-l40s|gpu-a40" -t 04:00:00 \
  "$HUB60/ops/serve_policy60.sbatch" flux3)
array=$(sbatch --parsable --dependency=after:"$server" --array=0-$((lines - 1))%"$n" -t 01:50:00 \
  --export=ALL,CLEARANCE_POLICY=flux3,CLEARANCE_SERVER_FILE=/storage/ice-shared/cs8803dml/project_mars_benji/runs/servers60/flux3_${server},CLEARANCE_SERVER_WAIT_MINUTES=45,CLEARANCE_BATCH_FILE=$batches,CLEARANCE_RENDER=$render,CLEARANCE_RUN_MINUTES=100 \
  "$HUB60/ops/robolab60_baseline.sbatch")
echo "server $server  array $array  render $render  parallel $n of $lines lines"
