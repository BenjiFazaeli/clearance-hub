"""Tests of the sweep feeder's decisions. No Slurm: the queue is given as squeue would print it."""
import pytest

from clearance_hub import feeder

NOW = 1_000_000.0
# Values for these tests only; the real ones are in ops/sweep_feeder.yaml.
SETTINGS = feeder.Settings(
    cap_gpu_minutes=1920, reserve_gpu_minutes=0, max_submit=50, keep_free_submit=5, max_simulators=6,
    simulator_minutes=190, long_minutes=240, server_minutes=480, lead_minutes=30, attach_minutes=15,
    startup_minutes=25, max_attempts=3, max_tries=6, max_actions=3, max_recent_servers=3,
)
FLUX = feeder.Policy("flux3", per_server=3, servers=1)
MOLMO = feeder.Policy("molmoact2", per_server=2, servers=2)


def job(job_id, name, state="RUNNING", index=None, gpus=1, limit=190.0, left=100.0, reason="None", start=NOW - 600):
    return feeder.Job(job_id, index, name, state, reason, gpus, limit, left, start if state == "RUNNING" else None)


def sweep(policy, lines=6, done=(), announced=((("900", NOW - 3600, NOW + 7200),)), **more):
    missing = {number: ["Task{}".format(number)] for number in range(1, lines + 1) if number not in done}
    return feeder.Sweep(policy=policy, lines=lines, missing=missing, announced=tuple(announced), **more)


def kinds(result):
    return [(action.kind, action.policy, action.line) for action in result.actions]


def test_slurm_times():
    assert feeder.slurm_minutes("3:10:00") == 190
    assert feeder.slurm_minutes("40:00") == 40
    assert feeder.slurm_minutes("1-02:00:30") == pytest.approx(1560.5)
    assert feeder.slurm_minutes("N/A") == 0 and feeder.slurm_minutes("UNLIMITED") == 0


def test_squeue_lines_as_the_cluster_prints_them():
    text = "\n".join([
        "7141049|N/A|sys/dashboard/sys/bc_ms_vs_code_rh9|RUNNING|None|gres/gpu:1|1|10:00:00|6:35:39|2026-11-17T11:59:53",
        "7143253|N/A|commander-serve|PENDING|ReqNodeNotAvail, May be reserved for other job|gres/gpu:h200:4|1|2:00:00|2:00:00|N/A",
        "7141981_2|2|baseline-flux3|PENDING|JobArrayTaskLimit|gres/gpu:rtx_6000:1|1|3:10:00|3:10:00|N/A",
        "7142085|N/A|molmoact2-session-retire|PENDING|BeginTime|N/A|1|5:00|5:00|2026-11-17T18:40:00",
    ])
    session, commander, element, cpu = feeder.parse_squeue(text)
    assert (session.gpus, session.limit_min, session.state) == (1, 600, "RUNNING") and session.start is not None
    assert session.left_min == pytest.approx(395.65)
    assert (commander.gpus, commander.limit_min, commander.start) == (4, 120, None)
    assert (element.index, element.name, element.reason) == (2, "baseline-flux3", "JobArrayTaskLimit")
    assert cpu.gpus == 0
    with pytest.raises(ValueError):
        feeder.parse_squeue("half a line|RUNNING")


def test_sacct_gives_folders_attempts_and_tries():
    text = "\n".join([
        "7134089_0|7134091|COMPLETED|7529",
        "7134089_15|7140053|TIMEOUT|10826",
        "7134089_15|7150001|FAILED|40",           # broke at its start: a try, not an attempt
        "7134089_18|7141954|CANCELLED by 911756|0",  # cancelled while pending: neither
        "7134089_[19-36%2]|7134089|CANCELLED by 911756|0",
        "7141980_0|7141985|RUNNING|9372",
    ])
    folders, attempts, tries, unclean = feeder.parse_sacct(text, quick_s=2100)
    assert folders == {"7134091", "7140053", "7150001", "7141954", "7141985"}
    assert attempts == {1: 1, 16: 1}
    assert tries == {1: 1, 16: 2}
    assert unclean == {"7140053": "TIMEOUT"}


def test_missing_by_line_keeps_only_unfinished_tasks():
    assert feeder.missing_by_line([["A", "B"], ["C"], ["D"]], {"A", "C"}) == {1: ["B"], 3: ["D"]}


def test_submits_the_next_lines_up_to_the_places_of_the_server():
    jobs = [job("1_0", "baseline-flux3", index=0), job("1_1", "baseline-flux3", "PENDING", index=1, reason="JobArrayTaskLimit")]
    result = feeder.plan(NOW, jobs, [sweep(FLUX)], SETTINGS)
    # Lines 1 and 2 are queued; one job runs on a server that carries three, so two more lines go in.
    assert kinds(result) == [("simulator", "flux3", 3), ("simulator", "flux3", 4)]
    assert result.summary["flux3"]["to_submit"] == 2 and not result.finished


def test_a_queued_line_is_never_submitted_twice():
    jobs = [job("1_{}".format(index), "baseline-flux3", "PENDING", index=index, reason="JobArrayTaskLimit") for index in range(6)]
    assert feeder.plan(NOW, jobs, [sweep(FLUX)], SETTINGS).actions == []


def test_stays_under_the_cap_and_counts_pending_jobs_that_could_start():
    session = job("7", "sys/dashboard", limit=600, left=400)
    commander = job("8", "commander-serve", "PENDING", gpus=4, limit=120, reason="Resources")
    later = job("9", "serve-flux3", "PENDING", limit=480, reason="BeginTime")
    server = job("900", "serve-flux3", limit=480, left=800)
    result = feeder.plan(NOW, [session, commander, later, server], [sweep(FLUX)], SETTINGS)
    # 400 + 480 (commander) + 800 = 1680 held; a begin-time job holds nothing; one 190-minute job fits.
    assert result.committed == 1680
    assert kinds(result) == [("simulator", "flux3", 1)]
    reserve = feeder.plan(NOW, [session, commander, server], [sweep(FLUX)],
                          feeder.Settings(**{**SETTINGS.__dict__, "reserve_gpu_minutes": 100}))
    assert reserve.actions == []


def test_no_simulator_job_without_an_open_server():
    closing = ((("900", NOW - 16000, NOW + 600),))  # closes in 10 minutes: too soon to count on
    result = feeder.plan(NOW, [job("900", "serve-flux3", left=200)], [sweep(FLUX, announced=closing)], SETTINGS)
    assert kinds(result) == [("server", "flux3", None)] and result.actions[0].why == "relay"


def test_relay_is_queued_once_and_holds_its_room():
    closing = ((("900", NOW - 16000, NOW + 1500),))  # 25 minutes left: open, but inside the lead time
    old = job("900", "serve-flux3", limit=480, left=230)
    first = feeder.plan(NOW, [old], [sweep(FLUX, announced=closing)], SETTINGS)
    assert kinds(first)[0] == ("server", "flux3", None)
    pending = job("901", "serve-flux3", "PENDING", limit=480, reason="Priority")
    second = feeder.plan(NOW, [old, pending], [sweep(FLUX, announced=closing)], SETTINGS)
    assert all(kind != "server" for kind, _, _ in kinds(second))
    assert second.committed == 230 + 480


def test_a_sweep_with_no_server_starts_only_with_room_and_free_places():
    idle = sweep(feeder.Policy("pi05", per_server=6, servers=1, start_slots=3), announced=())
    assert kinds(feeder.plan(NOW, [], [idle], SETTINGS)) == [("server", "pi05", None)]
    full = [job(str(n), "other", limit=480, left=450) for n in range(3)]  # 1350 held: 480 + 190 more does not fit
    assert feeder.plan(NOW, full, [idle], SETTINGS).actions == []
    busy = [job("5_{}".format(i), "baseline-flux3", index=i, left=10) for i in range(4)]  # 4 of 6 places taken
    assert all(policy != "pi05" for _, policy, _ in kinds(feeder.plan(NOW, busy, [sweep(FLUX), idle], SETTINGS)))


def test_a_second_server_only_when_the_sweep_allows_it_and_has_the_work():
    one_open = sweep(MOLMO, lines=8)
    assert ("server", "molmoact2", None) in kinds(feeder.plan(NOW, [], [one_open], SETTINGS))
    nearly_done = sweep(MOLMO, lines=8, done=(1, 2, 3, 4, 5, 6))  # two lines left: one server carries them
    assert ("server", "molmoact2", None) not in kinds(feeder.plan(NOW, [], [nearly_done], SETTINGS))
    assert ("server", "flux3", None) not in kinds(feeder.plan(NOW, [], [sweep(FLUX, lines=8)], SETTINGS))


def test_jobs_on_a_closed_server_take_no_place_on_the_new_one():
    fresh = ((("901", NOW - 300, NOW + 16000),))
    legacy = [job("1_{}".format(i), "baseline-flux3", index=i, start=NOW - 3000) for i in range(3)]
    result = feeder.plan(NOW, legacy, [sweep(FLUX, lines=8, announced=fresh)], SETTINGS)
    assert kinds(result) == [("simulator", "flux3", 4), ("simulator", "flux3", 5), ("simulator", "flux3", 6)]


def test_a_long_line_gets_the_long_limit_and_waits_for_a_server_with_time_left():
    long_open = ((("900", NOW - 600, NOW + 15600),))
    result = feeder.plan(NOW, [], [sweep(FLUX, lines=2, announced=long_open, long_lines=frozenset({1}))], SETTINGS)
    assert [(action.line, action.minutes) for action in result.actions] == [(1, 240), (2, 190)]
    short_open = ((("900", NOW - 12000, NOW + 4200),))  # 70 minutes left: under the 80 a long job needs
    result = feeder.plan(NOW, [job("9", "serve-flux3", "PENDING", reason="BeginTime")],
                         [sweep(FLUX, lines=2, announced=short_open, long_lines=frozenset({1}))], SETTINGS)
    assert [(action.line, action.minutes) for action in result.actions] == [(2, 190)]


def test_line_order_changes_what_goes_next_but_not_the_numbering():
    ordered = sweep(FLUX, lines=6, done=(5,), order=(5, 4, 2, 6))
    result = feeder.plan(NOW, [], [ordered], SETTINGS)
    # Line 5 is done; 4 then 2 then 6 go first, then the unnamed lines in numeric order.
    assert [action.line for action in result.actions] == [4, 2, 6]


def test_hold_plans_nothing():
    assert feeder.plan(NOW, [], [sweep(FLUX)], SETTINGS, hold=True).actions == []


def test_lines_are_given_up_after_enough_attempts_and_the_sweep_then_finishes():
    worn = sweep(FLUX, lines=3, done=(1, 2), attempts={3: 3}, tries={3: 3})
    result = feeder.plan(NOW, [job("900", "serve-flux3", left=300)], [worn], SETTINGS)
    assert result.summary["flux3"]["given_up"] == [3] and result.finished
    assert [(action.kind, action.job_id) for action in result.actions] == [("cancel", "900")]
    broken = sweep(FLUX, lines=3, done=(1, 2), tries={3: 6})
    assert feeder.plan(NOW, [], [broken], SETTINGS).summary["flux3"]["given_up"] == [3]


def test_a_failing_server_is_not_resubmitted_for_ever():
    stuck = sweep(FLUX, announced=(), recent_servers=3)
    assert feeder.plan(NOW, [job("1_0", "baseline-flux3", index=0)], [stuck], SETTINGS).actions == []


def test_submit_places_and_simulator_ceiling():
    crowd = [job(str(n), "other", "PENDING", gpus=0, reason="Priority") for n in range(44)]
    assert len(feeder.plan(NOW, crowd, [sweep(FLUX)], SETTINGS).actions) == 1  # 50 - 5 kept free - 44 queued
    running = [job("2_{}".format(i), "baseline-molmoact2", index=i, left=10) for i in range(4)]
    result = feeder.plan(NOW, running, [sweep(MOLMO, done=(1, 2, 3, 4), announced=()), sweep(FLUX)], SETTINGS)
    assert [line for kind, policy, line in kinds(result) if kind == "simulator"] == [1, 2]  # 4 running + 2 = the ceiling


FLUX60 = feeder.Policy("flux3", per_server=4, servers=1, stack="isaac6")
MOLMO60 = feeder.Policy("molmoact2", per_server=2, servers=1, stack="isaac6")


def test_stacks_name_jobs_and_folders_apart():
    assert FLUX.sim_job == "baseline-flux3" and FLUX.serve_job == "serve-flux3"
    assert FLUX60.sim_job == "baseline60-flux3" and FLUX60.serve_job == "serve60-flux3"
    assert feeder.STACKS["isaac6"].output_prefix == "baseline60_"
    assert feeder.STACKS["isaac6"].servers_dir == "servers60"
    assert "CLEARANCE_RETRY_WAIT_MINUTES=0" in feeder.STACKS["isaac6"].sim_exports
    with pytest.raises(KeyError):
        _ = feeder.Policy("x", 1, 1, stack="isaac7").sim_job


def test_an_isaac6_sweep_never_takes_isaac5_jobs_of_the_same_policy():
    jobs = [job(str(i), "baseline-flux3", index=i) for i in range(3)] + [job("9", "serve-flux3")]
    result = feeder.plan(NOW, jobs, [sweep(FLUX60)], SETTINGS)
    assert kinds(result) == [("simulator", "flux3", 1), ("simulator", "flux3", 2), ("simulator", "flux3", 3)]
    assert result.summary["flux3"]["running"] == 0


def test_simulator_places_are_counted_per_stack():
    settings = feeder.Settings(**{**SETTINGS.__dict__, "max_simulators": 2, "stack_max_simulators": {"isaac6": 1}})
    jobs = [job("1", "baseline-flux3", index=0), job("2", "baseline-flux3", index=1)]  # the rtx_6000 places are full
    result = feeder.plan(NOW, jobs, [sweep(FLUX), sweep(MOLMO60)], settings)
    assert kinds(result) == [("simulator", "molmoact2", 1)]
