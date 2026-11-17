"""Tests for alert dispatchers."""

import logging
import pytest
from unittest.mock import patch, MagicMock
from watchdog.alerts import alert_stdout, alert_macos, alert_webhook, dispatch_alert


def test_alert_stdout(caplog):
    with caplog.at_level(logging.WARNING, logger="watchdog"):
        alert_stdout("myjob", "something broke")
    assert "myjob" in caplog.text
    assert "something broke" in caplog.text


@patch("watchdog.alerts.subprocess.run")
def test_alert_macos_darwin(mock_run):
    with patch("watchdog.alerts.sys") as mock_sys:
        mock_sys.platform = "darwin"
        result = alert_macos("test_job", "alert msg")
    assert result is True
    mock_run.assert_called_once()
    args = mock_run.call_args
    assert "osascript" in args[0][0]


@patch("watchdog.alerts.sys")
def test_alert_macos_linux(mock_sys):
    mock_sys.platform = "linux"
    assert alert_macos("test_job", "msg") is False


@patch("watchdog.alerts.urllib.request.urlopen")
def test_alert_webhook_success(mock_urlopen):
    mock_urlopen.return_value.__enter__ = lambda s: s
    mock_urlopen.return_value.__exit__ = MagicMock(return_value=False)
    result = alert_webhook("http://example.com/hook", "job1", "stale")
    assert result is True


@patch("watchdog.alerts.urllib.request.urlopen")
def test_alert_webhook_failure(mock_urlopen):
    from urllib.error import URLError
    mock_urlopen.side_effect = URLError("fail")
    result = alert_webhook("http://example.com/hook", "job1", "stale")
    assert result is False


def test_dispatch_alert_routes(caplog):
    with caplog.at_level(logging.WARNING, logger="watchdog"):
        dispatch_alert("j", "msg", stdout=True, macos=False, webhook_url=None)
    assert "j" in caplog.text
