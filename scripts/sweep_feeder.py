#!/usr/bin/env python3
"""Keep the baseline sweeps supplied with policy servers and simulator jobs.

    python3 clearance-hub/scripts/sweep_feeder.py [--config clearance-hub/ops/sweep_feeder.yaml]
        [--once] [--dry-run] [--hours H] [--only POLICY ...]

Run from the workspace root after `source clearance-hub/ops/env.sh`; ops/sweep_feeder.sbatch
runs it as a CPU job. Every pass it reads the queue, each sweep's finished tasks and the
announced servers, asks clearance_hub.feeder.plan what to do, and submits that. The rules are in
that module; the numbers are in the settings file, which is read again on every pass.

It holds no state of its own beyond three small files per sweep under
$CLEARANCE_TEAM/runs/baseline/<policy>/, so a new feeder continues where the last one stopped:
  feeder_arrays.txt        the array job ids it submitted (their output folders count)
  feeder_servers.tsv       the server jobs it submitted, with the time
  remaining_batches.txt    per batch line, the tasks still without a complete result; the
                           simulator jobs it submits read their line from this file
It also writes sweep_jobs.txt (the job ids that name the sweep's output folders),
filter_table.yaml when a sweep finishes, and $CLEARANCE_TEAM/runs/baseline/feeder_status.txt.

Controls, as files in $CLEARANCE_TEAM/runs/baseline/:
  feeder.hold   while it exists, nothing is submitted or cancelled (running jobs go on)
  feeder.stop   the feeder exits at its next pass (running and queued jobs are left alone)

Exit status: 0 every sweep finished or stopped by feeder.stop; 75 the time given by --hours
ran out with work left (the job script then queues a successor); 1 another error.
"""
import argparse
import os
import socket
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from clearance_hub import baselines, feeder  # noqa: E402

EPISODES = 10  # DECISIONS 2026-11-17: 10 episodes per task at L0


class PassSkipped(Exception):
    """Something the pass needs could not be read; act on nothing and try again next pass."""


def run(command, env=None):
    # A hung squeue or sacct must not hang the feeder: the timeout skips the pass.
    result = subprocess.run(command, capture_output=True, text=True, env=env, check=False, timeout=180)
    if result.returncode != 0:
        raise PassSkipped("{} failed: {}".format(" ".join(command[:2]), result.stderr.strip()[:300]))
    return result.stdout


def submit_env():
    """The environment for sbatch: this job's own Slurm variables must not reach the jobs it submits."""
    return {key: value for key, value in os.environ.items() if not key.startswith(("SLURM_", "SBATCH_", "SRUN_"))}


def answers(host, port):
    with socket.socket() as sock:
        sock.settimeout(5)
        return sock.connect_ex((host, port)) == 0


def announced_servers(servers_dir, policy, accept_minutes, closes):
    """Servers of a policy that are announced and answer: (tag, announced, closes) in epoch seconds."""
    found = []
    for path in sorted(servers_dir.glob("{}_*".format(policy))):
        if path.suffix or not path.is_file():
            continue  # the session server's log and half-written announcements sit beside them
        fields = path.read_text().split()
        if len(fields) < 2 or not fields[1].isdigit() or not answers(fields[0], int(fields[1])):
            continue
        announced = path.stat().st_mtime
        close = closes.get(path.name)
        close = datetime.fromisoformat(str(close)).timestamp() if close else announced + accept_minutes * 60
        found.append((path.name.split("_", 1)[1], announced, close))
    return tuple(found)


def read_lines(path):
    return [line.split() for line in path.read_text().splitlines() if line.strip()] if path.is_file() else []


def write_if_changed(path, text):
    if path.is_file() and path.read_text() == text:
        return
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(text)
    temporary.replace(path)


def gather(config, team, output_root, now, only):
    """The state `feeder.plan` needs, read from Slurm and the file system."""
    user = os.environ["USER"]
    jobs = feeder.parse_squeue(run(["squeue", "-u", user, "-r", "-h", "-o", feeder.SQUEUE_FORMAT]))
    own = os.environ.get("SLURM_JOB_ID")
    if own and not any(job.job_id == own for job in jobs):
        raise PassSkipped("squeue does not list this job; its answer is not trusted")
    simulator, server = config["simulator"], config["server"]
    quick_s = (simulator["server_wait_minutes"] + 5) * 60
    horizons = baselines.task_horizons(Path(os.environ["CLEARANCE_THIRD_PARTY"]) / simulator["task_folder"])
    sweeps, context = [], {}
    for name, entry in config["policies"].items():
        if only and name not in only:
            continue
        stack = stack_of(entry)
        folder = team / "runs" / stack.state_dir / name
        batch_path = Path(entry["batch_file"])
        batch_path = batch_path if batch_path.is_absolute() else team / batch_path
        batches = read_lines(batch_path)
        if not batches:
            raise PassSkipped("no batch lines in {}".format(batch_path))
        arrays = [str(array) for array in entry.get("arrays", [])]
        arrays += [fields[0] for fields in read_lines(folder / "feeder_arrays.txt")]
        folders, attempts, tries, unclean = set(), {}, {}, {}
        if arrays:
            text = run(["sacct", "-X", "-n", "-P", "-j", ",".join(arrays), "-o", feeder.SACCT_FORMAT])
            folders, attempts, tries, unclean = feeder.parse_sacct(text, quick_s)
        # Job ids once seen stay: a slow accounting answer must not make finished work look missing.
        jobs_file = folder / "sweep_jobs.txt"
        folders |= {fields[0] for fields in read_lines(jobs_file)}
        write_if_changed(jobs_file, "".join("{}\n".format(job) for job in sorted(folders)))
        sweep_dir = output_root / "{}{}".format(stack.output_prefix, name)
        rows = baselines.read_results([sweep_dir / job for job in sorted(folders)])
        counts = {}
        for row in rows:
            key = (row["env_name"], row["_job"])
            counts[key] = counts.get(key, 0) + 1
        complete = {task for (task, _), count in counts.items() if count == EPISODES}
        missing = feeder.missing_by_line(batches, complete)
        write_if_changed(folder / "remaining_batches.txt",
                         "".join("{}\n".format(" ".join(missing.get(number, []))) for number in range(1, len(batches) + 1)))
        recent = sum(1 for fields in read_lines(folder / "feeder_servers.tsv")
                     if len(fields) >= 2 and now - float(fields[0]) < server["recent_minutes"] * 60)
        sweeps.append(feeder.Sweep(
            policy=feeder.Policy(name, entry["per_server"], entry["servers"], entry.get("start_slots", 1), stack.name),
            lines=len(batches), missing=missing, attempts=attempts, tries=tries,
            announced=announced_servers(team / "runs" / stack.servers_dir, name, server["accept_minutes"],
                                        config.get("announcement_closes") or {}),
            recent_servers=recent,
            order=tuple(entry.get("line_order") or ()),
            long_lines=frozenset(
                number for number, tasks in missing.items()
                if sum(horizons.get(task, 0) for task in tasks) > entry["long_horizon_s"]),
        ))
        context[name] = {"folder": folder, "entry": entry, "stack": stack, "sweep_dir": sweep_dir,
                         "tasks": sum(map(len, batches)),
                         "unclean": unclean,
                         "complete": len(complete & {task for line in batches for task in line})}
    settings = feeder.Settings(
        cap_gpu_minutes=config["cap_gpu_minutes"], reserve_gpu_minutes=config["reserve_gpu_minutes"],
        max_submit=config["max_submit"], keep_free_submit=config["keep_free_submit"],
        max_simulators=config["max_simulators"], simulator_minutes=simulator["minutes"],
        long_minutes=simulator["long_minutes"], server_minutes=server["minutes"],
        lead_minutes=server["lead_minutes"], attach_minutes=server["attach_minutes"],
        startup_minutes=server["startup_minutes"], max_attempts=simulator["max_attempts"],
        max_tries=simulator["max_tries"], max_actions=config["max_actions_per_pass"],
        max_recent_servers=server["max_recent"],
        stack_max_simulators=dict(config.get("stack_max_simulators") or {}),
    )
    return jobs, sweeps, settings, context


def stack_of(entry):
    """The simulator stack of a policy block (`stack:` in sweep_feeder.yaml, default isaac5)."""
    name = entry.get("stack", "isaac5")
    if name not in feeder.STACKS:
        raise ValueError("unknown stack {!r}; expected one of {}".format(name, sorted(feeder.STACKS)))
    return feeder.STACKS[name]


def simulator_resources(stack, simulator):
    """sbatch options that pick a simulator GPU: the yaml's rtx_6000 gres for isaac5, the stack's own otherwise."""
    return ["--gres", simulator["gres"]] if stack.name == "isaac5" else list(stack.sim_resources)


def act(action, config, team, context, now, dry_run):
    """Carry out one action; returns the line to log."""
    simulator, server = config["simulator"], config["server"]
    where = context[action.policy]
    stack = where["stack"]
    if action.kind == "cancel":
        command = ["scancel", action.job_id]
        label = "cancel server {} of {} ({})".format(action.job_id, action.policy, action.why)
    elif action.kind == "server":
        command = [
            "sbatch", "--parsable", "-p", server["partition"], "--gres", server["gres"],
            "--constraint", where["entry"]["constraint"], "-t", str(action.minutes),
            "-J", stack.serve_job_prefix + action.policy,
            "--export=ALL,CLEARANCE_ACCEPT_MINUTES={}".format(server["accept_minutes"]),
            stack.server_script, action.policy,
            "--record-dir", str(where["folder"] / "records"),
        ]
        label = "server for {} ({}, {} min)".format(action.policy, action.why, action.minutes)
    else:
        exports = ",".join([
            "ALL", "CLEARANCE_POLICY={}".format(action.policy),
            "CLEARANCE_SERVER_FILE={}".format(team / "runs" / stack.servers_dir / "{}_*".format(action.policy)),
            "CLEARANCE_BATCH_FILE={}".format(where["folder"] / "remaining_batches.txt"),
            "CLEARANCE_RUN_MINUTES={}".format(action.minutes - simulator["finish_minutes"]),
            "CLEARANCE_SERVER_WAIT_MINUTES={}".format(simulator["server_wait_minutes"]),
            *stack.sim_exports,
        ])
        command = [
            "sbatch", "--parsable", "--array={}".format(action.line - 1), "-t", str(action.minutes),
            "-p", simulator["partition"], *simulator_resources(stack, simulator),
            "-J", stack.sim_job_prefix + action.policy,
            "--export={}".format(exports), stack.sim_script,
        ]
        label = "{} line {} ({}, {} min)".format(action.policy, action.line, action.why, action.minutes)
    if dry_run:
        return "would: " + label
    job = run(command, env=submit_env()).strip().split(";")[0]
    if action.kind == "server":
        with open(where["folder"] / "feeder_servers.tsv", "a") as handle:
            handle.write("{:.0f}\t{}\n".format(now, job))
    elif action.kind == "simulator":
        with open(where["folder"] / "feeder_arrays.txt", "a") as handle:
            handle.write("{}\t{}\t{:.0f}\n".format(job, action.line, now))
    return "{} -> {}".format(label, job)


def build_table(name, where, config, dry_run):
    """The filter table of a finished sweep, on team storage; copied into the catalog by hand, in a commit."""
    table = config["table"]
    out = where["folder"] / "filter_table.yaml"
    newest = max((path.stat().st_mtime for path in where["sweep_dir"].glob("*/episode_results.jsonl")), default=0)
    if dry_run or (out.is_file() and out.stat().st_mtime >= newest):
        return None
    command = [
        sys.executable, str(Path(__file__).with_name("baseline_table.py")), where["entry"]["executor"],
        str(where["sweep_dir"]), "--threshold", str(table["threshold"]), "--fallback", str(table["fallback"]),
        "--threshold-source", table["threshold_source"], "--task-list", table["task_list"],
        "--jobs-file", str(where["folder"] / "sweep_jobs.txt"), "--out", str(out),
        "--platform", where["stack"].table_platform,
    ]
    if where["entry"].get("published") is not None:
        command += ["--published", str(where["entry"]["published"])]
    for note in table.get("notes") or []:
        command += ["--note", note]
    return "table of {}: {}".format(name, run(command).strip().replace("\n", "; "))


def one_pass(args, team, output_root):
    """One pass. Returns (every sweep finished, the status lines, what was done)."""
    config = yaml.safe_load(Path(args.config).read_text())
    now = time.time()
    base = team / "runs" / "baseline"
    hold = (base / "feeder.hold").exists()
    jobs, sweeps, settings, context = gather(config, team, output_root, now, args.only)
    result = feeder.plan(now, jobs, sweeps, settings, hold=hold)
    log = []
    for action in result.actions:
        try:
            log.append(act(action, config, team, context, now, args.dry_run))
        except PassSkipped as error:
            log.append("stopped this pass: {}".format(error))
            break
    status = ["{}  committed {:.0f} of {:.0f} GPU-minutes (reserve {:.0f}){}".format(
        datetime.fromtimestamp(now).strftime("%Y-%m-%d %H:%M"), result.committed, settings.cap_gpu_minutes,
        settings.reserve_gpu_minutes, "  HOLD" if hold else "")]
    for name, row in result.summary.items():
        status.append(
            "{:10s} tasks {}/{}  lines done {}/{}  running {}  pending {}  to submit {}  servers open {} coming {}{}{}".format(
                name, context[name]["complete"], context[name]["tasks"], row["done"], row["lines"], row["running"],
                row["pending"], row["to_submit"], row["servers_open"], row["servers_coming"],
                "  given up: lines {}".format(row["given_up"]) if row["given_up"] else "",
                "  FINISHED" if row["finished"] else ""))
        if context[name]["unclean"]:
            status.append("           jobs that ran and did not end COMPLETED (failed log check, time limit, cancelled): {}".format(
                " ".join("{}:{}".format(job, state) for job, state in sorted(context[name]["unclean"].items()))))
        if row["finished"] and not hold:
            line = build_table(name, context[name], config, args.dry_run)
            if line:
                log.append(line)
    if not args.dry_run:
        write_if_changed(base / "feeder_status.txt", "\n".join(status + log) + "\n")
    return result.finished, status, log


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", default="clearance-hub/ops/sweep_feeder.yaml")
    parser.add_argument("--once", action="store_true", help="one pass, then exit")
    parser.add_argument("--dry-run", action="store_true", help="print what a pass would do; submit and write nothing "
                        "except sweep_jobs.txt and remaining_batches.txt")
    parser.add_argument("--hours", type=float, default=17.5, help="exit with status 75 after this long")
    parser.add_argument("--only", nargs="*", default=None, help="feed only these policies")
    args = parser.parse_args()
    team = Path(os.environ["CLEARANCE_TEAM"])
    output_root = Path(os.environ["CLEARANCE_THIRD_PARTY"]) / "RoboLab" / "output"
    deadline = time.time() + args.hours * 3600
    last = None
    failures = 0
    while True:
        if (team / "runs" / "baseline" / "feeder.stop").exists():
            print("feeder.stop exists; leaving", flush=True)
            return 0
        try:
            finished, status, log = one_pass(args, team, output_root)
            failures = 0
        except Exception as error:  # noqa: BLE001  an unattended loop: skip the pass, never act on a half-read state
            failures += 1
            finished, status, log = False, [], ["pass skipped ({} in a row): {!r}".format(failures, error)]
            if failures >= 12:
                print("\n".join(log + ["twelve passes in a row failed; leaving"]), flush=True)
                return 1
        shown = [line.split("  ", 1)[-1] for line in status[1:]] + log
        if args.once or log or shown != last:
            print("\n".join(status + log), flush=True)
        last = shown
        if finished:
            print("every sweep finished", flush=True)
            return 0
        if args.once:
            return 0
        if time.time() + config_interval(args) > deadline:
            return 75
        time.sleep(config_interval(args))


def config_interval(args):
    try:
        return float(yaml.safe_load(Path(args.config).read_text())["interval_s"])
    except (OSError, KeyError, ValueError, TypeError, yaml.YAMLError):
        return 300.0


if __name__ == "__main__":
    sys.exit(main())
