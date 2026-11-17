"""CLI entry point for job-watchdog."""

import argparse
import logging
import signal
import sys

from .config import load_config
from .monitor import Monitor


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="job-watchdog",
        description="Monitor scheduled jobs via heartbeat files",
    )
    parser.add_argument(
        "config",
        help="Path to config file (.yaml or .json)",
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable debug logging",
    )
    parser.add_argument(
        "--check-once",
        action="store_true",
        help="Run one check cycle and exit (no loop)",
    )

    args = parser.parse_args(argv)

    level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
        level=level,
    )

    try:
        config = load_config(args.config)
    except (FileNotFoundError, ValueError, ImportError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1

    monitor = Monitor(config)

    if args.check_once:
        results = monitor.check_once()
        for name, status in results.items():
            print(f"  {name}: {status}")
        return 0

    def handle_signal(sig, frame):
        monitor.stop()

    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)

    monitor.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
