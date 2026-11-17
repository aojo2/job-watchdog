"""Core monitoring loop: poll heartbeats, alert on stale, trigger restarts."""

import logging
import time
from typing import Callable, Optional

from .alerts import dispatch_alert
from .config import WatchdogConfig
from .heartbeat import read_heartbeat
from .restart import RestartManager

logger = logging.getLogger("watchdog")


class Monitor:
    def __init__(self, config: WatchdogConfig):
        self.config = config
        self.restart_mgr = RestartManager(
            initial_delay=config.backoff.initial_delay,
            multiplier=config.backoff.multiplier,
            max_delay=config.backoff.max_delay,
            max_restarts=config.backoff.max_restarts,
        )
        self._running = True
        self._on_event: Optional[Callable] = None

    def set_event_callback(self, cb: Callable) -> None:
        self._on_event = cb

    def _emit(self, event_type: str, job_name: str, **kwargs) -> None:
        if self._on_event:
            self._on_event(event_type, job_name, **kwargs)

    def check_once(self) -> dict:
        results = {}
        for job in self.config.jobs:
            hb_path = str(job.resolve_heartbeat_path(self.config.heartbeat_dir))
            hb = read_heartbeat(hb_path)

            if hb is None:
                status = "missing"
                msg = f"No heartbeat file found at {hb_path}"
                self._alert(job.name, msg)
                self._emit("missing", job.name, path=hb_path)
            elif hb.is_stale(job.max_stale_seconds):
                status = "stale"
                msg = (
                    f"Heartbeat stale: last beat {hb.age:.1f}s ago "
                    f"(threshold {job.max_stale_seconds}s)"
                )
                self._alert(job.name, msg)
                self._emit("stale", job.name, age=hb.age)
                self._try_restart(job.name, job.command)
            else:
                status = "healthy"
                logger.debug(
                    "%s: healthy (age %.1fs)", job.name, hb.age
                )
                self.restart_mgr.reset(job.name)
                self._emit("healthy", job.name, age=hb.age)

            results[job.name] = status
        return results

    def _alert(self, job_name: str, message: str) -> None:
        dispatch_alert(
            job_name,
            message,
            stdout=self.config.alerts.stdout,
            macos=self.config.alerts.macos_notification,
            webhook_url=self.config.alerts.webhook_url,
        )

    def _try_restart(self, job_name: str, command: str) -> None:
        if self.restart_mgr.should_restart(job_name):
            proc = self.restart_mgr.restart(job_name, command)
            if proc:
                self._alert(
                    job_name,
                    f"Restarted (pid {proc.pid}, "
                    f"attempt {self.restart_mgr.get_state(job_name).attempts}/"
                    f"{self.restart_mgr.max_restarts})",
                )
                self._emit("restarted", job_name, pid=proc.pid)
        elif self.restart_mgr.get_state(job_name).exhausted:
            self._alert(job_name, "Restart cap reached — manual intervention needed")
            self._emit("exhausted", job_name)

    def run(self) -> None:
        logger.info(
            "Watchdog started — monitoring %d job(s), polling every %.1fs",
            len(self.config.jobs),
            self.config.poll_interval,
        )
        while self._running:
            self.check_once()
            time.sleep(self.config.poll_interval)

    def stop(self) -> None:
        self._running = False
