import os
import stat
import subprocess
from pathlib import Path

import pytest

from clearance_hub import storage_ledger

HUB = Path(__file__).resolve().parents[1]


def test_append_creates_a_group_writable_ledger_with_a_header_and_reads_it_back(tmp_path):
    path = storage_ledger.append(tmp_path, "100", "A", "amp1", 20, 1_200_000_000, user="alice")
    assert path == tmp_path / "coord" / "storage_ledger.tsv"
    assert stat.S_IMODE(os.stat(path).st_mode) & stat.S_IWGRP
    storage_ledger.append(tmp_path, "101", "B2", "flux3_action", 10, 150_000_000, user="bob")
    rows = storage_ledger.read(tmp_path)
    assert path.read_text().splitlines()[0] == "\t".join(storage_ledger.COLUMNS)
    assert [(r["job_id"], r["user"], r["lane"], r["executor"], r["runs"], r["projected_bytes"]) for r in rows] == [
        ("100", "alice", "A", "amp1", "20", "1200000000"), ("101", "bob", "B2", "flux3_action", "10", "150000000")]
    with pytest.raises(ValueError, match="no tab"):
        storage_ledger.append(tmp_path, "102", "A\tB", "amp1", 1, 1)


def test_the_gate_counts_only_live_jobs_of_any_user(tmp_path):
    storage_ledger.append(tmp_path, "100", "A", "amp1", 20, 10 * 1024**3, user="alice")
    storage_ledger.append(tmp_path, "101", "B2", "flux3_action", 10, 5 * 1024**3, user="bob")
    storage_ledger.append(tmp_path, "102", "B2", "pi05", 10, 7 * 1024**3, user="bob")
    free = storage_ledger.gate(tmp_path, 0, 0, live=set())["free_bytes"]
    result = storage_ledger.gate(tmp_path, 2 * 1024**3, (free - 17 * 1024**3) / 1024**3, live={"100", "102", "999"})
    assert result["committed_bytes"] == 17 * 1024**3 and result["committed_jobs"] == ["100", "102"]
    assert result["committed_users"] == ["alice", "bob"]
    assert result["free_after_bytes"] == free - 19 * 1024**3 and not result["ok"]
    assert "REFUSED" in storage_ledger.format_gate(result)
    result = storage_ledger.gate(tmp_path, 2 * 1024**3, (free - 19 * 1024**3) / 1024**3, live={"100", "102"})
    assert result["ok"] and storage_ledger.format_gate(result).endswith(": ok")
    # No ledger yet: nothing committed.
    assert storage_ledger.gate(tmp_path / "elsewhere", 0, 0, live={"1"})["committed_bytes"] == 0


def test_the_command_line_gate_exits_75_when_the_batch_does_not_fit(tmp_path):
    storage_ledger.append(tmp_path, "100", "A", "amp1", 20, 10 * 1024**3, user="alice")
    env = {**os.environ, "CLEARANCE_LEDGER_LIVE": "100"}
    free = storage_ledger.gate(tmp_path, 0, 0, live=set())["free_bytes"]
    big_floor = str((free - 5 * 1024**3) / 1024**3)
    result = subprocess.run(["python3", str(HUB / "scripts" / "storage_ledger.py"), "gate", "--team", str(tmp_path),
                             "--batch-bytes", str(1024**3), "--floor-gb", big_floor], capture_output=True, text=True, env=env)
    assert result.returncode == 75 and "REFUSED" in result.stdout
    result = subprocess.run(["python3", str(HUB / "scripts" / "storage_ledger.py"), "gate", "--team", str(tmp_path),
                             "--batch-bytes", str(1024**3), "--floor-gb", "0"], capture_output=True, text=True, env=env)
    assert result.returncode == 0 and result.stdout.rstrip().endswith(": ok")
    result = subprocess.run(["python3", str(HUB / "scripts" / "storage_ledger.py"), "add", "--team", str(tmp_path), "--job", "7",
                             "--lane", "B1", "--executor", "pi05", "--runs", "10", "--bytes", "5"], capture_output=True, text=True)
    assert result.returncode == 0 and storage_ledger.read(tmp_path)[-1]["job_id"] == "7"
    result = subprocess.run(["python3", str(HUB / "scripts" / "storage_ledger.py"), "live", "--team", str(tmp_path)],
                            capture_output=True, text=True, env=env)
    assert result.returncode == 0 and result.stdout.splitlines()[-1].startswith("1 live job(s), 10.0 GB")
