"""Tests for heartbeat read/write."""

import json
import time
import pytest
from watchdog.heartbeat import write_heartbeat, read_heartbeat, Heartbeat


def test_write_and_read(tmp_path):
    path = str(tmp_path / "test.beat")
    write_heartbeat(path, "myjob", pid=1234)
    hb = read_heartbeat(path)
    assert hb is not None
    assert hb.job_name == "myjob"
    assert hb.pid == 1234
    assert hb.status == "running"
    assert hb.age < 2.0


def test_read_missing():
    hb = read_heartbeat("/nonexistent/file.beat")
    assert hb is None


def test_read_corrupt(tmp_path):
    path = tmp_path / "bad.beat"
    path.write_text("not json at all")
    hb = read_heartbeat(str(path))
    assert hb is None


def test_read_incomplete_json(tmp_path):
    path = tmp_path / "incomplete.beat"
    path.write_text(json.dumps({"job_name": "x"}))
    hb = read_heartbeat(str(path))
    assert hb is None


def test_staleness():
    old = Heartbeat(job_name="old", pid=1, timestamp=time.time() - 100)
    assert old.is_stale(30) is True
    assert old.age > 99

    fresh = Heartbeat(job_name="fresh", pid=2, timestamp=time.time())
    assert fresh.is_stale(30) is False


def test_write_creates_parent_dirs(tmp_path):
    path = str(tmp_path / "deep" / "nested" / "dir" / "job.beat")
    write_heartbeat(path, "nested_job")
    hb = read_heartbeat(path)
    assert hb is not None
    assert hb.job_name == "nested_job"


def test_atomic_write(tmp_path):
    path = str(tmp_path / "atomic.beat")
    write_heartbeat(path, "first", pid=100)
    write_heartbeat(path, "second", pid=200)
    hb = read_heartbeat(path)
    assert hb.job_name == "second"
    assert hb.pid == 200
