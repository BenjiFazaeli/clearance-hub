#!/usr/bin/env bash
# Apply the clearance patches in ops/patches/ml-amp/ to the pinned AMP harness checkout.
#   bash clearance-hub/ops/amp_apply_patches.sh        (from the workspace root; host, no GPU)
# The upstream checkout is never edited by hand: every change to it is a patch file here,
# applied on top of the pinned commit. Safe to re-run: a patch already applied is skipped,
# and a patch that neither applies nor is already applied stops the script.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=/dev/null
source "$here/env.sh"

checkout="$CLEARANCE_THIRD_PARTY/ml-amp"
pin=ba7035c285ef8bc40279bf99d335f997442a0968
head="$(git -C "$checkout" rev-parse HEAD)"
[ "$head" = "$pin" ] || { echo "ml-amp is at $head, not the pinned $pin" >&2; exit 1; }

for patch in "$here"/patches/ml-amp/*.patch; do
  [ -e "$patch" ] || { echo "no patches"; break; }
  name="$(basename "$patch")"
  if git -C "$checkout" apply --reverse --check "$patch" 2>/dev/null; then
    echo "already applied: $name"
  elif git -C "$checkout" apply --check "$patch"; then
    git -C "$checkout" apply "$patch"
    echo "applied: $name"
  else
    echo "$name neither applies to $checkout nor is already applied" >&2
    exit 1
  fi
done
git -C "$checkout" status --short
