#!/usr/bin/env bash
#SBATCH -J serve60-amp1
#SBATCH -N 1 --cpus-per-task=8 --mem=96G
#SBATCH -t 05:40:00
#SBATCH -o /storage/ice-shared/cs8803dml/project_mars_benji/logs/slurm/%x-%j.out
# Serve ONE seat of the AMP1 executor (the amp-split harness, vision mode vdm) on one GPU, FP8:
# the coder (Ripple) on an H200, the vision model (Gemma) on a 47 GiB RTX PRO 6000 Blackwell slice.
#   sbatch -J serve60-amp1-ripple -p ice-gpu --gres=gpu:h200:1 -t <limit> clearance-hub/ops/serve_amp60.sbatch ripple
#   sbatch -J serve60-amp1-gemma -p ice-bw-gpu --gres=gpu:rtx_pro_6000_blackwell:1 -t <limit> \
#          --dependency=after:<ripple job> clearance-hub/ops/serve_amp60.sbatch gemma
# Submit from the workspace root; ops/submit_amp60.sh submits both with the episode jobs of a round.
# A copy of amp-split ops/serve_one.sbatch (commit 37bcca9) with Clearance's names and folders
# (DECISIONS 2026-11-23: either account must be able to run it). Repositories, pinned revisions,
# contexts and the vLLM image come from the harness profile (CLEARANCE_AMP_PROFILE, default
# patch-0018; ops/amp_profiles/, ops/amp60_env.sh); nothing here names a model.
#
# Once the server answers, the job runs its seat's wire check (scripts/amp60/check_wire.py) and,
# if it passes, writes "<host> <port>" to
#   $CLEARANCE_TEAM/runs/servers60/amp1-<model key>_<jobid>
# A failed check holds the server unannounced for CLEARANCE_AMP_HOLD_MIN minutes (30; touch
# <logs>/keep to keep it). The job stops after CLEARANCE_AMP_IDLE_MIN minutes (90) without a
# request; touching <logs>/keepalive counts as one (a future mtime holds the stop off until
# then). Logs: $CLEARANCE_TEAM/runs/baseline60/amp1/serve/<jobid>/. A job whose script fails
# keeps its GPU up to CLEARANCE_HOLD_FAIL_MIN minutes (ops/gpu_hold.sh, gpu_hold_exit).
#
# Settings (environment, all optional): CLEARANCE_AMP_FRAC (GPU memory fraction: 0.95 Ripple,
# 0.94 Gemma), CLEARANCE_AMP_EXTRA (further vllm arguments), CLEARANCE_AMP_BATCH_TOKENS (prefill
# chunk with the drafter, 1024), CLEARANCE_AMP_RIPPLE_PARSER (ripple), CLEARANCE_AMP_THINK_BUDGET
# (Ripple: runs scripts/amp60/check_budget.py after the wire check; submit_amp60.sh passes the
# profile's budget), CLEARANCE_AMP_SPEC (Ripple only: "dflash" for the profile's drafter, or a
# --speculative-config JSON), CLEARANCE_AMP_SEQS (--max-num-seqs, 1 to 4: two streams for each
# episode job; four is the most that was run, amp-split rounds H to M. Gemma stays at 2).
# Why each vLLM setting has its value (KV cache sizes, prefill chunk, drafter quantization) is
# measured and recorded in amp-split ops/serve_one.sbatch and docs/runs.md.
set -uo pipefail
model="${1:?usage: serve_amp60.sbatch ripple|gemma}"
cd "${SLURM_SUBMIT_DIR:?submit from the workspace root}" || exit 1
# shellcheck source=/dev/null
source setup/env.sh
# shellcheck source=/dev/null
source "$CODE/clearance-hub/ops/amp60_env.sh"
# shellcheck source=/dev/null
source "$HUB/ops/gpu_hold.sh"
amp60_load_profile || exit 64
export HF_HUB_OFFLINE=1
job=$SLURM_JOB_ID
logs=$AMP60_RUNS/serve/$job
mkdir -p "$logs" "$AMP60_SERVERS" "$AMP60_CACHE"/{home,vllm-hf-home,vllm-xdg,vllm-home}
export HOME=$AMP60_CACHE/home
case "$model" in
  ripple) key=$AMP_PROFILE_CODER; repo=$AMP_PROFILE_CODER_REPO; rev=$AMP_PROFILE_CODER_REV
          role=coder; port=$((41000 + job % 1000))
          frac=0.95     # 0.92 left 7.81 GiB of KV cache on an H100, 8.27 needed (job 7159746)
          len="$AMP_PROFILE_CODER_CONTEXT"
          gpu_mib=$(nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits | head -n 1 | tr -d ' ')
          if [ "$len" -gt 65536 ] && [ "${gpu_mib:-0}" -lt 140000 ]; then
            echo "Ripple at $len tokens needs an H200 (this GPU: ${gpu_mib:-?} MiB); submit with --gres=gpu:h200:1" >&2
            exit 64
          fi
          # --enable-prompt-tokens-details: each reply's usage gives cached_tokens, which the
          # harness traces as cache_read_tokens (prefix-cache hits per turn; all 0 before H's rerun)
          args=(--max-model-len "$len" --enable-auto-tool-choice --enable-prompt-tokens-details
                --tool-call-parser "${CLEARANCE_AMP_RIPPLE_PARSER:-ripple}" --reasoning-parser ripple) ;;
  gemma)  key=$AMP_PROFILE_VISION; repo=$AMP_PROFILE_VISION_REPO; rev=$AMP_PROFILE_VISION_REV
          role=vision; port=$((42000 + job % 1000))
          frac=0.94     # 16384 at 0.92 needed 13.8 GiB of KV cache on a slice, 10.29 left (job 7159747)
          args=(--max-model-len "$AMP_PROFILE_VISION_CONTEXT" --limit-mm-per-prompt '{"image": 12}'
                --reasoning-parser gemma4) ;;
  *) echo "model must be ripple or gemma, not $model" >&2; exit 64 ;;
esac
# A shared node may already have a listener on the computed port (Gemma 7562268 on atl1-1-02-003-31-0,
# December 5, 2026: "Address already in use" after 30 s, round lost its vision seat): move past any port
# in use, as ops/amp60_baseline.sbatch does for its own ports. The announcement file carries the port used.
port_busy() { ss -ltn 2>/dev/null | awk '{print $4}' | grep -qE ":$1\$"; }
while port_busy "$port"; do port=$((port + 1)); done
spec="${CLEARANCE_AMP_SPEC:-}"
draft_repo="${AMP_PROFILE_DRAFT_REPO:-}"; draft_rev="${AMP_PROFILE_DRAFT_REV:-}"
if [ -n "$spec" ]; then
  [ "$model" = ripple ] || { echo "CLEARANCE_AMP_SPEC is for ripple only" >&2; exit 64; }
  if [ "$spec" = dflash ]; then
    [ -n "$draft_repo" ] && [ -n "$draft_rev" ] || { echo "the profile names no drafter (AMP_PROFILE_DRAFT_REPO, AMP_PROFILE_DRAFT_REV)" >&2; exit 64; }
    spec="{\"method\":\"dflash\",\"model\":\"$draft_repo\",\"revision\":\"$draft_rev\",\"num_speculative_tokens\":7,\"quantization\":\"fp8_per_tensor\"}"
    frac=1.0
    args+=(--max-num-batched-tokens "${CLEARANCE_AMP_BATCH_TOKENS:-1024}")
    [ -d "$HF_HUB_CACHE/models--${draft_repo//\//--}/snapshots/$draft_rev" ] \
      || { echo "no drafter weights $draft_repo@$draft_rev (fetched by the amp-split project)" >&2; exit 1; }
  fi
  args+=(--speculative-config "$spec")
fi
seqs="${CLEARANCE_AMP_SEQS:-2}"
case "$seqs" in 1|2|3|4) ;; *) echo "CLEARANCE_AMP_SEQS must be 1 to 4, not $seqs" >&2; exit 64 ;; esac
args=(--quantization fp8_per_tensor --max-num-seqs "$seqs" --gpu-memory-utilization "${CLEARANCE_AMP_FRAC:-$frac}" "${args[@]}")
# shellcheck disable=SC2206
[ -n "${CLEARANCE_AMP_EXTRA:-}" ] && args+=(${CLEARANCE_AMP_EXTRA})
file=$AMP60_SERVERS/amp1-${key}_$job
[ -d "$HF_HUB_CACHE/models--${repo//\//--}/snapshots/$rev" ] || { echo "no weights for $repo@$rev" >&2; exit 1; }
[ -f "$AMP_PROFILE_VLLM_SIF" ] || { echo "no image $AMP_PROFILE_VLLM_SIF" >&2; exit 1; }

nvidia-smi --query-gpu=name,compute_cap,driver_version,memory.total --format=csv
echo "$(date +%H:%M:%S) $model on $(hostname -f):$port, image $(basename "$AMP_PROFILE_VLLM_SIF"), logs in $logs"
echo "$model: ${args[*]}"
apptainer exec --nv --cleanenv --home "$AMP60_CACHE/vllm-home" -B "$TEAM" \
  --env HF_HUB_CACHE="$HF_HUB_CACHE" --env HF_HOME="$AMP60_CACHE/vllm-hf-home" --env HF_HUB_OFFLINE=1 \
  --env XDG_CACHE_HOME="$AMP60_CACHE/vllm-xdg" \
  "$AMP_PROFILE_VLLM_SIF" vllm serve "$repo" --revision "$rev" --served-model-name "$repo" \
    --host 0.0.0.0 --port "$port" "${args[@]}" > "$logs/$model.log" 2>&1 &
pid=$!
# GPU health every minute in $logs/gpu.csv, and a warning in this log while the GPU is thermally
# throttled (reason bits 0x20 software, 0x40 hardware). Episode G's H200 (7186743) ran at 345 of
# 1980 MHz at 94 C for the whole run, which halved the coder's decode.
nvidia-smi --query-gpu=timestamp,clocks.sm,clocks.max.sm,temperature.gpu,power.draw,utilization.gpu,clocks_throttle_reasons.active \
  --format=csv,noheader -l 60 > "$logs/gpu.csv" 2>/dev/null &
gpu_pid=$!
( last=-600
  while sleep 60; do
    row=$(tail -n 1 "$logs/gpu.csv" 2>/dev/null); r=${row##*, }
    [[ "$r" =~ ^0x[0-9a-fA-F]+$ ]] || continue
    if (( (r & 0x60) != 0 && SECONDS - last >= 600 )); then
      echo "$(date +%H:%M:%S) WARNING GPU thermally throttled: $row"; last=$SECONDS
    fi
  done ) &
warn_pid=$!
# Cleanup first (no stale announcement while held), then the hold on a failure (ops/gpu_hold.sh, gpu_hold_exit).
trap 'rc=$?; rm -f "$file"; kill $pid $gpu_pid $warn_pid 2>/dev/null; gpu_hold_exit $rc' EXIT
trap 'GPU_HOLD_OFF=1; exit 143' TERM INT

ready() {
  python3 - "$port" <<'EOF'
import sys, urllib.request
try:
    with urllib.request.urlopen(f"http://localhost:{sys.argv[1]}/v1/models", timeout=5) as r:
        sys.exit(0 if r.status == 200 else 1)
except Exception:
    sys.exit(1)
EOF
}
start=$SECONDS; up=0
for _ in $(seq 1 240); do
  sleep 10
  kill -0 "$pid" 2>/dev/null || break
  ready && { up=1; break; }
done
if [ $up != 1 ]; then
  echo "$(date +%H:%M:%S) $model FAILED to start after $((SECONDS - start)) s; root cause lines:"
  grep -E "Error|CUDA error|no kernel image|out of memory|NotImplemented|not supported|ValueError" "$logs/$model.log" \
    | grep -v "File \"" | tail -n 15
  exit 1
fi
echo "$(date +%H:%M:%S) $model answered after $((SECONDS - start)) s"
grep -E "KV cache|Maximum concurrency|Model loading took|weights took|torch.compile takes|Graph capturing finished" "$logs/$model.log" | tail -n 8
nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader

specstats() {   # drafter acceptance so far, from vLLM's /metrics counters (only with a drafter)
  [ -n "$spec" ] || return 0
  python3 - "$port" "$1" <<'EOF'
import sys, urllib.request
port, when = sys.argv[1], sys.argv[2]
try:
    text = urllib.request.urlopen(f"http://localhost:{port}/metrics", timeout=10).read().decode()
except Exception as e:
    print(f"spec decode ({when}): metrics unreadable ({e})")
    sys.exit(0)
c = {}
for line in text.splitlines():
    if line.startswith("vllm:spec_decode_num_") and "_total" in line.split(" ")[0].split("{")[0]:
        name = line.split("{")[0].split(" ")[0]
        c[name] = c.get(name, 0.0) + float(line.rsplit(" ", 1)[1])
drafts = c.get("vllm:spec_decode_num_drafts_total", 0)
draft = c.get("vllm:spec_decode_num_draft_tokens_total", 0)
acc = c.get("vllm:spec_decode_num_accepted_tokens_total", 0)
if drafts:
    print(f"spec decode ({when}): {drafts:.0f} steps, {acc:.0f} of {draft:.0f} draft tokens accepted "
          f"({acc / max(draft, 1):.1%}), mean tokens per target step {1 + acc / drafts:.2f}")
else:
    print(f"spec decode ({when}): no counters yet {sorted(c)}")
EOF
  grep -i "SpecDecoding metrics" "$logs/$model.log" | tail -n 2
}

echo "== wire check: $role"
"$AMP_PROFILE_ENV/bin/python" "$HUB/scripts/amp60/check_wire.py" --role "$role" --base-url "http://localhost:$port/v1" --model "$repo"
rc=$?
echo "wire check: $role $rc"
if [ "$role" = coder ] && [ -n "${CLEARANCE_AMP_THINK_BUDGET:-}" ]; then
  # The episodes' --thinking-budget is enforced by the harness's client (patch 0010): check that this
  # server resumes a cut reply into a parsed tool call, with a small budget so a cut happens.
  echo "== budget check (episodes will use $CLEARANCE_AMP_THINK_BUDGET tokens)"
  "$AMP_PROFILE_ENV/bin/python" "$HUB/scripts/amp60/check_budget.py" --base-url "http://localhost:$port/v1" \
    --model "$repo" --budget 64 || rc=1
  echo "budget check: rc now $rc"
fi
specstats "after the wire check"
if [ "$rc" -ne 0 ]; then
  echo "$(date +%H:%M:%S) the check failed: holding unannounced for ${CLEARANCE_AMP_HOLD_MIN:-30} min (touch $logs/keep to keep)"
  for _ in $(seq 1 $(( ${CLEARANCE_AMP_HOLD_MIN:-30} * 6 ))); do sleep 10; [ -e "$logs/keep" ] && break; done
  [ -e "$logs/keep" ] || { echo "not kept: stopping"; exit 1; }
  echo "$(date +%H:%M:%S) kept by hand; announcing"
fi
echo "$(hostname -f) $port" > "$file.tmp" && mv "$file.tmp" "$file"
echo "$(date +%H:%M:%S) announced $file"

# Serve until the server stops, the time limit, or CLEARANCE_AMP_IDLE_MIN minutes without a request
# (vLLM's /metrics counters) and without a keepalive.
activity() {   # "<prompt tokens + finished requests> <running + waiting>", or "unreadable"
  python3 - "$port" <<'EOF'
import sys, urllib.request
total = busy = 0.0
try:
    text = urllib.request.urlopen(f"http://localhost:{sys.argv[1]}/metrics", timeout=10).read().decode()
except Exception:
    print("unreadable")
    sys.exit(0)
for line in text.splitlines():
    if not line or line.startswith("#"):
        continue
    name = line.split("{")[0].split(" ")[0]
    try:
        value = float(line.rsplit(" ", 1)[1])
    except (IndexError, ValueError):
        continue
    if name in ("vllm:prompt_tokens_total", "vllm:request_success_total"):
        total += value
    elif name in ("vllm:num_requests_running", "vllm:num_requests_waiting"):
        busy += value
print(f"{total:.0f} {busy:.0f}")
EOF
}
idle_min=${CLEARANCE_AMP_IDLE_MIN:-90}
touch "$logs/keepalive"
last="$(activity)"; last_t=$(date +%s)
echo "$(date +%H:%M:%S) idle stop after $idle_min min without requests (touch $logs/keepalive to extend); counters: $last"
while kill -0 "$pid" 2>/dev/null; do
  sleep 60
  now=$(date +%s)
  cur="$(activity)"
  if [ "$cur" = unreadable ] || [ "$cur" != "$last" ] || [ "${cur#* }" != 0 ]; then last_t=$now; fi
  [ "$cur" != unreadable ] && last="$cur"
  kept=$(stat -c %Y "$logs/keepalive" 2>/dev/null || echo 0)
  [ "$kept" -gt "$last_t" ] && last_t=$kept
  if [ $((now - last_t)) -ge $((idle_min * 60)) ]; then
    echo "$(date +%H:%M:%S) no request and no keepalive for $idle_min min: stopping to free the GPU (counters: $last)"
    specstats "at the stop"
    exit 0
  fi
done
echo "$(date +%H:%M:%S) the server stopped"; tail -n 20 "$logs/$model.log"
exit 1
