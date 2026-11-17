#!/usr/bin/env python3
"""Launch the 3 demo jobs and start the watchdog to monitor them.

Run from the project root:
    python3 demo/run_demo.py

Watch the terminal to see:
  - healthy_job stays green
  - dying_job crashes and gets restarted (up to 3 times)
  - hanging_job freezes and gets restarted (up to 3 times)

Press Ctrl+C to stop everything.
"""

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

HB_DIR = ROOT / "heartbeats"
DEMO_DIR = ROOT / "demo"


def main():
    HB_DIR.mkdir(exist_ok=True)

    # Clean stale heartbeat files from previous runs
    for f in HB_DIR.glob("*.beat"):
        f.unlink()

    print("=" * 60)
    print("  job-watchdog demo")
    print("  3 jobs: healthy (stays up), dying (crashes), hanging (freezes)")
    print("  Watchdog polls every 3s, restarts up to 3 times with backoff")
    print("  Press Ctrl+C to stop")
    print("=" * 60)
    print()

    jobs = [
        subprocess.Popen(
            [sys.executable, str(DEMO_DIR / "healthy_job.py"), str(HB_DIR)],
            cwd=str(ROOT),
        ),
        subprocess.Popen(
            [sys.executable, str(DEMO_DIR / "dying_job.py"), str(HB_DIR)],
            cwd=str(ROOT),
        ),
        subprocess.Popen(
            [sys.executable, str(DEMO_DIR / "hanging_job.py"), str(HB_DIR)],
            cwd=str(ROOT),
        ),
    ]

    print(f"Started 3 demo jobs (pids: {[p.pid for p in jobs]})")
    print("Starting watchdog...\n")

    # Give jobs a moment to write their first heartbeats
    time.sleep(1)

    from watchdog.config import load_config
    from watchdog.monitor import Monitor

    config = load_config(str(DEMO_DIR / "demo_config.yaml"))
    # Point heartbeat_dir to the absolute path
    config.heartbeat_dir = str(HB_DIR)
    for job_cfg in config.jobs:
        job_cfg.command = f"{sys.executable} {DEMO_DIR / (job_cfg.name + '.py')} {HB_DIR}"

    monitor = Monitor(config)

    def cleanup(sig, frame):
        print("\n\nShutting down...")
        monitor.stop()
        for p in jobs:
            try:
                p.terminate()
            except OSError:
                pass
        # Also terminate any watchdog-restarted processes
        for name, state in monitor.restart_mgr._states.items():
            if state.process:
                try:
                    state.process.terminate()
                except OSError:
                    pass
        sys.exit(0)

    signal.signal(signal.SIGINT, cleanup)
    signal.signal(signal.SIGTERM, cleanup)

    monitor.run()


if __name__ == "__main__":
    main()
