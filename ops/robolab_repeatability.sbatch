#!/usr/bin/env bash
#SBATCH -J robolab-repeat
#SBATCH -N 1 --cpus-per-task=12 --mem=96G
#SBATCH -t 02:00:00
#SBATCH -o /storage/ice-shared/cs8803dml/project_mars_benji/logs/slurm/%x-%j.out
# Closed-loop repeatability floor of a RoboLab task (Block C check b, docs/context/05).
#   sbatch -p ice-gpu --gres=gpu:rtx_6000:2 clearance-hub/ops/robolab_repeatability.sbatch \
#       [task] [num_envs] [starts] [tracked objects...]
# Submit from the workspace root. Defaults: BananaInBowlTask, 2 environments, 4 starts, banana and bowl.
# Each start is a fresh simulator process that renders the first observation and asks the
# fixed-noise policy server for the first chunk; nothing is stepped. The floor is the spread
# of the image and chunk differences between starts.
# With CLEARANCE_RENDER_SWEEP=1 (pass --export=ALL,CLEARANCE_RENDER_SWEEP) the job also tries
# other render settings, two starts each, and reports whether any gives bit-identical frames.
# The rtx_6000 nodes have 6 cores per GPU; add --cpus-per-task=6 if the job waits on cores.
set -uo pipefail
task="${1:-BananaInBowlTask}"
num_envs="${2:-2}"
starts="${3:-4}"
shift 3 2>/dev/null || shift $#
tracked=("$@")
[ ${#tracked[@]} -gt 0 ] || tracked=(banana bowl)
cd "${SLURM_SUBMIT_DIR:?submit from the workspace root}"
# shellcheck source=/dev/null
source setup/env.sh

port=8000
out="$TEAM/runs/repeatability/${task}_${SLURM_JOB_ID}"
mkdir -p "$out"
export ISAAC_EXEC_PWD="$EXT/RoboLab"
export APPTAINERENV_CUDA_VISIBLE_DEVICES=0
dev="$ENVS/clearance-$USER/dev/bin/python"
nvidia-smi --query-gpu=index,name,driver_version --format=csv
echo "RoboLab $(git -C "$EXT/RoboLab" rev-parse HEAD), clearance-sim $(git -C "$CODE/clearance-sim" rev-parse HEAD)"
echo "task $task, num_envs $num_envs, starts $starts, output $out"

(
  # shellcheck source=/dev/null
  source "$CODE/clearance-hub/ops/env.sh"
  CUDA_VISIBLE_DEVICES=1 XLA_PYTHON_CLIENT_MEM_FRACTION=0.7 exec bash "$CODE/clearance-policies/servers/pi05/serve_clearance.sh" --port "$port"
) > "$out/openpi_server.log" 2>&1 &
server=$!
up=0
for _ in $(seq 1 120); do
  sleep 5
  kill -0 "$server" 2>/dev/null || break
  if "$ENVS/openpi/bin/python" -c "import socket,sys; s=socket.socket(); s.settimeout(2); sys.exit(s.connect_ex(('localhost',$port)))"; then
    up=1
    break
  fi
done
[ "$up" = 1 ] || { echo "openpi server did not come up"; tail -n 30 "$out/openpi_server.log"; kill "$server" 2>/dev/null; exit 1; }

sample() {  # config name, start tag, resets, render arguments...
  local name="$1" tag="$2" resets="$3"; shift 3
  timeout 20m "$CODE/setup/isaac_exec.sh" "$ENVS/robolab/bin/python" "$CODE/clearance-sim/scripts/robolab_first_decision.py" \
    --task "$task" --num-envs "$num_envs" --headless --remote-port "$port" --track "${tracked[@]}" \
    --out "$out/$name" --tag "$tag" --resets "$resets" "$@" > "$out/${name}_${tag}.log" 2>&1
  local rc=$?
  [ "$rc" = 0 ] || { echo "$name $tag: exit $rc"; grep -E "Traceback|Error" "$out/${name}_${tag}.log" | tail -n 5; }
  return $rc
}

status=0
echo "=== default render settings: $starts starts, 2 samples each ==="
for i in $(seq 1 "$starts"); do sample default "start$i" 2 || status=1; done
"$dev" "$CODE/clearance-sim/scripts/repeatability_floor.py" "$out/default" --out "$out/floor_default.json" || status=1

if [ "${CLEARANCE_RENDER_SWEEP:-0}" = 1 ]; then
  sweep() {  # config name, render arguments...
    local name="$1"; shift
    echo "=== render settings '$name': $* ==="
    sample "$name" start1 1 "$@" && sample "$name" start2 1 "$@" || { echo "$name: could not run"; return; }
    "$dev" "$CODE/clearance-sim/scripts/repeatability_floor.py" "$out/$name" --out "$out/floor_$name.json"
  }
  sweep performance --rendering-type performance
  sweep quality --rendering-type quality
  sweep no_aa_no_denoiser --render antialiasing_mode=Off enable_dl_denoiser=false
  sweep no_aa_no_denoiser_1spp --render antialiasing_mode=Off enable_dl_denoiser=false samples_per_pixel=1 enable_global_illumination=false enable_reflections=false enable_translucency=false enable_ambient_occlusion=false
  sweep pathtracing --renderer pathtracing
fi
kill "$server" 2>/dev/null
wait "$server" 2>/dev/null
echo "overall: $([ $status = 0 ] && echo DONE || echo FAILED)"
exit $status
