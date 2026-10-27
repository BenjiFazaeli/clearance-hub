#!/usr/bin/env python3
"""Repository boundary checks, run in CI and locally (stdlib only, Python 3.8+).

1. No simulator imports outside the allowed paths.
2. A pull request diff must not touch protected paths. The diff is taken against
   origin/<base> in CI (GITHUB_BASE_REF) and against origin/main locally.
   Set CLEARANCE_ALLOW_PROTECTED=1 to allow a human-approved change; CI sets it
   when the pull request carries the `human-approved` label.

Keep PROTECTED in sync with .claude/hooks/protect.sh.
"""
import ast
import os
import subprocess
import sys
from pathlib import Path

SIM_MODULES = ("robosuite", "mujoco", "libero", "isaaclab", "isaacsim", "omni", "pxr")
SIM_IMPORT_ALLOWED = ()
PROTECTED = ('.claude/settings.json', '.claude/hooks/', '.github/workflows/', 'scripts/check_boundaries.py', 'docs/spec/', 'agents/SHARED_RULES.md', 'AGENTS.md')
SKIP_DIRS = {".git", ".venv", "__pycache__", "runs", "outputs", "wandb", "node_modules"}

ROOT = Path(__file__).resolve().parent.parent


def matches(rel, patterns):
    for pattern in patterns:
        if pattern.endswith("/"):
            if rel == pattern[:-1] or rel.startswith(pattern):
                return True
        elif rel == pattern:
            return True
    return False


def python_files():
    for dirpath, dirnames, filenames in os.walk(str(ROOT)):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            if name.endswith(".py"):
                yield Path(dirpath) / name


def sim_imports(path):
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names = [node.module]
        else:
            continue
        for name in names:
            if name.split(".")[0] in SIM_MODULES:
                yield node.lineno, name


def git(*args):
    return subprocess.run(
        ["git", *args], cwd=str(ROOT), capture_output=True, text=True, check=False
    )


def diff_base():
    if os.environ.get("GITHUB_EVENT_NAME") == "pull_request" and os.environ.get("GITHUB_BASE_REF"):
        return "origin/" + os.environ["GITHUB_BASE_REF"]
    return "origin/main"


def main():
    errors = []

    for path in python_files():
        rel = path.relative_to(ROOT).as_posix()
        if matches(rel, SIM_IMPORT_ALLOWED):
            continue
        try:
            for lineno, name in sim_imports(path):
                errors.append("{}:{}: simulator import '{}' outside {}".format(
                    rel, lineno, name, list(SIM_IMPORT_ALLOWED) or "any allowed path"))
        except SyntaxError as exc:
            errors.append("{}: cannot parse: {}".format(rel, exc))

    base = diff_base()
    if git("rev-parse", "--verify", "--quiet", base).returncode != 0:
        print("protected-path check skipped: {} does not exist".format(base))
    else:
        diff = git("diff", "--name-only", base + "...HEAD")
        if diff.returncode != 0:
            errors.append("git diff against {} failed: {}".format(base, diff.stderr.strip()))
        else:
            touched = [f for f in diff.stdout.splitlines() if matches(f, PROTECTED)]
            if touched and os.environ.get("CLEARANCE_ALLOW_PROTECTED") == "1":
                print("protected paths changed with CLEARANCE_ALLOW_PROTECTED=1: " + ", ".join(touched))
            else:
                for f in touched:
                    errors.append("{}: protected path changed relative to {}".format(f, base))

    for line in errors:
        print(line, file=sys.stderr)
    if errors:
        print("check_boundaries: {} problem(s)".format(len(errors)), file=sys.stderr)
        return 1
    print("check_boundaries: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
