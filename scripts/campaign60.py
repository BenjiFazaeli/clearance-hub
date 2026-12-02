#!/usr/bin/env python3
"""Helpers of ops/campaign60.sbatch (prompt 03): run config, episode-level resume, storage gate, bytes.

    campaign60.py settings <config.yaml> <executor>            shell assignments of the executor's settings
    campaign60.py plan <run folder> --task T --episodes N --envs E   prune undone rows; print the runs needed (JSON)
    campaign60.py done <run folder> --episode N [--info JSON]   write an episode's done marker
    campaign60.py storage <config.yaml> <executor> --episodes N [--team DIR]   exit 0 if the gate passes, 75 if not
    campaign60.py bytes <task dir> [--request-store DIR] [--json OUT]        bytes per part and per episode
"""
import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from clearance_hub import campaign60  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("settings")
    p.add_argument("config")
    p.add_argument("executor")
    p = sub.add_parser("plan")
    p.add_argument("folder")
    p.add_argument("--task", required=True)
    p.add_argument("--episodes", type=int, required=True)
    p.add_argument("--envs", type=int, default=1)
    p = sub.add_parser("done")
    p.add_argument("folder")
    p.add_argument("--episode", type=int, required=True)
    p.add_argument("--info", default="{}")
    p = sub.add_parser("storage")
    p.add_argument("config")
    p.add_argument("executor")
    p.add_argument("--episodes", type=int, required=True)
    p.add_argument("--team", default=os.environ.get("CLEARANCE_TEAM"))
    p = sub.add_parser("bytes")
    p.add_argument("task_dir")
    p.add_argument("--request-store", default=None)
    p.add_argument("--json", default=None)
    args = parser.parse_args()

    if args.command == "settings":
        sys.stdout.write(campaign60.shell_assignments(campaign60.executor_settings(campaign60.load_config(args.config), args.executor)))
    elif args.command == "plan":
        print(json.dumps(campaign60.plan(args.folder, args.task, args.episodes, args.envs)))
    elif args.command == "done":
        print(campaign60.mark_done(args.folder, args.episode, json.loads(args.info)))
    elif args.command == "storage":
        settings = campaign60.executor_settings(campaign60.load_config(args.config), args.executor)
        if not args.team:
            print("set CLEARANCE_TEAM or --team", file=sys.stderr)
            return 64
        gate = campaign60.storage_gate(args.team, campaign60.projected_bytes(settings["bytes_per_episode_mb"], args.episodes),
                                       settings["floor_free_gb"])
        print("storage gate: free {:.1f} GB, projected {:.1f} GB for {} episode(s) at {} MB each, floor {:.0f} GB: {}".format(
            gate["free_bytes"] / 2**30, gate["projected_bytes"] / 2**30, args.episodes, settings["bytes_per_episode_mb"],
            gate["floor_bytes"] / 2**30, "ok" if gate["ok"] else "REFUSED (free space minus the projection would fall below the floor)"))
        return 0 if gate["ok"] else 75
    elif args.command == "bytes":
        report = campaign60.bytes_by_part(args.task_dir, args.request_store)
        print(campaign60.format_bytes_report(report))
        if args.json:
            with open(args.json, "w", encoding="utf-8") as handle:
                json.dump(report, handle, indent=1, sort_keys=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
