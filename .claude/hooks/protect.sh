#!/usr/bin/env bash
# PreToolUse hook (Edit|Write|MultiEdit): block edits to protected paths.
# The table covers every Clearance repo, so an edit from this repo into a sibling
# checkout is checked against the sibling's rules. Keep in sync with
# scripts/check_boundaries.py. Exit 2 blocks the tool call; stderr goes to Claude.
set -u

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
workspace="$(dirname "$repo_root")"

file_path="$(python3 -c 'import json, sys; print((json.load(sys.stdin).get("tool_input") or {}).get("file_path") or "")')" || {
  echo "protect.sh: could not parse hook input" >&2
  exit 2
}
[ -n "$file_path" ] || exit 0

abs="$(cd "$repo_root" && realpath -m -- "$file_path")"
case "$abs" in
  "$workspace"/clearance-*/*) ;;
  *) exit 0 ;;
esac
rest="${abs#"$workspace"/}"
repo="${rest%%/*}"
rel="${rest#*/}"

common=".claude/settings.json .claude/hooks/ .github/workflows/ scripts/check_boundaries.py"
case "$repo" in
  clearance-hub) extra="docs/spec/ agents/SHARED_RULES.md AGENTS.md" ;;
  clearance-sim) extra="src/clearance_sim/conformance/" ;;
  clearance-scoring) extra="tests/golden/ registry/releases/ src/clearance_scoring/thresholds/" ;;
  *) extra="" ;;
esac

for pattern in $common $extra; do
  case "$pattern" in
    */) prefix="${pattern%/}"
        if [ "$rel" = "$prefix" ] || [ "${rel#"$pattern"}" != "$rel" ]; then hit=1; else hit=0; fi ;;
    *)  if [ "$rel" = "$pattern" ]; then hit=1; else hit=0; fi ;;
  esac
  if [ "$hit" = 1 ]; then
    echo "BLOCKED: $repo/$rel is a protected path ($pattern). Humans edit protected paths outside agent sessions. If this blocks a milestone, record it in clearance-hub/DEVIATIONS.md and move on." >&2
    exit 2
  fi
done
exit 0
