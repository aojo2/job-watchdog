"""Restart stale jobs with exponential backoff and a restart cap."""

import logging
import subprocess
import time
from dataclasses import dataclass, field
from typing import Dict, Optional

logger = logging.getLogger("watchdog")


@dataclass
class RestartState:
    attempts: int = 0
    last_attempt: float = 0.0
    next_delay: float = 0.0
    process: Optional[subprocess.Popen] = None
    exhausted: bool = False


class RestartManager:
    def __init__(
        self,
        initial_delay: float = 2.0,
        multiplier: float = 2.0,
        max_delay: float = 60.0,
        max_restarts: int = 5,
    ):
        self.initial_delay = initial_delay
        self.multiplier = multiplier
        self.max_delay = max_delay
        self.max_restarts = max_restarts
        self._states: Dict[str, RestartState] = {}

    def get_state(self, job_name: str) -> RestartState:
        if job_name not in self._states:
            self._states[job_name] = RestartState(next_delay=self.initial_delay)
        return self._states[job_name]

    def should_restart(self, job_name: str) -> bool:
        state = self.get_state(job_name)
        if state.exhausted:
            return False
        if state.attempts >= self.max_restarts:
            state.exhausted = True
            logger.error(
                "%s: restart cap reached (%d/%d) — giving up",
                job_name,
                state.attempts,
                self.max_restarts,
            )
            return False
        now = time.time()
        if state.last_attempt and (now - state.last_attempt) < state.next_delay:
            return False
        return True

    def restart(self, job_name: str, command: str) -> Optional[subprocess.Popen]:
        state = self.get_state(job_name)
        state.attempts += 1
        state.last_attempt = time.time()

        delay = state.next_delay
        state.next_delay = min(delay * self.multiplier, self.max_delay)

        logger.info(
            "%s: restart attempt %d/%d (next backoff %.1fs)",
            job_name,
            state.attempts,
            self.max_restarts,
            state.next_delay,
        )

        try:
            proc = subprocess.Popen(
                command,
                shell=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            state.process = proc
            return proc
        except OSError as e:
            logger.error("%s: failed to start — %s", job_name, e)
            return None

    def reset(self, job_name: str) -> None:
        self._states[job_name] = RestartState(next_delay=self.initial_delay)

    def summary(self) -> Dict[str, dict]:
        return {
            name: {
                "attempts": s.attempts,
                "exhausted": s.exhausted,
                "pid": s.process.pid if s.process else None,
            }
            for name, s in self._states.items()
        }
