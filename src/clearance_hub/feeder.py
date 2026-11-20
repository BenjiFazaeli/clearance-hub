"""Decisions of the sweep feeder (ops/sweep_feeder.sbatch, scripts/sweep_feeder.py).

The feeder keeps the baseline sweeps supplied with policy servers and simulator jobs while no
session is open. This module only decides: `plan` takes the queue as `squeue` printed it and
each sweep's remaining work, and returns the jobs to submit or cancel now. It runs no command
and reads no file, so every rule here is tested without Slurm.

The limits it works inside (docs/throughput.md, docs/ice-facts.md):

- The QOS caps the summed GPUs x remaining time limit of a user's running jobs. The feeder
  counts what is running, what is pending and could start, and what it is about to submit,
  and stays under the cap, so a job somebody else queued (an AMP1 commander) keeps its room.
- The QOS caps submitted jobs per user, so the batch lines of a sweep are queued a few at a time.
- A policy server carries only so many simulator jobs, and stops taking new ones some time
  before its limit, so a sweep needs a new server before the old one closes.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime

# squeue -r -h -o: job id, array index, name, state, reason, GPUs per node, nodes, time limit,
# time left, start time.
SQUEUE_FORMAT = "%i|%K|%j|%T|%r|%b|%D|%l|%L|%S"
SACCT_FORMAT = "JobID,JobIDRaw,State,ElapsedRaw"

# A pending job with one of these reasons cannot start whatever the cap allows, so it holds no
# room under the cap yet.
WAITS_ON_SOMETHING_ELSE = frozenset({"BeginTime", "Dependency", "JobArrayTaskLimit", "JobHeldUser", "JobHeldAdmin"})
NOT_ENDED = frozenset({"RUNNING", "PENDING", "REQUEUED", "RESIZING", "SUSPENDED", "COMPLETING"})


def slurm_minutes(text: str) -> float:
    """Minutes of a Slurm time as squeue prints it: `M:S`, `H:M:S` or `D-H:M:S`. Anything else is 0."""
    text = text.strip()
    days = 0
    if "-" in text:
        head, text = text.split("-", 1)
        if not head.isdigit():
            return 0.0
        days = int(head)
    parts = text.split(":")
    if not 2 <= len(parts) <= 3 or not all(part.isdigit() for part in parts):
        return 0.0
    numbers = [int(part) for part in parts]
    hours = numbers[0] if len(numbers) == 3 else 0
    minutes, seconds = numbers[-2], numbers[-1]
    return days * 1440 + hours * 60 + minutes + seconds / 60


@dataclass(frozen=True)
class Job:
    job_id: str
    index: int | None  # array index; a sweep's simulator job runs batch line index + 1
    name: str
    state: str
    reason: str
    gpus: int
    limit_min: float
    left_min: float
    start: float | None  # epoch seconds, running jobs only


def parse_squeue(text: str) -> list[Job]:
    """Jobs from `squeue -r -h -o SQUEUE_FORMAT`. A line that does not parse is an error, never skipped:
    acting on half a queue would submit work that is already queued."""
    jobs = []
    for line in text.splitlines():
        if not line.strip():
            continue
        parts = line.split("|")
        if len(parts) != 10:
            raise ValueError("unexpected squeue line: {!r}".format(line))
        job_id, index, name, state, reason, gres, nodes, limit, left, start = (part.strip() for part in parts)
        gpus = 0
        if gres.startswith("gres/gpu"):
            last = gres.rsplit(":", 1)[-1]
            gpus = (int(last) if last.isdigit() else 1) * (int(nodes) if nodes.isdigit() else 1)
        started = None
        if state == "RUNNING":
            try:
                started = datetime.fromisoformat(start).timestamp()
            except ValueError:
                started = None
        jobs.append(Job(job_id, int(index) if index.isdigit() else None, name, state, reason, gpus,
                        slurm_minutes(limit), slurm_minutes(left), started))
    return jobs


_ARRAY_ELEMENT = re.compile(r"^\d+_(\d+)$")


def parse_sacct(text: str, quick_s: int) -> tuple[set[str], dict[int, int], dict[int, int], dict[str, str]]:
    """From `sacct -X -n -P -o SACCT_FORMAT` over a sweep's arrays: the job ids that name its
    output folders, and per batch line how many jobs ran and ended (`attempts`) and how many
    ended at all (`tries`). A job that ended within `quick_s` did not run its batch (no server
    answered, or the job broke at its start), so it is a try but not an attempt. One cancelled
    while pending is neither. Last, the jobs that ran and did not end as COMPLETED, with their
    state: a failed log check or a time limit, to be looked at before a table is trusted.
    """
    folders: set[str] = set()
    attempts: dict[int, int] = {}
    tries: dict[int, int] = {}
    unclean: dict[str, str] = {}
    for line in text.splitlines():
        parts = line.strip().split("|")
        if len(parts) != 4:
            continue
        element = _ARRAY_ELEMENT.match(parts[0])
        if not element or not parts[1].isdigit():
            continue
        folders.add(parts[1])
        state = parts[2].split()[0] if parts[2] else ""
        if state in NOT_ENDED:
            continue
        number = int(element.group(1)) + 1
        elapsed = int(parts[3]) if parts[3].isdigit() else 0
        if not (state == "CANCELLED" and elapsed == 0):  # cancelled while pending: never started
            tries[number] = tries.get(number, 0) + 1
        if elapsed > quick_s:
            attempts[number] = attempts.get(number, 0) + 1
            if state != "COMPLETED":
                unclean[parts[1]] = state
    return folders, attempts, tries, unclean


def missing_by_line(batches: list[list[str]], complete: set[str]) -> dict[int, list[str]]:
    """Per batch line (1-based) the tasks without a complete result; finished lines are left out."""
    missing = {}
    for number, tasks in enumerate(batches, start=1):
        left = [task for task in tasks if task not in complete]
        if left:
            missing[number] = left
    return missing


@dataclass(frozen=True)
class Stack:
    """A simulator stack the sweep runs on: where its jobs, files and GPUs are."""
    name: str
    sim_job_prefix: str  # simulator job name = prefix + policy
    serve_job_prefix: str  # server job name = prefix + policy
    state_dir: str  # runs/<state_dir>/<policy>/: batch bookkeeping, records, table
    output_prefix: str  # RoboLab/output/<output_prefix><policy>/<job>/
    servers_dir: str  # runs/<servers_dir>/<policy>_<job>: server announcements
    sim_script: str
    server_script: str
    sim_resources: tuple[str, ...]  # sbatch options that pick the simulator GPU
    sim_exports: tuple[str, ...] = ()  # extra KEY=VALUE for the simulator job
    table_platform: str = "robolab"


# Isaac Sim 5.0 renders only on the rtx_6000 nodes (driver 580); Isaac Sim 6.0.1 runs on the
# l40s and a40 nodes (driver 615; jobs 7165897, 7170895) and on the Blackwell MIG 2g.48gb slices
# of ice-bw-gpu (closed-loop MolmoAct2 and FLUX runs passed there 2026-11-19, holder job 7180466;
# the job script passes the slice's MIG UUID into the container). The isaac6 resources therefore
# name both partitions, and the later --partition overrides the yaml's ice-gpu. The two stacks
# never share job names, output, state or server folders, so their sweeps cannot take each other's
# jobs or servers. Unattended isaac6 jobs do not hold their GPU after a failure (retry wait 0):
# nobody is there to retry.
STACKS = {
    "isaac5": Stack(
        "isaac5", "baseline-", "serve-", "baseline", "baseline_", "servers",
        "clearance-hub/ops/robolab_baseline.sbatch", "clearance-hub/ops/serve_policy.sbatch",
        ("--gres", "gpu:rtx_6000:1"),
    ),
    "isaac6": Stack(
        "isaac6", "baseline60-", "serve60-", "baseline60", "baseline60_", "servers60",
        "clearance-hub/ops/robolab60_baseline.sbatch", "clearance-hub/ops/serve_policy60.sbatch",
        ("--partition", "ice-gpu,ice-bw-gpu", "--gres", "gpu:1",
         "--constraint", "gpu-l40s|gpu-a40|gpu-rtxpro-blackwell"),
        ("CLEARANCE_RENDER=ngx_dlssq", "CLEARANCE_RETRY_WAIT_MINUTES=0"),
        "robolab_isaac6",
    ),
}


@dataclass(frozen=True)
class Policy:
    name: str
    per_server: int  # simulator jobs one server carries
    servers: int  # servers the sweep may hold at once
    start_slots: int = 1  # free simulator places wanted before a sweep with no server starts one
    stack: str = "isaac5"  # key of STACKS

    @property
    def sim_job(self) -> str:
        return STACKS[self.stack].sim_job_prefix + self.name

    @property
    def serve_job(self) -> str:
        return STACKS[self.stack].serve_job_prefix + self.name


@dataclass(frozen=True)
class Settings:
    cap_gpu_minutes: float
    reserve_gpu_minutes: float
    max_submit: int
    keep_free_submit: int
    max_simulators: int
    simulator_minutes: int
    long_minutes: int  # time limit of a job whose line is in the sweep's `long_lines`
    server_minutes: int
    lead_minutes: float  # a server this close to closing is replaced
    attach_minutes: float  # a server must stay open this long for new jobs to count on it
    startup_minutes: float  # a running server job this young may still be loading its model
    max_attempts: int  # jobs that ran a line's batch and ended before the line is given up
    max_tries: int  # jobs of a line that ended at all, however quickly, before it is given up
    max_actions: int  # simulator jobs submitted per sweep in one pass
    max_recent_servers: int  # server jobs per sweep within the recent window; a server that keeps
    # failing at its start is not resubmitted for ever
    # Simulator places per stack; a stack not named here gets `max_simulators` (the rtx_6000 limit).
    stack_max_simulators: dict[str, int] = field(default_factory=dict)

    def simulator_places(self, stack: str) -> int:
        return self.stack_max_simulators.get(stack, self.max_simulators)


@dataclass(frozen=True)
class Sweep:
    """One policy's sweep at one moment."""
    policy: Policy
    lines: int
    missing: dict[int, list[str]]
    attempts: dict[int, int] = field(default_factory=dict)
    tries: dict[int, int] = field(default_factory=dict)
    # Servers that answer, as (job id or tag in the announcement's name, announced, closes), epoch seconds.
    announced: tuple[tuple[str, float, float], ...] = ()
    recent_servers: int = 0  # server jobs the feeder submitted for this sweep in the recent window
    # Lines whose remaining tasks need the long time limit (their summed horizon is over the
    # policy's threshold). A server stops taking jobs early enough for an ordinary job only, so
    # a long job is submitted only while a server stays open for the difference as well.
    long_lines: frozenset[int] = frozenset()
    # Submission order of the batch lines (line numbers, most promising first); lines not named
    # come after, in numeric order. It changes only which line goes next, never the numbering.
    order: tuple[int, ...] = ()


@dataclass(frozen=True)
class Action:
    kind: str  # "server", "simulator" or "cancel"
    policy: str
    line: int | None = None
    minutes: int | None = None
    job_id: str | None = None
    why: str = ""


@dataclass
class Plan:
    actions: list[Action]
    committed: float  # GPU-minutes held before this plan's actions
    summary: dict[str, dict]
    finished: bool


def _is_simulator(job: Job, policy: Policy) -> bool:
    return job.name == policy.sim_job and job.index is not None


def plan(now: float, jobs: list[Job], sweeps: list[Sweep], settings: Settings, hold: bool = False) -> Plan:
    """What to submit and cancel now. `sweeps` are in priority order; `hold` plans nothing."""
    policies = [sweep.policy for sweep in sweeps]
    committed = 0.0
    for job in jobs:
        simulator = any(_is_simulator(job, policy) for policy in policies)
        if job.state == "RUNNING":
            committed += job.gpus * job.left_min
        elif job.state == "PENDING" and not simulator and job.reason not in WAITS_ON_SOMETHING_ELSE:
            committed += job.gpus * job.limit_min

    # Per sweep: the jobs it has, and how many pending simulators may start soon. An array below
    # its throttle shows every pending element as startable, so the count stops at the places
    # its servers have.
    views = []
    simulators_now: dict[str, int] = {}  # per stack: each stack has its own GPUs
    for sweep in sweeps:
        mine = [job for job in jobs if _is_simulator(job, sweep.policy)]
        running = [job for job in mine if job.state == "RUNNING"]
        startable = [job for job in mine if job.state == "PENDING" and job.reason not in WAITS_ON_SOMETHING_ELSE]
        open_servers = [server for server in sweep.announced if server[2] - now > settings.attach_minutes * 60]
        places = sweep.policy.per_server * len(open_servers)
        # A simulator that started before the oldest answering server announced itself is on a
        # server that has closed, and takes no place on the open ones.
        oldest = min((server[1] for server in sweep.announced), default=None)
        attached = [job for job in running if oldest is not None and (job.start is None or job.start >= oldest - 60)]
        soon = min(len(startable), max(0, places - len(attached)))
        committed += sum(job.gpus * job.limit_min for job in startable[:soon])
        stack = sweep.policy.stack
        simulators_now[stack] = simulators_now.get(stack, 0) + len(running) + soon
        views.append((sweep, mine, running, startable, open_servers, places, attached))
    before = committed

    limit = settings.cap_gpu_minutes - settings.reserve_gpu_minutes
    slots = settings.max_submit - settings.keep_free_submit - len(jobs)
    actions: list[Action] = []
    summary: dict[str, dict] = {}
    all_finished = True

    def room_for(minutes: float) -> bool:
        return committed + minutes <= limit

    for sweep, mine, running, startable, open_servers, places, attached in views:
        policy = sweep.policy
        queued = {job.index + 1 for job in mine}
        running_lines = {job.index + 1 for job in running}
        given_up = sorted(
            number for number in sweep.missing
            if number not in queued
            and (sweep.attempts.get(number, 0) >= settings.max_attempts or sweep.tries.get(number, 0) >= settings.max_tries)
        )
        todo = sorted(number for number in sweep.missing if number not in queued and number not in given_up)
        if sweep.order:
            rank = {number: index for index, number in enumerate(sweep.order)}
            todo.sort(key=lambda number: (rank.get(number, len(rank)), number))
        waiting = [number for number in sweep.missing if number not in running_lines and number not in given_up]
        finished = not mine and not todo
        all_finished = all_finished and finished

        announced_ids = {server[0] for server in sweep.announced}
        serve_jobs = [job for job in jobs if job.name == policy.serve_job]
        stack = policy.stack
        coming = [
            job for job in serve_jobs
            if job.state == "PENDING"
            or (job.state == "RUNNING" and job.job_id not in announced_ids
                and job.limit_min - job.left_min < settings.startup_minutes)
        ]
        fresh = [server for server in sweep.announced if server[2] - now > settings.lead_minutes * 60]
        submitted = 0

        if finished and not hold:
            for job in serve_jobs:
                actions.append(Action("cancel", policy.name, job_id=job.job_id, why="sweep finished"))

        if waiting and not hold and slots > 0 and sweep.recent_servers < settings.max_recent_servers:
            have = len(fresh) + len(coming)
            started = bool(sweep.announced) or bool(running)
            free_places = settings.simulator_places(stack) - simulators_now.get(stack, 0)
            why = None
            if have == 0 and started:
                # The sweep is under way and its last server is closing: queue the next one
                # whatever the cap says. While it is pending it holds its room, so simulator
                # jobs stop being added until it has started.
                why = "relay"
            elif have == 0 and room_for(settings.server_minutes + settings.simulator_minutes) \
                    and free_places >= policy.start_slots:
                why = "first server"
            elif 0 < have < policy.servers and len(waiting) > policy.per_server * have \
                    and room_for(settings.server_minutes + settings.simulator_minutes):
                why = "further server"
            if why:
                actions.append(Action("server", policy.name, minutes=settings.server_minutes, why=why))
                committed += settings.server_minutes
                slots -= 1
                coming = coming + [None]

        free = places - len(attached) - len(startable)
        open_for = max((server[2] - now for server in sweep.announced), default=0.0) / 60
        long_extra = settings.long_minutes - settings.simulator_minutes + 2 * settings.attach_minutes
        for number in list(todo):
            if (hold or free <= 0 or slots <= 0 or submitted >= settings.max_actions
                    or simulators_now.get(stack, 0) >= settings.simulator_places(stack)):
                break
            long = number in sweep.long_lines
            minutes = settings.long_minutes if long else settings.simulator_minutes
            if long and open_for < long_extra:
                continue  # waits for a server with enough of its open time left
            if not room_for(minutes):
                break
            todo.remove(number)
            why = ("retry" if sweep.attempts.get(number, 0) else "first run") + (", long line" if long else "")
            actions.append(Action("simulator", policy.name, line=number, minutes=minutes, why=why))
            committed += minutes
            slots -= 1
            free -= 1
            submitted += 1
            simulators_now[stack] = simulators_now.get(stack, 0) + 1

        summary[policy.name] = {
            "lines": sweep.lines,
            "done": sweep.lines - len(sweep.missing),
            "running": len(running),
            "pending": len(mine) - len(running),
            "to_submit": len(todo),
            "given_up": given_up,
            "servers_open": len(open_servers),
            "servers_coming": len(coming),
            "finished": finished,
        }
    return Plan(actions, before, summary, all_finished)
