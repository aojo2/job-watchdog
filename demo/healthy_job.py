#!/usr/bin/env python3
"""A job that stays healthy: writes a heartbeat every 2 seconds forever."""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from watchdog.heartbeat import write_heartbeat


def main():
    hb_dir = sys.argv[1] if len(sys.argv) > 1 else "heartbeats"
    path = str(Path(hb_dir) / "healthy_job.beat")
    print(f"[healthy_job] Running (pid {__import__('os').getpid()})")
    while True:
        write_heartbeat(path, "healthy_job")
        time.sleep(2)


if __name__ == "__main__":
    main()
