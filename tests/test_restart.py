"""Tests for the restart manager."""

import pytest
from unittest.mock import patch, MagicMock
from watchdog.restart import RestartManager


def test_initial_state():
    mgr = RestartManager(max_restarts=3)
    state = mgr.get_state("job_a")
    assert state.attempts == 0
    assert state.exhausted is False


def test_should_restart_first_time():
    mgr = RestartManager(max_restarts=3)
    assert mgr.should_restart("job_a") is True


def test_restart_increments():
    mgr = RestartManager(max_restarts=5, initial_delay=0.01)
    with patch("watchdog.restart.subprocess.Popen") as mock_popen:
        mock_proc = MagicMock()
        mock_proc.pid = 9999
        mock_popen.return_value = mock_proc
        proc = mgr.restart("job_a", "echo hi")

    assert proc.pid == 9999
    state = mgr.get_state("job_a")
    assert state.attempts == 1


def test_cap_reached():
    mgr = RestartManager(max_restarts=2, initial_delay=0.001)
    with patch("watchdog.restart.subprocess.Popen") as mock_popen:
        mock_popen.return_value = MagicMock(pid=1)
        mgr.restart("j", "cmd")
        mgr.restart("j", "cmd")

    assert mgr.should_restart("j") is False
    assert mgr.get_state("j").exhausted is True


def test_exponential_backoff():
    mgr = RestartManager(initial_delay=1.0, multiplier=2.0, max_delay=10.0, max_restarts=10)
    with patch("watchdog.restart.subprocess.Popen") as mock_popen:
        mock_popen.return_value = MagicMock(pid=1)
        mgr.restart("j", "cmd")
    state = mgr.get_state("j")
    assert state.next_delay == 2.0  # 1.0 * 2.0

    with patch("watchdog.restart.subprocess.Popen") as mock_popen:
        mock_popen.return_value = MagicMock(pid=2)
        mgr.restart("j", "cmd")
    assert state.next_delay == 4.0  # 2.0 * 2.0


def test_max_delay_cap():
    mgr = RestartManager(initial_delay=8.0, multiplier=2.0, max_delay=10.0, max_restarts=10)
    with patch("watchdog.restart.subprocess.Popen") as mock_popen:
        mock_popen.return_value = MagicMock(pid=1)
        mgr.restart("j", "cmd")
    state = mgr.get_state("j")
    assert state.next_delay == 10.0  # min(16, 10)


def test_reset():
    mgr = RestartManager(max_restarts=5, initial_delay=0.001)
    with patch("watchdog.restart.subprocess.Popen") as mock_popen:
        mock_popen.return_value = MagicMock(pid=1)
        mgr.restart("j", "cmd")
    assert mgr.get_state("j").attempts == 1
    mgr.reset("j")
    assert mgr.get_state("j").attempts == 0


def test_summary():
    mgr = RestartManager(max_restarts=3, initial_delay=0.001)
    with patch("watchdog.restart.subprocess.Popen") as mock_popen:
        mock_popen.return_value = MagicMock(pid=42)
        mgr.restart("x", "cmd")
    s = mgr.summary()
    assert s["x"]["attempts"] == 1
    assert s["x"]["pid"] == 42
    assert s["x"]["exhausted"] is False


def test_restart_os_error():
    mgr = RestartManager(max_restarts=3, initial_delay=0.001)
    with patch("watchdog.restart.subprocess.Popen", side_effect=OSError("fail")):
        result = mgr.restart("bad", "nonexistent_cmd")
    assert result is None
    assert mgr.get_state("bad").attempts == 1
