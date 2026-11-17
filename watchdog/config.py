"""Load and validate watchdog configuration from JSON or YAML."""

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


@dataclass
class AlertConfig:
    stdout: bool = True
    macos_notification: bool = False
    webhook_url: Optional[str] = None


@dataclass
class BackoffConfig:
    initial_delay: float = 2.0
    multiplier: float = 2.0
    max_delay: float = 60.0
    max_restarts: int = 5


@dataclass
class JobConfig:
    name: str
    command: str
    max_stale_seconds: float = 30.0
    heartbeat_file: Optional[str] = None

    def resolve_heartbeat_path(self, heartbeat_dir: str) -> Path:
        if self.heartbeat_file:
            return Path(self.heartbeat_file)
        return Path(heartbeat_dir) / f"{self.name}.beat"


@dataclass
class WatchdogConfig:
    heartbeat_dir: str
    poll_interval: float = 5.0
    jobs: list = field(default_factory=list)
    alerts: AlertConfig = field(default_factory=AlertConfig)
    backoff: BackoffConfig = field(default_factory=BackoffConfig)


def _try_yaml(path: Path) -> dict:
    try:
        import yaml
    except ImportError:
        raise ImportError(
            "PyYAML is required for YAML config files: pip install pyyaml"
        )
    with open(path) as f:
        return yaml.safe_load(f)


def load_config(path: str) -> WatchdogConfig:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Config not found: {path}")

    ext = p.suffix.lower()
    if ext in (".yaml", ".yml"):
        raw = _try_yaml(p)
    elif ext == ".json":
        with open(p) as f:
            raw = json.load(f)
    else:
        raise ValueError(f"Unsupported config format: {ext} (use .json or .yaml)")

    if not isinstance(raw, dict):
        raise ValueError("Config must be a JSON/YAML object at the top level")

    hb_dir = raw.get("heartbeat_dir")
    if not hb_dir:
        raise ValueError("Config must specify heartbeat_dir")

    alerts_raw = raw.get("alerts", {})
    alerts = AlertConfig(
        stdout=alerts_raw.get("stdout", True),
        macos_notification=alerts_raw.get("macos_notification", False),
        webhook_url=alerts_raw.get("webhook_url"),
    )

    backoff_raw = raw.get("backoff", {})
    backoff = BackoffConfig(
        initial_delay=backoff_raw.get("initial_delay", 2.0),
        multiplier=backoff_raw.get("multiplier", 2.0),
        max_delay=backoff_raw.get("max_delay", 60.0),
        max_restarts=backoff_raw.get("max_restarts", 5),
    )

    jobs = []
    for j in raw.get("jobs", []):
        if not j.get("name") or not j.get("command"):
            raise ValueError("Each job must have 'name' and 'command'")
        jobs.append(
            JobConfig(
                name=j["name"],
                command=j["command"],
                max_stale_seconds=j.get("max_stale_seconds", 30.0),
                heartbeat_file=j.get("heartbeat_file"),
            )
        )

    return WatchdogConfig(
        heartbeat_dir=os.path.expanduser(hb_dir),
        poll_interval=raw.get("poll_interval", 5.0),
        jobs=jobs,
        alerts=alerts,
        backoff=backoff,
    )
