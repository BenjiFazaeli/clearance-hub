#!/usr/bin/env bash
# One round of AMP1 episodes on Isaac Sim 6.0.1: a Ripple/Gemma server pair and one or two
# episode jobs pinned to it. Run it where sbatch and scontrol work; it does nothing else.
#   clearance-hub/ops/submit_amp60.sh [--submit] [--root NAME] [--runs N] [--minutes M]
#                                     [--servers <ripple job>,<gemma job>] [--episodes-after MIN]
#                                     <group> [<group>]
#     <group>    a group of catalog/baselines/amp1_groups.txt (g01 ...), or <label>=<TaskA>,<TaskB>
#                for a group named on the spot (a pilot). One group is one episode job on its own
#                GPU with two simulator instances, and one resumable run folder:
#                $CLEARANCE_TEAM/runs/baseline60/amp1/<profile>/<root>/<group>/
#     --root     folder under the profile's (default baseline; use pilot for runs that must not
#                be pooled with the baseline)
#     --runs     episodes per task, the run indices 0..N-1 (default 10, the baseline protocol)
#     --minutes  minutes the harness of each episode job may run (default 240). A group that does
#                not finish is submitted again later and runs only its missing run indices
#     --servers  use this existing (running or queued) pair instead of submitting one
#     --episodes-after MIN   the episode jobs become eligible MIN minutes after Ripple starts,
#                instead of the servers waiting for the first episode job. Use it when H200s are
#                scarcer than simulator GPUs: Ripple takes 15 to 25 min to announce
#     --submit   submit; without it, print the commands with placeholder ids (a dry run) and the
#                GPU-minutes of time limits
# By default a new pair is submitted held and starts when the first episode job starts, so the
# servers never idle while an episode job waits for its GPU. When every episode job has ended a
# small CPU job cancels the pair.
#
# Two groups are the most one pair takes: Ripple serves two streams for each episode job, and four
# streams are the most that was run (amp-split rounds H to M; ops/serve_amp60.sbatch refuses more).
# Every harness setting comes from the profile (CLEARANCE_AMP_PROFILE, default patch-0018).
# Adapted from amp-split ops/session.sh (commit 37bcca9). QOS coc-ice caps a user's running GPU
# jobs at 1920 GPU-minutes of time limits; the total this round asks for is printed at the end.
# Environment: CLEARANCE_AMP_WAIT_MIN (60: how long an episode job waits for the servers),
# RIPPLE_SBATCH_ARGS (extra sbatch options for the Ripple job, e.g. "--exclude=<node>" to avoid a
# GPU seen thermally throttled), CLEARANCE_AMP_GROUPS (the groups file), CLEARANCE_AMP_SIM_SRC and
# CLEARANCE_SIM60 (ops/amp60_baseline.sbatch).
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$here/../.."            # the workspace root: the job scripts need SLURM_SUBMIT_DIR to be it
# shellcheck source=/dev/null
source setup/env.sh
# shellcheck source=/dev/null
source "$CODE/clearance-hub/ops/amp60_env.sh"
amp60_load_profile

submit=0; servers=""; after=""; root=baseline; runs=10; minutes=240; specs=()
while [ $# -gt 0 ]; do
  case "$1" in
    --submit) submit=1 ;;
    --servers) servers="${2:?--servers <ripple job>,<gemma job>}"; shift ;;
    --episodes-after) after="${2:?--episodes-after <minutes>}"; shift
                      [[ "$after" =~ ^[0-9]+$ ]] || { echo "--episodes-after takes minutes" >&2; exit 64; } ;;
    --root) root="${2:?--root <name>}"; shift
            [[ "$root" =~ ^[A-Za-z0-9_.-]+$ ]] || { echo "--root takes a plain name" >&2; exit 64; } ;;
    --runs) runs="${2:?--runs <n>}"; shift
            [[ "$runs" =~ ^[1-9][0-9]*$ ]] || { echo "--runs takes a positive integer" >&2; exit 64; } ;;
    --minutes) minutes="${2:?--minutes <m>}"; shift
               [[ "$minutes" =~ ^[1-9][0-9]*$ ]] || { echo "--minutes takes a positive integer" >&2; exit 64; } ;;
    -*) echo "unknown option $1" >&2; exit 64 ;;
    *) specs+=("$1") ;;
  esac
  shift
done
[ "${#specs[@]}" -ge 1 ] && [ "${#specs[@]}" -le 2 ] \
  || { echo "usage: submit_amp60.sh [--submit] [--root NAME] [--runs N] [--minutes M] [--servers R,G] [--episodes-after MIN] <group> [<group>]" >&2; exit 64; }

groups_file="${CLEARANCE_AMP_GROUPS:-$HUB/catalog/baselines/amp1_groups.txt}"
labels=(); lists=()
for spec in "${specs[@]}"; do
  if [[ "$spec" == *=* ]]; then
    label="${spec%%=*}"; list="${spec#*=}"
  else
    label="$spec"
    list="$(awk -v g="$spec" '$1 == g {print $2}' "$groups_file")"
    [ -n "$list" ] || { echo "no group $spec in $groups_file" >&2; exit 64; }
  fi
  [[ "$label" =~ ^[A-Za-z0-9_.-]+$ ]] || { echo "not a group label: $label" >&2; exit 64; }
  [[ "$list" =~ ^[A-Za-z0-9_]+(,[A-Za-z0-9_]+)+$ ]] || { echo "group $label needs two or more comma-separated tasks (two simulator instances): $list" >&2; exit 64; }
  labels+=("$label"); lists+=("$list")
done
[ "${#labels[@]}" -eq 1 ] || [ "${labels[0]}" != "${labels[1]}" ] || { echo "the same group twice" >&2; exit 64; }
wall_min=$(( AMP_PROFILE_WALL_S / 60 ))
[ "$minutes" -ge $(( wall_min + 20 )) ] || { echo "--minutes $minutes is less than one episode ($wall_min min) and its start" >&2; exit 64; }

# The coder's reasoning budget, from the profile's flags: the server checks that a cut reply resumes.
budget=""
for i in "${!AMP_PROFILE_FLAGS[@]}"; do
  [ "${AMP_PROFILE_FLAGS[$i]}" = --thinking-budget ] && budget="${AMP_PROFILE_FLAGS[$((i + 1))]}"
done

wait_min="${CLEARANCE_AMP_WAIT_MIN:-60}"
ep_min=$(( wait_min + minutes + 30 ))    # wait for the servers, the harness, then doctor and the checks
ripple_min=$(( minutes + 70 ))            # about 25 min to load, then the harness's minutes
gemma_min=$(( minutes + 55 ))             # about 5 min to load
seqs=$(( 2 * ${#labels[@]} ))             # Ripple: one stream per simulator instance
hm() { printf '%d:%02d:00' $(( $1 / 60 )) $(( $1 % 60 )); }

run() {   # run <placeholder> <command...>: submit and print the id, or print the command
  local ph=$1; shift
  if [ "$submit" = 1 ]; then
    local id; id=$("$@"); echo "$id"
    echo "  $ph = $id: $*" >&2
  else
    echo "<$ph>"
    echo "  $*" >&2
  fi
}

tree="$(amp60_harness_tree)"
echo "$( [ "$submit" = 1 ] && echo SUBMITTING || echo 'DRY RUN (add --submit)' ): profile $AMP_PROFILE_NAME (harness tree $tree, expected $AMP_PROFILE_TREE), flags ${AMP_PROFILE_FLAGS[*]}, ${#labels[@]} episode job(s) x 2 simulator instances, $runs run(s) per task, harness up to $minutes min, Ripple $seqs streams, folder $AMP60_PROFILE_DIR/$root/" >&2
[ "$tree" = "$AMP_PROFILE_TREE" ] || { echo "the harness checkout is not at the profile's tree: nothing submitted" >&2; exit 1; }
if [ "$submit" = 1 ]; then mkdir -p "$TEAM/logs/slurm" "$AMP60_SERVERS" "$AMP60_PROFILE_DIR/$root"; fi

held=""
trap '[ "$submit" = 1 ] && [ -n "$held" ] && echo "stopped early: the held servers $R $G are still queued (scancel them)" >&2' ERR
if [ -z "$servers" ]; then
  R=$(run R env CLEARANCE_AMP_SPEC=dflash CLEARANCE_AMP_SEQS="$seqs" CLEARANCE_AMP_THINK_BUDGET="$budget" CLEARANCE_AMP_IDLE_MIN=30 \
        sbatch --parsable --hold -J serve60-amp1-ripple -p ice-gpu --gres=gpu:h200:1 ${RIPPLE_SBATCH_ARGS:-} -t "$(hm "$ripple_min")" \
        "$HUB/ops/serve_amp60.sbatch" ripple)
  G=$(run G env CLEARANCE_AMP_SEQS=2 CLEARANCE_AMP_IDLE_MIN=45 \
        sbatch --parsable --hold -J serve60-amp1-gemma -p ice-bw-gpu --gres=gpu:rtx_pro_6000_blackwell:1 -t "$(hm "$gemma_min")" \
        --dependency="after:$R" "$HUB/ops/serve_amp60.sbatch" gemma)
  held=1
else
  IFS=, read -r R G <<<"$servers"
  [ -n "$R" ] && [ -n "$G" ] || { echo "--servers needs <ripple job>,<gemma job>" >&2; exit 64; }
  echo "  using server pair $R (ripple), $G (gemma); Ripple must run --max-num-seqs $seqs or more" >&2
fi
eps=()
for i in "${!labels[@]}"; do
  out="$AMP60_PROFILE_DIR/$root/${labels[$i]}"
  eps+=("$(run "E$i" env CLEARANCE_AMP_CODER_JOB="$R" CLEARANCE_AMP_VISION_JOB="$G" CLEARANCE_AMP_OUTPUT="$out" \
        CLEARANCE_AMP_RUN_MINUTES="$minutes" CLEARANCE_AMP_WAIT_MIN="$wait_min" CLEARANCE_AMP_SLOTS=2 \
        sbatch --parsable -J "baseline60-amp1-${labels[$i]}" -t "$(hm "$ep_min")" ${after:+--dependency="after:$R+$after"} \
        "$HUB/ops/amp60_baseline.sbatch" real "${lists[$i]}" "$runs")")
done
if [ -n "$held" ]; then
  [ -n "$after" ] || run - scontrol update JobId="$R" Dependency="after:${eps[0]}" >/dev/null
  run - scontrol release "$R" "$G" >/dev/null
  # When every episode job of this round has ended, stop the pair rather than leave it on its idle
  # timers. Only a pair this round submitted; a pair named with --servers may serve later rounds.
  deps=$(IFS=:; echo "${eps[*]}")
  run S sbatch --parsable -J serve60-amp1-stop -p ice-cpu -N 1 --cpus-per-task=1 --mem=256M -t 00:05:00 \
      -o "$TEAM/logs/slurm/%x-%j.out" --dependency="afterany:$deps" --wrap "scancel $R $G" >/dev/null
fi
gpu_min=$(( ep_min * ${#labels[@]} + ${held:-0} * (ripple_min + gemma_min) ))
echo "GPU-minutes of time limits submitted: $gpu_min (episode jobs $ep_min each, Ripple $ripple_min, Gemma $gemma_min; QOS cap 1920 running, shared with every other GPU job of the account)" >&2
