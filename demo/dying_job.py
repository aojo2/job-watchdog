#!/usr/bin/env python3
"""A job that dies after 3 heartbeats, simulating a crash."""

import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from watchdog.heartbeat import write_heartbeat


def main():
    hb_dir = sys.argv[1] if len(sys.argv) > 1 else "heartbeats"
    path = str(Path(hb_dir) / "dying_job.beat")
    pid = os.getpid()
    print(f"[dying_job] Running (pid {pid})")
    for i in range(3):
        write_heartbeat(path, "dying_job")
        print(f"[dying_job] Beat {i + 1}/3")
        time.sleep(2)
    print(f"[dying_job] Crashing!")
    sys.exit(1)


if __name__ == "__main__":
    main()
