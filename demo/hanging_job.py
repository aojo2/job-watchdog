#!/usr/bin/env python3
"""A job that hangs: writes 2 heartbeats, then enters an infinite sleep
without updating its heartbeat file — simulating a deadlock or stuck I/O."""

import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from watchdog.heartbeat import write_heartbeat


def main():
    hb_dir = sys.argv[1] if len(sys.argv) > 1 else "heartbeats"
    path = str(Path(hb_dir) / "hanging_job.beat")
    pid = os.getpid()
    print(f"[hanging_job] Running (pid {pid})")
    for i in range(2):
        write_heartbeat(path, "hanging_job")
        print(f"[hanging_job] Beat {i + 1}/2")
        time.sleep(2)
    print(f"[hanging_job] Entering deadlock (no more heartbeats)...")
    while True:
        time.sleep(3600)


if __name__ == "__main__":
    main()
