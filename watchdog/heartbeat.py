"""Read and write heartbeat files for job health tracking."""

import json
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass
class Heartbeat:
    job_name: str
    pid: int
    timestamp: float
    status: str = "running"

    @property
    def age(self) -> float:
        return time.time() - self.timestamp

    def is_stale(self, max_age: float) -> bool:
        return self.age > max_age


def write_heartbeat(path: str, job_name: str, pid: Optional[int] = None) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "job_name": job_name,
        "pid": pid or os.getpid(),
        "timestamp": time.time(),
        "status": "running",
    }
    tmp = str(p) + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f)
    os.replace(tmp, str(p))


def read_heartbeat(path: str) -> Optional[Heartbeat]:
    p = Path(path)
    if not p.exists():
        return None
    try:
        with open(p) as f:
            data = json.load(f)
        return Heartbeat(
            job_name=data["job_name"],
            pid=data["pid"],
            timestamp=data["timestamp"],
            status=data.get("status", "unknown"),
        )
    except (json.JSONDecodeError, KeyError, OSError):
        return None
