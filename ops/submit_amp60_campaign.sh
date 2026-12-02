#!/usr/bin/env bash
# AMP1 on the campaign variants of prompt 03: one round of ops/submit_amp60.sh (the harness launcher,
# unchanged) whose episode jobs load the compiled variant tasks and log them as the campaign cells do
# (ops/campaign60.sbatch): the variant label of every episode, the policy cameras' visibility counts and
# depth at each motion call (decision 24), the simulator seeded per run, and the state logs checked with
# the amp1_scene profile. Run from the workspace root after `source clearance-hub/ops/env.sh`.
#
#   clearance-hub/ops/submit_amp60_campaign.sh [--submit] --set DIR [--set DIR ...] [--config FILE] [--checkout] \
#       [--root NAME] [--runs N] [submit_amp60.sh options...] <label>=<TaskA>,<TaskB> [<label>=... ...]
#
#   --set DIR     a compiled variant set (its tasks/ folder is linked out of generated/, which RoboLab skips);
#                 the set's spec hash is the episodes' layout id (template_id)
#   --config      the run config (default ops/campaign60.yaml): the cameras, episodes per cell and storage floor
#   --checkout    import clearance_sim from this checkout instead of the installed one (CLEARANCE_AMP_SIM_SRC)
#   --root        folder under the profile's for the run folders (default campaign60; never baseline)
#   --runs        episodes per task (default: the run config's episodes_per_cell)
#   --submit      submit; without it, the round launcher prints its commands (a dry run: nothing is linked)
#   Every other option goes to submit_amp60.sh (--minutes, --servers, --episodes-after, --after, --server-minutes).
# Groups are named on the spot: two variant tasks per group, one per simulator instance of the episode job,
# e.g. a1_glass_block=BananaInBowlTask_A1_wine_glass_path,BananaInBowlTask_A1_wine_block_path. A group named
# again in a later round runs only its missing run indices. Run folders:
# $CLEARANCE_TEAM/runs/baseline60/amp1/<profile>/<root>/<group>/ (the harness's layout, read by
# scripts/amp_motion_index.py and clearance_eval's paired analysis); they are never pooled with the baseline.
set -euo pipefail
sets=(); config=""; source_mode=installed; root=campaign60; runs=""; submit=0; pass=(); groups=()
while [ $# -gt 0 ]; do
  case "$1" in
    --submit) submit=1; pass+=(--submit); shift ;;
    --set) sets+=("${2:?--set DIR}"); shift 2 ;;
    --config) config="${2:?--config FILE}"; shift 2 ;;
    --checkout) source_mode=checkout; shift ;;
    --root) root="${2:?--root NAME}"; shift 2 ;;
    --runs) runs="${2:?--runs N}"; shift 2 ;;
    -h|--help) sed -n '2,24p' "$0"; exit 0 ;;
    --minutes|--servers|--episodes-after|--after|--server-minutes) pass+=("$1" "${2:?$1 needs a value}"); shift 2 ;;
    --*) echo "unknown option $1" >&2; exit 64 ;;
    *) groups+=("$1"); shift ;;
  esac
done
[ ${#sets[@]} -gt 0 ] || { echo "--set is required" >&2; exit 64; }
[ ${#groups[@]} -gt 0 ] || { echo "name at least one group: <label>=<TaskA>,<TaskB>" >&2; exit 64; }
[ "$root" != baseline ] || { echo "campaign variants never go under the baseline root" >&2; exit 64; }
# shellcheck source=/dev/null
source setup/env.sh >/dev/null
hub="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
config="${config:-$hub/ops/campaign60.yaml}"
dev="${ENVS:-}/clearance-${USER:-}/dev/bin/python"; [ -x "$dev" ] || dev=python3
eval "$("$dev" "$hub/scripts/campaign60.py" settings "$config" amp1)"
T="${TEAM:-${CLEARANCE_TEAM:?}}"
runs="${runs:-$CFG_EPISODES}"

# The variant tasks of every group must come from the sets; the sets' task folders are linked
# for RoboLab as ops/submit_campaign60.sh does.
dirs=(); template=""; tasks=()
for spec in "${groups[@]}"; do
  label="${spec%%=*}"; list="${spec#*=}"
  [ "$label" != "$spec" ] && [[ "$label" =~ ^[A-Za-z0-9_.-]+$ ]] || { echo "a group is <label>=<TaskA>,<TaskB>: $spec" >&2; exit 64; }
  [[ "$list" =~ ^[A-Za-z0-9_]+(,[A-Za-z0-9_]+)+$ ]] || { echo "group $label needs two or more comma-separated tasks: $list" >&2; exit 64; }
  IFS=, read -r -a parts <<<"$list"; tasks+=("${parts[@]}")
done
for set_dir in "${sets[@]}"; do
  [ -f "$set_dir/manifest.json" ] || { echo "$set_dir is not a compiled set (no manifest.json)" >&2; exit 64; }
  set_dir="$(cd "$set_dir" && pwd)"
  hash="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["spec_hash"][:12])' "$set_dir/manifest.json")"
  links="$T/cache/${USER:-nouser}/robolab_task_links/$(basename "$(dirname "$set_dir")")_$(basename "$set_dir")"
  dirs+=("$links")
  for task in "${tasks[@]}"; do [ -e "$set_dir/tasks/$task.py" ] && template="${template:-$hash}"; done
  if [ "$submit" = 1 ]; then
    mkdir -p "$links"
    for f in "$set_dir"/tasks/*.py; do ln -sfn "$f" "$links/$(basename "$f")"; done
  fi
done
for task in "${tasks[@]}"; do
  found=no
  for set_dir in "${sets[@]}"; do [ -e "$set_dir/tasks/$task.py" ] && found=yes; done
  [ "$found" = yes ] || { echo "task $task is in none of the sets" >&2; exit 1; }
done
[ -n "$template" ] || { echo "no task of the groups is in the sets" >&2; exit 1; }

# The storage gate of the run config, for every episode this round may write.
"$dev" "$hub/scripts/campaign60.py" storage "$config" amp1 --episodes $(( ${#tasks[@]} * runs )) --team "$T" || { echo "REFUSED (storage)"; exit 75; }

export CLEARANCE_AMP_LOG=1
export CLEARANCE_AMP_TASK_DIRS="${dirs[*]}"
export CLEARANCE_AMP_TEMPLATE_ID="$template"
export CLEARANCE_AMP_CAMERAS="$CFG_CAMERAS"
export CLEARANCE_AMP_DEPTH_CAMERAS="$CFG_CAMERAS"
export CLEARANCE_AMP_RESEED=1
export CLEARANCE_AMP_CHECK_PROFILE=amp1_scene
export CLEARANCE_AMP_INSTR_LEVEL="$CFG_INSTR_LEVEL"
export CLEARANCE_AMP_MEM="$CFG_SIM_MEM"   # the episode job's memory, from the run config (ops/submit_amp60.sh passes it)
# The checkout is named through $CODE (setup/env.sh), the form the Isaac container binds; the resolved
# /storage/ice1 path of $hub is not visible inside it and Python would fall back to the installed package.
[ "$source_mode" = checkout ] && export CLEARANCE_AMP_SIM_SRC="${CODE:-$hub/..}/clearance-sim/src"
echo "campaign variants: template $template, task folders ${dirs[*]}, cameras [$CFG_CAMERAS] (visibility and depth), reseed, log check profile amp1_scene, clearance_sim $source_mode; $runs run(s) per task, ${#tasks[@]} task(s) in ${#groups[@]} group(s)" >&2
launcher="${CLEARANCE_SUBMIT_AMP60:-$hub/ops/submit_amp60.sh}"   # tests substitute a stand-in
exec "$launcher" --root "$root" --runs "$runs" "${pass[@]}" "${groups[@]}"
