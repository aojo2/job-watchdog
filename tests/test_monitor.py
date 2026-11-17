"""Tests for the monitor loop."""

import json
import time
import pytest
from unittest.mock import patch
from watchdog.config import WatchdogConfig, JobConfig, AlertConfig, BackoffConfig
from watchdog.heartbeat import write_heartbeat
from watchdog.monitor import Monitor


@pytest.fixture
def cfg(tmp_path):
    hb_dir = str(tmp_path / "heartbeats")
    (tmp_path / "heartbeats").mkdir()
    return WatchdogConfig(
        heartbeat_dir=hb_dir,
        poll_interval=1,
        jobs=[
            JobConfig(name="job_a", command="echo a", max_stale_seconds=5),
            JobConfig(name="job_b", command="echo b", max_stale_seconds=5),
        ],
        alerts=AlertConfig(stdout=True, macos_notification=False),
        backoff=BackoffConfig(max_restarts=2, initial_delay=0.01),
    )


def test_healthy_jobs(cfg):
    for job in cfg.jobs:
        path = str(job.resolve_heartbeat_path(cfg.heartbeat_dir))
        write_heartbeat(path, job.name)

    mon = Monitor(cfg)
    results = mon.check_once()
    assert results["job_a"] == "healthy"
    assert results["job_b"] == "healthy"


def test_missing_heartbeat(cfg):
    mon = Monitor(cfg)
    results = mon.check_once()
    assert results["job_a"] == "missing"


def test_stale_heartbeat(cfg):
    for job in cfg.jobs:
        path = str(job.resolve_heartbeat_path(cfg.heartbeat_dir))
        data = {
            "job_name": job.name,
            "pid": 1,
            "timestamp": time.time() - 100,
            "status": "running",
        }
        import pathlib
        pathlib.Path(path).write_text(json.dumps(data))

    mon = Monitor(cfg)
    with patch("watchdog.restart.subprocess.Popen") as mock_popen:
        from unittest.mock import MagicMock
        mock_popen.return_value = MagicMock(pid=999)
        results = mon.check_once()

    assert results["job_a"] == "stale"
    assert results["job_b"] == "stale"


def test_event_callback(cfg):
    for job in cfg.jobs:
        path = str(job.resolve_heartbeat_path(cfg.heartbeat_dir))
        write_heartbeat(path, job.name)

    events = []
    mon = Monitor(cfg)
    mon.set_event_callback(lambda *args, **kw: events.append((args, kw)))
    mon.check_once()

    assert len(events) == 2
    assert all(e[0][0] == "healthy" for e in events)


def test_reset_on_healthy(cfg):
    path_a = str(cfg.jobs[0].resolve_heartbeat_path(cfg.heartbeat_dir))
    stale = {"job_name": "job_a", "pid": 1, "timestamp": time.time() - 100, "status": "running"}
    import pathlib
    pathlib.Path(path_a).write_text(json.dumps(stale))

    mon = Monitor(cfg)
    with patch("watchdog.restart.subprocess.Popen") as mock_popen:
        from unittest.mock import MagicMock
        mock_popen.return_value = MagicMock(pid=999)
        mon.check_once()

    assert mon.restart_mgr.get_state("job_a").attempts == 1

    write_heartbeat(path_a, "job_a")
    mon.check_once()
    assert mon.restart_mgr.get_state("job_a").attempts == 0


def test_stop():
    cfg_min = WatchdogConfig(heartbeat_dir="/tmp", poll_interval=0.01)
    mon = Monitor(cfg_min)
    mon.stop()
    assert mon._running is False
