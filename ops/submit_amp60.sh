#!/usr/bin/env bash
# One round of AMP1 episodes on Isaac Sim 6.0.1: a Ripple/Gemma server pair kept up for as long
# as the GPU-minute cap allows, and the episode jobs of any number of groups run against it two
# at a time. Run it where sbatch and scontrol work; it does nothing else.
#   clearance-hub/ops/submit_amp60.sh [--submit] [--root NAME] [--runs N] [--minutes M]
#                                     [--server-minutes T] [--servers <ripple job>,<gemma job>]
#                                     [--episodes-after MIN] [--after JOB] <group> [<group> ...]
#     <group>    a group of catalog/baselines/amp1_groups.txt (g01 ...), "all" for every group of
#                that file, or <label>=<TaskA>,<TaskB> for a group named on the spot (a pilot).
#                One group is one episode job on its own GPU with two simulator instances, and one
#                resumable run folder:
#                $CLEARANCE_TEAM/runs/baseline60/amp1/<profile>/<root>/<group>/
#     --root     folder under the profile's (default baseline; use pilot for runs that must not
#                be pooled with the baseline)
#     --runs     episodes per task, the run indices 0..N-1 (default 10, the baseline protocol)
#     --minutes  minutes the harness of each episode job may run (default 240). A group that does
#                not finish is named again in a later round and runs only its missing run indices
#     --server-minutes  time limit of each server job (default: as long as the cap leaves room for
#                beside two running episode jobs, at most 960, the QOS limit of one job)
#     --servers  use this existing (running or queued) pair instead of submitting one
#     --episodes-after MIN   the first episode jobs become eligible MIN minutes after Ripple
#                starts, instead of the servers waiting for the first episode job. Use it when
#                H200s are scarcer than simulator GPUs: Ripple takes 5 to 25 min to announce.
#                The servers then start before any episode job has a GPU, so they wait up to
#                CLEARANCE_AMP_START_IDLE_MIN (120) without a request before their idle stop, and
#                their time limits grow by as much (December 2: the episode jobs got simulator GPUs
#                49 min after becoming eligible, Ripple stopped after its 30 idle min, no episode ran)
#     --after JOB  the servers start only after job JOB has ended (the stop job of the round
#                before, which the round prints): queues a following round with no one watching.
#                Needs --episodes-after
#     --submit   submit; without it, print the commands with placeholder ids (a dry run) and the
#                GPU-minutes of time limits
#
# Lanes. Two episode jobs run at a time, because Ripple serves two streams for each and four
# streams are the most that was run (amp-split rounds H to M; ops/serve_amp60.sbatch refuses
# more). The groups are dealt to two lanes in turn (first, third, ... and second, fourth, ...) and
# each job of a lane starts when the one before it has ended, whatever its outcome. A group that
# finishes early hands its lane on at once. An episode job that starts when the servers have less
# time left than one episode, or are gone, ends without running and without holding its GPU, and
# so do the jobs after it; a job whose group is already complete ends at once. A later round may
# therefore name every group again ("all"): only unfinished ones run.
#
# By default a new pair is submitted held and starts when the first episode job starts, so the
# servers never idle while an episode job waits for its GPU. When every episode job has ended a
# small CPU job (the stop job) cancels the pair.
#
# The cap. QOS coc-ice counts, over a user's running GPU jobs, GPUs x remaining time limit, at
# most 1920 GPU-minutes, and one job may ask for at most 960 (docs/ice-facts.md). Jobs that wait
# on a dependency do not count. At its start a round therefore costs the two server limits plus
# two episode job limits; the script prints that sum and refuses to submit above 1920.
# Every harness setting comes from the profile (CLEARANCE_AMP_PROFILE, default patch-0018).
# Adapted from amp-split ops/session.sh (commit 37bcca9).
# Environment: CLEARANCE_AMP_WAIT_MIN (60: how long a first episode job waits for the servers),
# CLEARANCE_AMP_START_IDLE_MIN (120: with --episodes-after, the servers' idle stop while they wait
# for the first episode job; without it the idle stops are 30 min for Ripple and 45 for Gemma),
# RIPPLE_SBATCH_ARGS (extra sbatch options for the Ripple job, e.g. "--exclude=<node>" to avoid a
# GPU seen thermally throttled), CLEARANCE_AMP_GROUPS (the groups file), CLEARANCE_AMP_SIM_SRC and
# CLEARANCE_SIM60 (ops/amp60_baseline.sbatch), CLEARANCE_AMP_MEM (memory of each episode job instead of
# the job script's 72G; the campaign launcher sets it from the run config).
# Storage: the shared ledger ($CLEARANCE_TEAM/coord/storage_ledger.tsv, scripts/storage_ledger.py) gates the
# round against the floor with every user's live commitments, at CLEARANCE_LEDGER_MB_PER_EPISODE (60, the
# run config's AMP1 projection) and CLEARANCE_LEDGER_FLOOR_GB (100) per episode, and every episode job is
# appended under CLEARANCE_LANE (default "unassigned").
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$here/../.."            # the workspace root: the job scripts need SLURM_SUBMIT_DIR to be it
# shellcheck source=/dev/null
source setup/env.sh
# shellcheck source=/dev/null
source "$CODE/clearance-hub/ops/amp60_env.sh"
amp60_load_profile

submit=0; servers=""; after=""; root=baseline; runs=10; minutes=240; server_min=""; after_job=""; specs=()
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
    --server-minutes) server_min="${2:?--server-minutes <t>}"; shift
               [[ "$server_min" =~ ^[1-9][0-9]*$ ]] || { echo "--server-minutes takes a positive integer" >&2; exit 64; } ;;
    --after) after_job="${2:?--after <job id>}"; shift
             [[ "$after_job" =~ ^[0-9]+$ ]] || { echo "--after takes a job id" >&2; exit 64; } ;;
    -*) echo "unknown option $1" >&2; exit 64 ;;
    *) specs+=("$1") ;;
  esac
  shift
done
[ "${#specs[@]}" -ge 1 ] \
  || { echo "usage: submit_amp60.sh [--submit] [--root NAME] [--runs N] [--minutes M] [--server-minutes T] [--servers R,G] [--episodes-after MIN] [--after JOB] <group> [<group> ...]" >&2; exit 64; }
[ -z "$after_job" ] || { [ -n "$after" ] && [ -z "$servers" ]; } || { echo "--after needs --episodes-after and a new pair" >&2; exit 64; }

groups_file="${CLEARANCE_AMP_GROUPS:-$HUB/catalog/baselines/amp1_groups.txt}"
if [ "${#specs[@]}" -eq 1 ] && [ "${specs[0]}" = all ]; then
  mapfile -t specs < <(awk '!/^[[:space:]]*#/ && NF >= 2 {print $1}' "$groups_file")
fi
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
[ "$(printf '%s\n' "${labels[@]}" | sort | uniq -d | wc -l)" -eq 0 ] || { echo "a group is named twice" >&2; exit 64; }
wall_min=$(( AMP_PROFILE_WALL_S / 60 ))
[ "$minutes" -ge $(( wall_min + 20 )) ] || { echo "--minutes $minutes is less than one episode ($wall_min min) and its start" >&2; exit 64; }

# The coder's reasoning budget, from the profile's flags: the server checks that a cut reply resumes.
budget=""
for i in "${!AMP_PROFILE_FLAGS[@]}"; do
  [ "${AMP_PROFILE_FLAGS[$i]}" = --thinking-budget ] && budget="${AMP_PROFILE_FLAGS[$((i + 1))]}"
done

wait_min="${CLEARANCE_AMP_WAIT_MIN:-60}"
# Idle stops. Held servers start with the first episode job, so a short one frees the GPUs soon
# after a round; servers that start first (--episodes-after) must outwait the simulator queue.
ripple_idle=30; gemma_idle=45; start_idle=0
if [ -n "$after" ]; then
  start_idle="${CLEARANCE_AMP_START_IDLE_MIN:-120}"
  [[ "$start_idle" =~ ^[0-9]+$ ]] || { echo "CLEARANCE_AMP_START_IDLE_MIN takes minutes" >&2; exit 64; }
  [ "$start_idle" -le "$ripple_idle" ] || ripple_idle=$start_idle
  [ "$start_idle" -le "$gemma_idle" ] || gemma_idle=$start_idle
fi
ep_min=$(( wait_min + minutes + 30 ))    # wait for the servers, the harness, then doctor and the checks
lanes=2; [ "${#labels[@]}" -ge 2 ] || lanes=1
waves=$(( (${#labels[@]} + lanes - 1) / lanes ))
cap=1920; job_cap=960                     # QOS coc-ice: running GPU-minutes of a user, and of one job
# The servers: for one wave, the harness's minutes plus loading; for more, as long as the cap
# leaves room for beside the running episode jobs (20 GPU-minutes kept free), at most one job's limit.
if [ -n "$server_min" ]; then
  ripple_min=$server_min; gemma_min=$server_min
elif [ "$waves" -eq 1 ]; then
  ripple_min=$(( minutes + 70 + start_idle ))   # about 25 min to load at worst, the wait for the
  gemma_min=$(( minutes + 55 + start_idle ))    # episode jobs (--episodes-after), the harness's minutes
else
  ripple_min=$(( (cap - 20 - lanes * ep_min) / 2 ))
  [ "$ripple_min" -le "$job_cap" ] || ripple_min=$job_cap
  need_all=$(( waves * (minutes + 15) + 70 ))   # every wave at its full minutes: seldom needed
  [ "$ripple_min" -le "$need_all" ] || ripple_min=$need_all
  gemma_min=$ripple_min
fi
seqs=$(( 2 * lanes ))                     # Ripple: one stream per simulator instance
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
echo "$( [ "$submit" = 1 ] && echo SUBMITTING || echo 'DRY RUN (add --submit)' ): profile $AMP_PROFILE_NAME (harness tree $tree, expected $AMP_PROFILE_TREE), flags ${AMP_PROFILE_FLAGS[*]}, ${#labels[@]} group(s) on $lanes lane(s) x 2 simulator instances, $runs run(s) per task, harness up to $minutes min per group, Ripple $seqs streams, servers up to $ripple_min min, folder $AMP60_PROFILE_DIR/$root/" >&2
[ "$tree" = "$AMP_PROFILE_TREE" ] || { echo "the harness checkout is not at the profile's tree: nothing submitted" >&2; exit 1; }
start_cost=$(( lanes * ep_min )); [ -n "$servers" ] || start_cost=$(( start_cost + ripple_min + gemma_min ))
[ "$ripple_min" -le "$job_cap" ] && [ "$gemma_min" -le "$job_cap" ] || { echo "a server limit above $job_cap min exceeds the QOS limit of one job: nothing submitted" >&2; exit 64; }
[ "$start_cost" -le "$cap" ] || { echo "this round would hold $start_cost GPU-minutes of time limits at its start, above the cap of $cap: lower --minutes or --server-minutes; nothing submitted" >&2; exit 64; }
[ "$ripple_min" -ge $(( minutes + 30 )) ] || { echo "servers of $ripple_min min cannot carry one group of $minutes min: nothing submitted" >&2; exit 64; }
ledger_mb="${CLEARANCE_LEDGER_MB_PER_EPISODE:-60}"; ledger_floor="${CLEARANCE_LEDGER_FLOOR_GB:-100}"; ledger_lane="${CLEARANCE_LANE:-unassigned}"
round_episodes=0; for list in "${lists[@]}"; do round_episodes=$(( round_episodes + runs * $(tr ',' '\n' <<<"$list" | wc -l) )); done
round_bytes=$(python3 -c 'import sys; print(int(round(float(sys.argv[1]) * 1024 * 1024 * int(sys.argv[2]))))' "$ledger_mb" "$round_episodes")
python3 "$HUB/scripts/storage_ledger.py" gate --team "$TEAM" --batch-bytes "$round_bytes" --floor-gb "$ledger_floor" >&2 \
  || { echo "REFUSED (storage ledger): nothing submitted" >&2; exit 75; }
if [ "$submit" = 1 ]; then mkdir -p "$TEAM/logs/slurm" "$AMP60_SERVERS" "$AMP60_PROFILE_DIR/$root"; fi

held=""
trap '[ "$submit" = 1 ] && [ -n "$held" ] && echo "stopped early: the held servers $R $G are still queued (scancel them)" >&2' ERR
if [ -z "$servers" ]; then
  R=$(run R env CLEARANCE_AMP_SPEC=dflash CLEARANCE_AMP_SEQS="$seqs" CLEARANCE_AMP_THINK_BUDGET="$budget" CLEARANCE_AMP_IDLE_MIN="$ripple_idle" \
        sbatch --parsable --hold -J serve60-amp1-ripple -p ice-gpu --gres=gpu:h200:1 ${RIPPLE_SBATCH_ARGS:-} -t "$(hm "$ripple_min")" \
        ${after_job:+--dependency="afterany:$after_job"} "$HUB/ops/serve_amp60.sbatch" ripple)
  G=$(run G env CLEARANCE_AMP_SEQS=2 CLEARANCE_AMP_IDLE_MIN="$gemma_idle" \
        sbatch --parsable --hold -J serve60-amp1-gemma -p ice-bw-gpu --gres=gpu:rtx_pro_6000_blackwell:1 -t "$(hm "$gemma_min")" \
        --dependency="after:$R" "$HUB/ops/serve_amp60.sbatch" gemma)
  held=1
else
  IFS=, read -r R G <<<"$servers"
  [ -n "$R" ] && [ -n "$G" ] || { echo "--servers needs <ripple job>,<gemma job>" >&2; exit 64; }
  echo "  using server pair $R (ripple), $G (gemma); Ripple must run --max-num-seqs $seqs or more" >&2
fi
eps=(); lane_last=()
for i in "${!labels[@]}"; do
  out="$AMP60_PROFILE_DIR/$root/${labels[$i]}"
  lane=$(( i % lanes ))
  # The first job of a lane waits for the servers; each later one starts when the job before it in
  # the lane has ended. A job that another follows holds the servers' idle stop off for an hour.
  dep=""; hold_after=0
  if [ -n "${lane_last[$lane]:-}" ]; then dep="afterany:${lane_last[$lane]}"
  elif [ -n "$after" ]; then dep="after:$R+$after"; fi
  [ $(( i + lanes )) -ge "${#labels[@]}" ] || hold_after=60
  id="$(run "E$i" env CLEARANCE_AMP_CODER_JOB="$R" CLEARANCE_AMP_VISION_JOB="$G" CLEARANCE_AMP_OUTPUT="$out" \
        CLEARANCE_AMP_RUN_MINUTES="$minutes" CLEARANCE_AMP_WAIT_MIN="$wait_min" CLEARANCE_AMP_SLOTS=2 \
        CLEARANCE_AMP_HOLD_AFTER_MIN="$hold_after" \
        sbatch --parsable -J "baseline60-amp1-${labels[$i]}" -t "$(hm "$ep_min")" ${CLEARANCE_AMP_MEM:+--mem="$CLEARANCE_AMP_MEM"} ${dep:+--dependency="$dep"} \
        "$HUB/ops/amp60_baseline.sbatch" real "${lists[$i]}" "$runs")"
  eps+=("$id"); lane_last[$lane]="$id"
  if [ "$submit" = 1 ]; then
    group_runs=$(( runs * $(tr ',' '\n' <<<"${lists[$i]}" | wc -l) ))
    python3 "$HUB/scripts/storage_ledger.py" add --team "$TEAM" --job "$id" --lane "$ledger_lane" --executor amp1 --runs "$group_runs" \
      --bytes "$(python3 -c 'import sys; print(int(round(float(sys.argv[1]) * 1024 * 1024 * int(sys.argv[2]))))' "$ledger_mb" "$group_runs")" >/dev/null
  fi
done
if [ -n "$held" ]; then
  [ -n "$after" ] || run - scontrol update JobId="$R" Dependency="after:${eps[0]}" >/dev/null
  run - scontrol release "$R" "$G" >/dev/null
  # When every episode job of this round has ended, stop the pair rather than leave it on its idle
  # timers. Only a pair this round submitted; a pair named with --servers may serve later rounds.
  deps=$(IFS=:; echo "${eps[*]}")
  S=$(run S sbatch --parsable -J serve60-amp1-stop -p ice-cpu -N 1 --cpus-per-task=1 --mem=256M -t 00:05:00 \
      -o "$TEAM/logs/slurm/%x-%j.out" --dependency="afterany:$deps" --wrap "scancel $R $G")
  echo "  stop job $S ends this round; a following round: submit_amp60.sh --submit --episodes-after 10 --after $S all" >&2
fi
echo "GPU-minutes of time limits running at the start: $start_cost of $cap (episode jobs $ep_min each, $lanes at a time, ${#labels[@]} in all over $waves wave(s); Ripple $ripple_min, Gemma $gemma_min). The cap is shared with every other GPU job of the account." >&2
