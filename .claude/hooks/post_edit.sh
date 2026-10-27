#!/usr/bin/env bash
# PostToolUse hook (Edit|Write|MultiEdit): lint and run the fast tests after each edit.
# On failure the output goes to stderr with exit 2, which returns it to the session.
set -u
cat >/dev/null  # hook payload is not needed

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
repo="$(basename "$repo_root")"
env_sh="$repo_root/../clearance-hub/ops/env.sh"
if [ -f "$env_sh" ]; then
  # shellcheck source=/dev/null
  source "$env_sh"
  clearance_activate "$repo" >/dev/null 2>&1 || true
fi
cd "$repo_root" || exit 0

out="$( { uv run --frozen ruff check --quiet . && uv run --frozen pytest -q -x -p no:cacheprovider -m "not conformance and not gpu"; } 2>&1 )"
status=$?
if [ "$status" -ne 0 ]; then
  printf 'ruff or fast tests failed in %s (exit %s):\n%s\n' "$repo" "$status" "$(printf '%s\n' "$out" | tail -n 60)" >&2
  exit 2
fi
exit 0
