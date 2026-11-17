# job-watchdog

A lightweight Python service that monitors scheduled jobs through heartbeat files, alerts when a job goes stale, and auto-restarts it with exponential backoff.

Built for systems where background jobs (cron tasks, data pipelines, queue workers) must stay alive without manual babysitting.

## What it does

Each monitored job writes a small JSON heartbeat file on a regular interval. The watchdog polls those files and:

1. **Detects stale jobs** — if a heartbeat file hasn't been updated within the configured threshold, the job is flagged.
2. **Alerts** — logs to stdout, optionally sends a macOS notification or fires a webhook.
3. **Auto-restarts** — re-launches the job's command with exponential backoff (configurable initial delay, multiplier, max delay) and a hard restart cap so it doesn't loop forever on a broken job.
4. **Resets on recovery** — when a restarted job starts beating again, its restart counter resets to zero.

## Tech stack

- **Python 3.9+**, no heavy dependencies (only PyYAML for config)
- Heartbeat files are atomic JSON writes (write to `.tmp`, then `os.replace`)
- Config in YAML or JSON
- 37 unit tests (pytest)

## Project structure

```
job-watchdog/
├── watchdog/
│   ├── config.py       # YAML/JSON config loader + validation
│   ├── heartbeat.py    # Atomic heartbeat file read/write
│   ├── alerts.py       # stdout, macOS notification, webhook
│   ├── restart.py      # Exponential backoff restart manager
│   ├── monitor.py      # Core polling loop
│   └── cli.py          # CLI entry point
├── demo/
│   ├── run_demo.py     # Launches 3 fake jobs + the watchdog
│   ├── demo_config.yaml
│   ├── healthy_job.py  # Beats forever (stays green)
│   ├── dying_job.py    # Beats 3 times then crashes
│   └── hanging_job.py  # Beats twice then deadlocks
├── tests/              # 37 pytest tests
├── requirements.txt
└── setup.py
```

## Setup

```bash
git clone https://github.com/aojo2/job-watchdog.git
cd job-watchdog
pip install -r requirements.txt
```

## Configuration

Create a YAML or JSON config file:

```yaml
heartbeat_dir: /var/run/heartbeats
poll_interval: 5          # seconds between checks

alerts:
  stdout: true
  macos_notification: false
  webhook_url: null       # optional: https://hooks.slack.com/...

backoff:
  initial_delay: 2        # seconds before first retry
  multiplier: 2           # each retry waits 2x longer
  max_delay: 60           # cap the backoff at 60s
  max_restarts: 5         # give up after 5 attempts

jobs:
  - name: data_pipeline
    command: "python3 /opt/jobs/pipeline.py"
    max_stale_seconds: 30

  - name: queue_worker
    command: "/usr/local/bin/worker --config /etc/worker.yaml"
    max_stale_seconds: 15
```

Each job writes its heartbeat to `{heartbeat_dir}/{name}.beat` by default, or to a custom path via `heartbeat_file`.

## Usage

**Run the watchdog:**
```bash
python3 -m watchdog.cli config.yaml
```

**Single check (no loop):**
```bash
python3 -m watchdog.cli config.yaml --check-once
```

**Verbose logging:**
```bash
python3 -m watchdog.cli config.yaml -v
```

**Writing heartbeats from your own jobs:**
```python
from watchdog.heartbeat import write_heartbeat

# Call this periodically in your job's main loop
write_heartbeat("/var/run/heartbeats/my_job.beat", "my_job")
```

## Run the demo

The demo launches 3 fake jobs with different failure modes and lets you watch the watchdog detect and handle each one:

```bash
python3 demo/run_demo.py
```

Press `Ctrl+C` to stop.

### Sample output

```
============================================================
  job-watchdog demo
  3 jobs: healthy (stays up), dying (crashes), hanging (freezes)
  Watchdog polls every 3s, restarts up to 3 times with backoff
  Press Ctrl+C to stop
============================================================

Started 3 demo jobs (pids: [41200, 41201, 41202])
Starting watchdog...

[healthy_job] Running (pid 41200)
[dying_job] Running (pid 41201)
[dying_job] Beat 1/3
[hanging_job] Running (pid 41202)
[hanging_job] Beat 1/2
[dying_job] Beat 2/3
[hanging_job] Beat 2/2
[hanging_job] Entering deadlock (no more heartbeats)...
[dying_job] Beat 3/3
[dying_job] Crashing!

14:32:09 [WARNING] [WARN] dying_job — Heartbeat stale: last beat 9.1s ago (threshold 8s)
14:32:09 [INFO] dying_job: restart attempt 1/3 (next backoff 4.0s)
14:32:09 [WARNING] [WARN] dying_job — Restarted (pid 41210, attempt 1/3)
14:32:09 [WARNING] [WARN] hanging_job — Heartbeat stale: last beat 8.3s ago (threshold 8s)
14:32:09 [INFO] hanging_job: restart attempt 1/3 (next backoff 4.0s)
14:32:09 [WARNING] [WARN] hanging_job — Restarted (pid 41211, attempt 1/3)
[dying_job] Running (pid 41210)
[dying_job] Beat 1/3
[hanging_job] Running (pid 41211)
[hanging_job] Beat 1/2

14:32:12 [DEBUG] healthy_job: healthy (age 1.8s)
14:32:12 [DEBUG] dying_job: healthy (age 2.1s)
14:32:12 [DEBUG] hanging_job: healthy (age 1.9s)

[dying_job] Beat 2/3
[hanging_job] Beat 2/2
[hanging_job] Entering deadlock (no more heartbeats)...
[dying_job] Beat 3/3
[dying_job] Crashing!

14:32:21 [WARNING] [WARN] dying_job — Heartbeat stale: last beat 9.0s ago (threshold 8s)
14:32:21 [INFO] dying_job: restart attempt 1/3 (next backoff 4.0s)
14:32:21 [WARNING] [WARN] dying_job — Restarted (pid 41220, attempt 1/3)
14:32:21 [WARNING] [WARN] hanging_job — Heartbeat stale: last beat 8.5s ago (threshold 8s)
14:32:21 [INFO] hanging_job: restart attempt 1/3 (next backoff 4.0s)
14:32:21 [WARNING] [WARN] hanging_job — Restarted (pid 41221, attempt 1/3)

...  (cycle repeats — restart counter resets each time the job recovers)
...  (if a job never recovers, restarts exhaust after 3 attempts)

14:32:45 [ERROR] dying_job: restart cap reached (3/3) — giving up
14:32:45 [WARNING] [WARN] dying_job — Restart cap reached — manual intervention needed
```

**What you see:**
- `healthy_job` stays green the entire time (heartbeat refreshed every 2s)
- `dying_job` crashes after 3 beats, gets restarted, crashes again — eventually hits the restart cap
- `hanging_job` stops updating its heartbeat (simulating a deadlock), gets restarted, hangs again — same pattern

## Run the tests

```bash
python3 -m pytest tests/ -v
```

```
tests/test_alerts.py::test_alert_stdout PASSED
tests/test_alerts.py::test_alert_macos_darwin PASSED
tests/test_alerts.py::test_alert_macos_linux PASSED
tests/test_alerts.py::test_alert_webhook_success PASSED
tests/test_alerts.py::test_alert_webhook_failure PASSED
tests/test_alerts.py::test_dispatch_alert_routes PASSED
tests/test_config.py::test_load_json_minimal PASSED
tests/test_config.py::test_load_json_full PASSED
tests/test_config.py::test_missing_heartbeat_dir PASSED
tests/test_config.py::test_missing_job_name PASSED
tests/test_config.py::test_missing_job_command PASSED
tests/test_config.py::test_file_not_found PASSED
tests/test_config.py::test_unsupported_format PASSED
tests/test_config.py::test_resolve_heartbeat_path_default PASSED
tests/test_config.py::test_resolve_heartbeat_path_custom PASSED
tests/test_heartbeat.py::test_write_and_read PASSED
tests/test_heartbeat.py::test_read_missing PASSED
tests/test_heartbeat.py::test_read_corrupt PASSED
tests/test_heartbeat.py::test_read_incomplete_json PASSED
tests/test_heartbeat.py::test_staleness PASSED
tests/test_heartbeat.py::test_write_creates_parent_dirs PASSED
tests/test_heartbeat.py::test_atomic_write PASSED
tests/test_monitor.py::test_healthy_jobs PASSED
tests/test_monitor.py::test_missing_heartbeat PASSED
tests/test_monitor.py::test_stale_heartbeat PASSED
tests/test_monitor.py::test_event_callback PASSED
tests/test_monitor.py::test_reset_on_healthy PASSED
tests/test_monitor.py::test_stop PASSED
tests/test_restart.py::test_initial_state PASSED
tests/test_restart.py::test_should_restart_first_time PASSED
tests/test_restart.py::test_restart_increments PASSED
tests/test_restart.py::test_cap_reached PASSED
tests/test_restart.py::test_exponential_backoff PASSED
tests/test_restart.py::test_max_delay_cap PASSED
tests/test_restart.py::test_reset PASSED
tests/test_restart.py::test_summary PASSED
tests/test_restart.py::test_restart_os_error PASSED

37 passed in 0.07s
```

## Design decisions

- **Heartbeat files over TCP/HTTP health checks** — simpler to deploy, no port conflicts, works across languages. Any job that can write a file can be monitored.
- **Atomic writes** — heartbeat files are written to a `.tmp` path first and then atomically renamed with `os.replace()`, preventing the watchdog from reading a half-written file.
- **Exponential backoff with a cap** — prevents restart storms. If a job is fundamentally broken, it stops retrying after `max_restarts` attempts and flags for manual intervention.
- **Reset on recovery** — if a restarted job starts beating again, the backoff counter resets. A transient failure doesn't permanently penalize the job.
- **No daemon mode** — runs in the foreground so it can be managed by systemd, launchd, or any process supervisor. Logs go to stdout/stderr.

## Challenges and lessons

The trickiest part was handling the race between heartbeat staleness detection and restart timing. If the poll interval is shorter than the backoff delay, the monitor sees the same stale heartbeat multiple times before the restart actually fires. The solution was tracking `last_attempt` time in the restart state and only allowing a new restart when the backoff window has elapsed — the monitor keeps alerting (so you know the job is still down) but doesn't pile up restart attempts.

## License

MIT
