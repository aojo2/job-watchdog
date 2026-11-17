"""Tests for config loading and validation."""

import json
import pytest
from pathlib import Path
from watchdog.config import load_config, WatchdogConfig


@pytest.fixture
def tmp_config(tmp_path):
    def _write(data, ext=".json"):
        p = tmp_path / f"config{ext}"
        with open(p, "w") as f:
            json.dump(data, f)
        return str(p)
    return _write


def test_load_json_minimal(tmp_config):
    path = tmp_config({
        "heartbeat_dir": "/tmp/hb",
        "jobs": [{"name": "foo", "command": "echo hi"}],
    })
    cfg = load_config(path)
    assert isinstance(cfg, WatchdogConfig)
    assert cfg.heartbeat_dir == "/tmp/hb"
    assert len(cfg.jobs) == 1
    assert cfg.jobs[0].name == "foo"
    assert cfg.poll_interval == 5.0


def test_load_json_full(tmp_config):
    path = tmp_config({
        "heartbeat_dir": "/tmp/hb",
        "poll_interval": 10,
        "alerts": {"stdout": False, "macos_notification": True, "webhook_url": "http://example.com"},
        "backoff": {"initial_delay": 1, "multiplier": 3, "max_delay": 30, "max_restarts": 10},
        "jobs": [
            {"name": "a", "command": "cmd_a", "max_stale_seconds": 15},
            {"name": "b", "command": "cmd_b", "heartbeat_file": "/custom/b.beat"},
        ],
    })
    cfg = load_config(path)
    assert cfg.poll_interval == 10
    assert cfg.alerts.macos_notification is True
    assert cfg.alerts.webhook_url == "http://example.com"
    assert cfg.backoff.multiplier == 3
    assert cfg.backoff.max_restarts == 10
    assert cfg.jobs[0].max_stale_seconds == 15
    assert cfg.jobs[1].heartbeat_file == "/custom/b.beat"


def test_missing_heartbeat_dir(tmp_config):
    path = tmp_config({"jobs": [{"name": "x", "command": "y"}]})
    with pytest.raises(ValueError, match="heartbeat_dir"):
        load_config(path)


def test_missing_job_name(tmp_config):
    path = tmp_config({"heartbeat_dir": "/tmp", "jobs": [{"command": "x"}]})
    with pytest.raises(ValueError, match="name"):
        load_config(path)


def test_missing_job_command(tmp_config):
    path = tmp_config({"heartbeat_dir": "/tmp", "jobs": [{"name": "x"}]})
    with pytest.raises(ValueError, match="command"):
        load_config(path)


def test_file_not_found():
    with pytest.raises(FileNotFoundError):
        load_config("/nonexistent/config.json")


def test_unsupported_format(tmp_path):
    p = tmp_path / "config.txt"
    p.write_text("{}")
    with pytest.raises(ValueError, match="Unsupported"):
        load_config(str(p))


def test_resolve_heartbeat_path_default():
    from watchdog.config import JobConfig
    j = JobConfig(name="myjob", command="x")
    assert j.resolve_heartbeat_path("/hb") == Path("/hb/myjob.beat")


def test_resolve_heartbeat_path_custom():
    from watchdog.config import JobConfig
    j = JobConfig(name="myjob", command="x", heartbeat_file="/custom/path.beat")
    assert j.resolve_heartbeat_path("/hb") == Path("/custom/path.beat")
