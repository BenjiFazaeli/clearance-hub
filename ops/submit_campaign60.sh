#!/usr/bin/env bash
# Submit campaign cells of prompt 03 on Isaac Sim 6.0.1: one policy server per executor, started with the
# request store (decision 12), and one ops/campaign60.sbatch job per variant task (resumable at episode
# level). Partitions, GPU names, time limits, episodes per cell and the storage floor come from the run
# config, ops/campaign60.yaml. Run from the workspace root after `source clearance-hub/ops/env.sh`.
#
#   clearance-hub/ops/submit_campaign60.sh [--submit] --executor <pi05|flux3_action|scripted_ref> \
#       --set DIR [--set DIR ...] [--episodes N] [--envs E] [--profile scene|baseline|scripted] \
#       [--keepout none|geometric|semantic --radius METRES] [--server-file GLOB | --no-server] \
#       [--after JOB] [--checkout] [--root DIR] [--config FILE] [--server-time T] [--sim-time T] [--note TEXT] \
#       <variant task> [<variant task> ...]
#
#   --set DIR       a compiled variant set (its tasks/ folder is linked out of generated/, which RoboLab skips);
#                   the set's spec hash is the episodes' layout id (template_id)
#   --server-file   attach to an announced server instead of starting one (a glob under $TEAM/runs/servers60/)
#   --no-server     start none (scripted_ref never has one)
#   --keepout       scripted_ref only: the keep-out mode, with --radius; one job per mode (run the script per mode)
#   --root          run folders (default $TEAM/runs/campaign60); a cell's folder is <root>/<executor>/<variant>
#                   (<root>/scripted_ref-<mode>/<variant> for the scripted reference: one folder per keep-out mode)
#   --server-time, --sim-time   time limits instead of the run config's (a smoke, a short cell)
#   --lane          the lane submitting (docs/tandem.md; default $CLEARANCE_LANE, else "unassigned"), for the ledger
#   --submit        submit; without it, print the sbatch commands (a dry run: nothing is linked or submitted)
# Each cell's job prunes undone episodes and runs only those, so naming a cell again resumes it.
# Storage: before the batch, the shared ledger ($CLEARANCE_TEAM/coord/storage_ledger.tsv, scripts/storage_ledger.py)
# sums the projections of every user's pending and running jobs and refuses the batch when free space less that
# sum and this batch falls below the run config's floor; every submitted cell is appended to the ledger.
set -euo pipefail
executor=""; sets=(); episodes=""; envs=""; profile=""; keepout=""; radius=""; server_file=""; no_server=0
after=""; source=installed; root=""; config=""; note=""; submit=0; server_time=""; sim_time=""; lane="${CLEARANCE_LANE:-unassigned}"
while [ $# -gt 0 ]; do
  case "$1" in
    --submit) submit=1; shift ;;
    --executor) executor=$2; shift 2 ;;
    --set) sets+=("$2"); shift 2 ;;
    --episodes) episodes=$2; shift 2 ;;
    --envs) envs=$2; shift 2 ;;
    --profile) profile=$2; shift 2 ;;
    --keepout) keepout=$2; shift 2 ;;
    --radius) radius=$2; shift 2 ;;
    --server-file) server_file=$2; shift 2 ;;
    --no-server) no_server=1; shift ;;
    --after) after=$2; shift 2 ;;
    --checkout) source=checkout; shift ;;
    --root) root=$2; shift 2 ;;
    --config) config=$2; shift 2 ;;
    --note) note=$2; shift 2 ;;
    --server-time) server_time=$2; shift 2 ;;
    --sim-time) sim_time=$2; shift 2 ;;
    --lane) lane=$2; shift 2 ;;
    -h|--help) sed -n '2,22p' "$0"; exit 0 ;;
    --*) echo "unknown option $1" >&2; exit 64 ;;
    *) break ;;
  esac
done
[ -n "$executor" ] || { echo "--executor is required" >&2; exit 64; }
[ $# -gt 0 ] || { echo "name at least one variant task" >&2; exit 64; }
# shellcheck source=/dev/null
source setup/env.sh >/dev/null
hub="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
config="${config:-$hub/ops/campaign60.yaml}"
dev="${ENVS:-}/clearance-${USER:-}/dev/bin/python"; [ -x "$dev" ] || dev=python3
eval "$("$dev" "$hub/scripts/campaign60.py" settings "$config" "$executor")"
T="${TEAM:-${CLEARANCE_TEAM:?}}"
root="${root:-$T/runs/campaign60}"
episodes="${episodes:-$CFG_EPISODES}"; envs="${envs:-$CFG_ENVS}"
server_time="${server_time:-${CFG_SERVER_TIME:-}}"; sim_time="${sim_time:-$CFG_SIM_TIME}"
case "$CFG_POLICY" in
  scripted_ref) no_server=1; profile="${profile:-scripted}"
    [ -n "$keepout" ] && [ -n "$radius" ] || { echo "scripted_ref needs --keepout and --radius" >&2; exit 64; } ;;
  *) profile="${profile:-scene}" ;;
esac
case "$profile" in scene|baseline|scripted) ;; *) echo "--profile must be scene, baseline or scripted" >&2; exit 64 ;; esac

# Variant tasks: each must be a task of one of the sets (or, with --profile baseline, any name).
dirs=(); template=""
for set_dir in "${sets[@]}"; do
  [ -f "$set_dir/manifest.json" ] || { echo "$set_dir is not a compiled set (no manifest.json)" >&2; exit 64; }
  set_dir="$(cd "$set_dir" && pwd)"
  hash="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["spec_hash"][:12])' "$set_dir/manifest.json")"
  links="$T/cache/${USER:-nouser}/robolab_task_links/$(basename "$(dirname "$set_dir")")_$(basename "$set_dir")"
  dirs+=("$links")
  for task in "$@"; do [ -e "$set_dir/tasks/$task.py" ] && template="${template:-$hash}"; done
  if [ "$submit" = 1 ]; then
    mkdir -p "$links"
    for f in "$set_dir"/tasks/*.py; do ln -sfn "$f" "$links/$(basename "$f")"; done
  fi
done
for task in "$@"; do
  found=no
  for set_dir in "${sets[@]}"; do [ -e "$set_dir/tasks/$task.py" ] && found=yes; done
  [ "$found" = yes ] || [ "$profile" = baseline ] || { echo "task $task is in none of the sets (use --profile baseline for an original task)" >&2; exit 1; }
done
[ -n "$template" ] || template="${CLEARANCE_TEMPLATE_ID:-base}"

run() { if [ "$submit" = 1 ]; then "$@"; else echo "$*" >&2; echo "DRYRUN"; fi; }
# The shared storage ledger: this batch against the floor, with every user's live commitments.
batch_bytes=$(python3 -c 'import sys; print(int(round(float(sys.argv[1]) * 1024 * 1024 * int(sys.argv[2]) * int(sys.argv[3]))))' "$CFG_BYTES_PER_EPISODE_MB" "$episodes" "$#")
# CLEARANCE_LEDGER_FLOOR_GB overrides the run config's floor (a dry run on a small disk, such as the CI runner).
"$dev" "$hub/scripts/storage_ledger.py" gate --team "$T" --batch-bytes "$batch_bytes" --floor-gb "${CLEARANCE_LEDGER_FLOOR_GB:-$CFG_FLOOR_FREE_GB}" || { echo "REFUSED (storage ledger): nothing submitted" >&2; exit 75; }
store="$root/request_store/$executor"
server=""; server_glob="$server_file"
if [ "$no_server" = 0 ] && [ -z "$server_file" ]; then
  dep=(); [ -n "$after" ] && dep=(--dependency="afterok:$after")
  server=$(run sbatch --parsable -J "serve60-$executor" -p "$CFG_SERVER_PARTITION" --gres="$CFG_SERVER_GRES" --constraint="$CFG_SERVER_CONSTRAINT" \
    -t "$server_time" "${dep[@]}" --export=ALL,HF_HUB_OFFLINE=1 clearance-hub/ops/serve_policy60.sbatch "$CFG_POLICY" --record-dir "$store")
  server_glob="$T/runs/servers60/${CFG_POLICY}_$server"
fi
exp="ALL,CLEARANCE_CAMPAIGN_CONFIG=$config,CLEARANCE_CAMPAIGN_ROOT=$root,CLEARANCE_TEMPLATE_ID=$template,CLEARANCE_PROFILE=$profile"
exp+=",CLEARANCE_EPISODES=$episodes,CLEARANCE_NUM_ENVS=$envs,CLEARANCE_SIM_SOURCE=$source,CLEARANCE_REQUEST_STORE=$store"
[ ${#dirs[@]} -gt 0 ] && exp+=",CLEARANCE_TASK_DIRS=${dirs[*]}"
[ -n "$server_glob" ] && exp+=",CLEARANCE_SERVER_FILE=$server_glob"
[ -n "$keepout" ] && exp+=",CLEARANCE_KEEPOUT=$keepout,CLEARANCE_KEEPOUT_RADIUS=$radius"
dep=()
if [ -n "$server" ]; then dep=(--dependency="after:$server"); elif [ -n "$after" ]; then dep=(--dependency="afterok:$after"); fi
jobs=()
for task in "$@"; do
  name="campaign60-$executor"; [ -n "$keepout" ] && name+="-$keepout"
  job=$(run sbatch --parsable -J "$name" -p "$CFG_SIM_PARTITION" --gres="$CFG_SIM_GRES" --constraint="$CFG_SIM_CONSTRAINT" \
    -c "$CFG_SIM_CPUS" --mem="$CFG_SIM_MEM" -t "$sim_time" "${dep[@]}" --export="$exp" clearance-hub/ops/campaign60.sbatch "$executor" "$task")
  jobs+=("$task=$job")
  [ "$submit" = 1 ] && "$dev" "$hub/scripts/storage_ledger.py" add --team "$T" --job "$job" --lane "$lane" --executor "$executor" \
    --runs "$episodes" --bytes $(( batch_bytes / $# )) >/dev/null
done
if [ "$submit" = 1 ]; then
  log="$root/$executor/jobs_${USER:-nouser}.txt"; mkdir -p "$(dirname "$log")"
  printf '%s\tserver=%s store=%s template=%s profile=%s episodes=%s envs=%s source=%s keepout=%s cells=[%s] sets=[%s]. %s\n' \
    "$(date -Iseconds)" "${server:-none}" "$store" "$template" "$profile" "$episodes" "$envs" "$source" "${keepout:-}" "${jobs[*]}" "${sets[*]}" "$note" >> "$log"
  echo "server=${server:-none} cells: ${jobs[*]} (log: $log)"
  [ -n "$server" ] && echo "The server runs up to $server_time; cancel it when the last cell ends: scancel $server"
else
  echo "dry run: nothing linked or submitted (template $template, profile $profile, $episodes episodes x $envs env, cells: $*)"
fi
