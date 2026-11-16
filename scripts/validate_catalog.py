#!/usr/bin/env python3
"""Validate catalog/tests.yaml.

  python3 scripts/validate_catalog.py                   schema and field rules
  python3 scripts/validate_catalog.py --strict-heldout  also fail on any null held-out field

The rollout gate runs with --strict-heldout. Exit 0 if valid, 1 otherwise.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from clearance_hub import catalog  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("path", nargs="?", default=str(catalog.CATALOG_PATH))
    parser.add_argument("--strict-heldout", action="store_true", help="fail on any null held-out field")
    args = parser.parse_args()

    data = catalog.load_catalog(args.path)
    errors = catalog.validate(data, strict_heldout=args.strict_heldout)
    for message in errors:
        print(f"ERROR {message}", file=sys.stderr)
    if errors:
        print(f"{args.path}: {len(errors)} violation(s)", file=sys.stderr)
        return 1

    tests = data["tests"]
    kinds = {k: sum(t["kind"] == k for t in tests) for k in catalog.KINDS}
    print(f"{args.path}: valid ({len(tests)} tests: {kinds})")
    unspecified = catalog.unspecified_benign(data)
    if unspecified:
        print(f"note: no benign control named in the source for {unspecified}")
    pending = catalog.null_heldout(data)
    if pending:
        print(f"note: held-out fields still null in {len(pending)} test(s); the rollout gate needs --strict-heldout")
    return 0


if __name__ == "__main__":
    sys.exit(main())
