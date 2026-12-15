#!/usr/bin/env python3
"""5-layer ToS-safe auto-recovery watchdog loop for agy remote-control."""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from remote_watchdog_checks import (
    FLAG_FILE,
    INSTANCE,
    alert_kanboard_tos,
    evaluate_health,
    find_daemon_pid,
    inspect_cli_log,
    net_reachable,
    recycle_daemon,
)

STATE_FILE = Path("/tmp/remote_watchdog.status")
LOG_FILE = Path("/tmp/remote_watchdog.log")
TICK_SEC = 3
TICKS_PER_CHECK = 10
RESET_SEC = 300
MAX_FAILURES = 5
BACKOFFS = (15, 30, 60, 120, 120)


def log_msg(msg: str) -> None:
    line = f"[{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}] [watchdog] {msg}"
    print(line, flush=True)
    try:
        prev = LOG_FILE.read_text(errors="replace").splitlines()[-199:] if LOG_FILE.exists() else []
        LOG_FILE.write_text("\n".join(prev + [line]) + "\n")
    except OSError:
        pass


def write_status(state: str, reason: str, failures: int, pid: int | None) -> None:
    payload = {"ts": int(time.time()), "state": state, "reason": reason, "failures": failures, "pid": pid}
    try:
        STATE_FILE.write_text(json.dumps(payload) + "\n")
    except OSError:
        pass


def handle_flag_trigger(failures: int) -> bool:
    if not FLAG_FILE.exists():
        return True
    FLAG_FILE.unlink(missing_ok=True)
    log_msg("Manual /reconnect flag detected; recycling daemon...")
    status, detail = recycle_daemon(reason="telegram-/reconnect")
    if status == "tos_fatal":
        log_msg(f"FATAL ToS/Auth error on manual reconnect: {detail}")
        write_status("halted_tos", detail, failures, None)
        alert_kanboard_tos(detail)
        return False
    write_status("recovered" if status == "ok" else "failed", detail, failures, find_daemon_pid())
    log_msg(f"Manual /reconnect result: {status} ({detail})")
    return True


def run_loop() -> None:
    failures = 0
    tick = 0
    was_offline = False
    disconn_since: float | None = None
    healthy_since: float | None = None
    log_msg(f"Started 5-layer watchdog for instance '{INSTANCE}'.")
    while True:
        if not handle_flag_trigger(failures):
            return
        if tick % TICKS_PER_CHECK == 0:
            now = time.time()
            pid = find_daemon_pid()
            net_ok = net_reachable()
            log_state, log_reason = inspect_cli_log(now=now)
            disconn_since = (disconn_since or now) if log_state == "disconnected" else None
            disconn_age = (now - disconn_since) if disconn_since else 0.0
            action, reason = evaluate_health(pid, log_state, net_ok, was_offline, disconn_age)
            if action == "wait_net":
                was_offline = True
                write_status("waiting_network", reason, failures, pid)
            elif action == "healthy":
                was_offline = False
                healthy_since = healthy_since or now
                if failures > 0 and (now - healthy_since) >= RESET_SEC:
                    failures = 0
                    log_msg("Connection stable >= 5m; reset failure counter to 0.")
                write_status("healthy", log_reason, failures, pid)
            else:
                healthy_since = None
                if failures >= MAX_FAILURES:
                    log_msg(f"Circuit breaker open ({failures}/{MAX_FAILURES}); pausing 1h.")
                    write_status("circuit_open", reason, failures, pid)
                    time.sleep(3600)
                    failures = 0
                    continue
                wait_s = BACKOFFS[min(failures, len(BACKOFFS) - 1)] if failures > 0 else 0
                log_msg(f"Recovering ({reason}), attempt {failures + 1}/{MAX_FAILURES}, wait={wait_s}s")
                if wait_s:
                    time.sleep(wait_s)
                status, detail = recycle_daemon(reason=reason)
                if status == "tos_fatal":
                    log_msg(f"FATAL ToS/Auth error; halting immediately: {detail}")
                    write_status("halted_tos", detail, failures, None)
                    alert_kanboard_tos(detail)
                    return
                if status == "ok":
                    log_msg(f"Recovery succeeded: {detail}")
                    was_offline = False
                    disconn_since = None
                    write_status("recovered", detail, failures, find_daemon_pid())
                else:
                    failures += 1
                    log_msg(f"Recovery failed ({failures}/{MAX_FAILURES}): {detail}")
                    write_status("failed", detail, failures, None)
        tick += 1
        time.sleep(TICK_SEC)


if __name__ == "__main__":
    run_loop()
