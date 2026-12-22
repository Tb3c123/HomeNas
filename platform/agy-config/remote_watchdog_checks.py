"""Health inspection and daemon recovery helpers for remote_watchdog."""
import os
import re
import socket
import subprocess
import time
from pathlib import Path

INSTANCE = os.environ.get("AGY_REMOTE_NAME", "home-nas")
PID_FILE = Path("/root/.gemini/antigravity-cli/antigravity-cli-daemon.pid")
CLI_LOG = Path("/root/.gemini/antigravity-cli/cli.log")
STATE_DIR = Path("/mnt/disk1/Workspace/HomeNas/.state")
FLAG_FILE = STATE_DIR / "reconnect_remote.flag"
TG_STATUS_FILE = STATE_DIR / "remote_status.txt"
GRACE_SEC = 60
FREEZE_SEC = 600
TOS_RE = re.compile(
    r"429|rate.?limit|quota|unauth|401|403|not authenticated|please login|token.*expired",
    re.IGNORECASE,
)
CONN_ALIVE_RE = re.compile(
    r"Connection status: Connected|streamGenerateContent|SEND_USER_CASCADE_MESSAGE_LATENCY"
)
DISCONN_RE = re.compile(
    r"remote_control_v2\.go:.*(Connection ended|WebChannel error callback|Connection status: Failed)"
)


def find_daemon_pid() -> int | None:
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            cmd = (entry / "cmdline").read_bytes().replace(b"\x00", b" ").decode("utf-8", "replace")
            if "agy remote-control serve" in cmd:
                return int(entry.name)
        except OSError:
            continue
    return None


def net_reachable(host: str = "jetski-webchannel.googleapis.com", port: int = 443, timeout: float = 5.0) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def inspect_cli_log(log_path: Path = CLI_LOG, now: float | None = None) -> tuple[str, str]:
    now = time.time() if now is None else now
    if not log_path.exists():
        return ("healthy", "no_log_yet")
    try:
        st = log_path.stat()
        age = now - st.st_mtime
        if age > FREEZE_SEC:
            return ("frozen", f"cli.log silent {int(age)}s")
        with log_path.open("rb") as fh:
            fh.seek(max(0, st.st_size - 16384))
            lines = fh.read().decode("utf-8", "replace").splitlines()
    except OSError as exc:
        return ("healthy", f"log_read_skip:{exc}")
    last_conn = last_err = -1
    for i, line in enumerate(lines):
        if CONN_ALIVE_RE.search(line):
            last_conn = i
        elif DISCONN_RE.search(line):
            last_err = i
    if last_err > last_conn:
        return ("disconnected", "webchannel_stuck")
    return ("healthy", "ok")


def evaluate_health(
    pid: int | None, log_state: str, net_ok: bool, was_offline: bool, disconn_age: float
) -> tuple[str, str]:
    if not net_ok:
        return ("wait_net", "internet_unreachable")
    if pid is None:
        return ("recover", "process_missing")
    # Do not kill a live agy PID on WebChannel drops: agy remote_control_v2.go
    # reconnects in-place while preserving in-memory timers and subagents.
    return ("healthy", "ok")


def update_tg_status(status: str, reason: str, detail: str) -> None:
    try:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        ts = time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime())
        label = "ONLINE" if status == "ok" else f"FAILED ({status})"
        TG_STATUS_FILE.write_text(
            f"[{ts}] {label} ({reason}) name={INSTANCE} {detail} https://antigravity.google.com\n",
            encoding="utf-8",
        )
    except OSError:
        pass


def recycle_daemon(instance: str = INSTANCE, reason: str = "auto") -> tuple[str, str]:
    subprocess.run(["agy", "remote-control", "stop"], capture_output=True, text=True, timeout=15, check=False)
    if PID_FILE.exists() and find_daemon_pid() is None:
        PID_FILE.unlink(missing_ok=True)
    res = subprocess.run(
        ["agy", "remote-control", "start", "--name", instance],
        capture_output=True, text=True, timeout=30, check=False,
    )
    out = f"{res.stdout}\n{res.stderr}".strip()
    if TOS_RE.search(out):
        update_tg_status("tos_fatal", reason, out[:120])
        return ("tos_fatal", out[:200])
    for _ in range(8):
        pid = find_daemon_pid()
        if pid is not None:
            detail = f"started pid={pid}"
            update_tg_status("ok", reason, detail)
            return ("ok", detail)
        time.sleep(1)
    detail = out[:200] or f"rc={res.returncode}"
    update_tg_status("failed", reason, detail)
    return ("failed", detail)


def alert_kanboard_tos(reason: str) -> None:
    cmd = [
        "docker", "exec", "homenas-watchdog", "python3", "-m",
        "shared.tools.kanboard_client.cli", "create",
        "--title", "ALERT: remote-control dừng retry do lỗi 429/Auth",
        "--swimlane", "NAS Ops", "--col", "Waiting Review",
        "--tags", "needs-approval,nas-ops",
        "--dedup-key", "nas-ops-remote-tos-alert",
        "--desc", f"Watchdog đã dừng retry theo ToS: {reason}",
    ]
    subprocess.run(cmd, capture_output=True, timeout=15, check=False)
