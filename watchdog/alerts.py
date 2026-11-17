"""Alert dispatchers: stdout, macOS notification center, webhook."""

import json
import logging
import subprocess
import sys
import urllib.request
from typing import Optional

logger = logging.getLogger("watchdog")


def alert_stdout(job_name: str, message: str, level: str = "WARN") -> None:
    logger.warning("[%s] %s — %s", level, job_name, message)


def alert_macos(job_name: str, message: str) -> bool:
    if sys.platform != "darwin":
        return False
    try:
        script = (
            f'display notification "{message}" '
            f'with title "job-watchdog" subtitle "{job_name}"'
        )
        subprocess.run(
            ["osascript", "-e", script],
            capture_output=True,
            timeout=5,
        )
        return True
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
        return False


def alert_webhook(url: str, job_name: str, message: str) -> bool:
    payload = json.dumps({
        "source": "job-watchdog",
        "job": job_name,
        "message": message,
    }).encode()
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10):
            return True
    except (urllib.error.URLError, OSError):
        logger.error("Webhook delivery failed for %s", job_name)
        return False


def dispatch_alert(
    job_name: str,
    message: str,
    *,
    stdout: bool = True,
    macos: bool = False,
    webhook_url: Optional[str] = None,
) -> None:
    if stdout:
        alert_stdout(job_name, message)
    if macos:
        alert_macos(job_name, message)
    if webhook_url:
        alert_webhook(webhook_url, job_name, message)
