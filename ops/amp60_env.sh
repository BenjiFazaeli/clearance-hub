# shellcheck shell=bash
# Paths and the harness profile of Clearance's AMP1 runs on Isaac Sim 6.0.1 (the amp-split
# harness; DECISIONS 2026-11-23). Source, do not execute, after setup/env.sh:
#   source setup/env.sh; source "$CODE/clearance-hub/ops/amp60_env.sh"; amp60_load_profile
# Nothing here names a harness version or a flag: that is the profile's job
# (ops/amp_profiles/<name>.env, picked with CLEARANCE_AMP_PROFILE, default patch-0018).

HUB="$CODE/clearance-hub"
# A step started inside a held job from an OnDemand session can arrive without PATH (job 7249592).
command -v squeue >/dev/null 2>&1 || export PATH="${PATH:-/usr/local/bin:/usr/bin:/bin}:/opt/slurm/current/bin"
AMP60_RUNS="$TEAM/runs/baseline60/amp1"        # run folders, server logs
AMP60_SERVERS="$TEAM/runs/servers60"           # announcements: amp1-<model key>_<jobid>
AMP60_CACHE="$TEAM/cache/$USER/amp60"          # the harness's and vLLM's home and caches
AMP60_DEV_PY="$ENVS/clearance-$USER/dev/bin/python"   # numpy and h5py for the log checks (host)

amp60_load_profile() {   # sets AMP_PROFILE_* and AMP60_PROFILE_DIR; returns non-zero on a bad profile
  local name="${CLEARANCE_AMP_PROFILE:-patch-0018}" file v
  file="$HUB/ops/amp_profiles/$name.env"
  [ -f "$file" ] || { echo "amp60: no profile $file" >&2; return 64; }
  # shellcheck source=/dev/null
  source "$file"
  [ "${AMP_PROFILE_NAME:-}" = "$name" ] \
    || { echo "amp60: $file sets AMP_PROFILE_NAME=${AMP_PROFILE_NAME:-}, expected $name" >&2; return 64; }
  for v in SRC ENV TREE HARNESS PROMPT CODER VISION_MODE VISION EXPECT_EXTRA MAX_TURNS WALL_S MODELS_FILE \
           ROBOLAB_ROOT ROBOLAB_ENV VLLM_SIF CODER_REPO CODER_REV CODER_CONTEXT VISION_REPO VISION_REV VISION_CONTEXT; do
    v="AMP_PROFILE_$v"
    [ -n "${!v:-}" ] || { echo "amp60: profile $name does not set $v" >&2; return 64; }
  done
  declare -p AMP_PROFILE_FLAGS >/dev/null 2>&1 || { echo "amp60: profile $name does not set AMP_PROFILE_FLAGS" >&2; return 64; }
  AMP60_PROFILE_DIR="$AMP60_RUNS/$AMP_PROFILE_NAME"
}

amp60_harness_tree() {   # the tree hash of the profile's checkout (another user's checkout: safe.directory)
  git -c safe.directory="$AMP_PROFILE_SRC" -C "$AMP_PROFILE_SRC" rev-parse 'HEAD^{tree}'
}

amp60_check_harness() {  # the checkout is at the profile's tree and has no uncommitted change, or return 1
  local tree dirty
  tree="$(amp60_harness_tree)" || { echo "amp60: $AMP_PROFILE_SRC is not a git checkout" >&2; return 1; }
  dirty="$(git -c safe.directory="$AMP_PROFILE_SRC" -C "$AMP_PROFILE_SRC" status --short | wc -l)"
  echo "harness $AMP_PROFILE_SRC: tree $tree, $dirty uncommitted change(s); profile $AMP_PROFILE_NAME expects $AMP_PROFILE_TREE"
  [ "$tree" = "$AMP_PROFILE_TREE" ] || { echo "amp60: the harness checkout is not at the profile's tree: not starting" >&2; return 1; }
  [ "$dirty" = 0 ] || { echo "amp60: the harness checkout has uncommitted changes: not starting" >&2; return 1; }
}

amp60_minutes_left() {   # amp60_minutes_left <job id>: minutes left on a running job; -1 if it is gone
  local left
  left="$(squeue -h -j "$1" -o %L 2>/dev/null || true)"
  python3 -c 'import sys
s = sys.argv[1].strip() if len(sys.argv) > 1 else ""
try:
    d, _, hms = s.rpartition("-")
    p = [int(x) for x in hms.split(":")]
    p = [0] * (3 - len(p)) + p
    print((int(d) if d else 0) * 1440 + p[0] * 60 + p[1])
except ValueError:
    print(-1 if not s else 10**6)' "$left"
}
