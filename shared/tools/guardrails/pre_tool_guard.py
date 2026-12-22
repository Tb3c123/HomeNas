#!/usr/bin/env python3
"""0-Token PreToolUse & Pre-Commit Guardrail for HomeNas.

Enforces:
1. Project-wide <= 150 lines per file cap (except lock/install manifests).
2. Anti-bypass detection (blocks semicolon-crammed single lines > 240 chars).
3. Destructive command blocking (rm -rf /, git push --force, git reset --hard,
   stopping protected containers like adguard-home, portainer, casaos, kanboard).
"""

import json
import pathlib
import re
import sys

MAX_LINES = 150
MAX_SKILL_LINES = 1000
MAX_SKILL_BYTES = 65536
MAX_CODE_FILES_PER_DIR = 10
CODE_EXTS = {".py", ".sh", ".js", ".ts", ".jsx", ".tsx", ".css", ".go", ".rs", ".java", ".cs"}
FLAT_SPLIT_SKIP_DIRS = {"tests", "test", "__tests__", "migrations", "scripts"}
BAD_SPLIT_RE = re.compile(r"_(part\d+|extra|misc|helpers\d+|utils\d+)$", re.IGNORECASE)
EXEMPT_NAMES = {"package-lock.json", "pnpm-lock.yaml", "yarn.lock", "uv.lock", "poetry.lock", "requirements.txt"}
# .ai: plan, report và log sinh ra khi làm việc; .cache: bản build tạm. Cả hai không phải mã nguồn.
SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", ".ruff_cache", ".cache", ".ai", "data", "node_modules", ".state", "logs"}
PROTECTED_CONTAINERS = ("adguard-home", "portainer", "casaos", "kanboard", "homenas-watchdog", "antigravity-cli")
# Dấu ngăn lệnh nằm trong ngoặc kép, ngoặc đơn hoặc $(...) không kết thúc lệnh git push.
QUOTED_RE = re.compile(r""""[^"\n]*"|'[^'\n]*'|\$\([^()\n]*\)""")
FORCE_PUSH = r"""git\s+push\b(?:[^;|&\n]|(?<=>)&|&(?=>))*[ \t"'](?:--force|-[a-zA-Z]*f[a-zA-Z]*\b(?!-))"""
ROOT_RM = r"""(?<![\w-])rm(?=[^;|&\n]*\s(?:-[a-zA-Z]*[rR]|--recursive))[^;|&\n]*\s["']?/+["']?\*?["']?(?=$|[\s;|&)`])"""
FORBIDDEN_PATTERNS = [
    (ROOT_RM, "Blocked: recursive rm on the filesystem root."),  # mọi thứ tự cờ, đích là "/", "//" hoặc "/*"
    (FORCE_PUSH, "Blocked: git push --force requires PO approval."),
    (r"git\s+reset\s+--hard", "Blocked: git reset --hard requires PO approval."),
    (r"rm\s+-rf\s+(/|/mnt|/DATA)\b", "Blocked: destructive rm -rf on root/mount paths."),
    (r"docker\s+system\s+prune", "Blocked: docker system prune requires PO approval."),
]


def _is_skill_markdown(path: pathlib.Path) -> bool:
    return path.name == "SKILL.md" and ("skills" in path.parts or "dev_skills" in path.parts)


def _is_extended_markdown(path: pathlib.Path) -> bool:
    return _is_skill_markdown(path) or path.name == "DESIGN.md"


def check_command_safety(command_str: str) -> list[str]:
    errors: list[str] = []
    masked = QUOTED_RE.sub(lambda m: re.sub(r"[;|&]", "_", m[0]), command_str.replace("\\\n", " "))
    for pattern, msg in FORBIDDEN_PATTERNS:
        if re.search(pattern, masked if pattern is FORCE_PUSH else command_str):
            errors.append(msg)
    for container in PROTECTED_CONTAINERS:
        pattern = rf"docker\s+(stop|kill|rm|pause)\b.*\b{re.escape(container)}\b"
        if re.search(pattern, command_str):
            errors.append(f"Blocked: container '{container}' is protected from stop/rm/pause.")
    return errors


def check_file_compliance(path: pathlib.Path) -> list[str]:
    if not path.is_file() or path.name in EXEMPT_NAMES:
        return []
    try:
        text = path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return []
    lines = text.splitlines()
    errors: list[str] = []
    extended = _is_extended_markdown(path)
    cap = MAX_SKILL_LINES if extended else MAX_LINES
    if len(lines) > cap:
        errors.append(f"{path}: {len(lines)} lines exceeds cap of {cap} lines.")
    if extended and len(text.encode("utf-8")) > MAX_SKILL_BYTES:
        errors.append(f"{path}: exceeds {MAX_SKILL_BYTES} bytes cap for {path.name}.")
    if path.suffix in CODE_EXTS:
        if BAD_SPLIT_RE.search(path.stem):
            errors.append(f"{path}: Anti-flat-split triggered; promote into a feature package folder.")
        for idx, line in enumerate(lines, start=1):
            if len(line) > 240 and line.count(";") >= 3:
                errors.append(f"{path}:{idx}: Anti-bypass triggered (crammed line with >=3 ';').")
    return errors


def audit_repository(root: pathlib.Path) -> list[str]:
    errors: list[str] = []
    dir_counts: dict[pathlib.Path, int] = {}
    for item in sorted(root.rglob("*")):
        if any(part in SKIP_DIRS for part in item.parts) or item.is_symlink():
            continue
        errors.extend(check_file_compliance(item))
        if item.is_file() and item.suffix in CODE_EXTS and item.name != "__init__.py" and not any(part in FLAT_SPLIT_SKIP_DIRS for part in item.parent.parts):
            dir_counts[item.parent] = dir_counts.get(item.parent, 0) + 1
    for folder, count in sorted(dir_counts.items()):
        if count > MAX_CODE_FILES_PER_DIR:
            errors.append(f"{folder}: {count} code files exceeds {MAX_CODE_FILES_PER_DIR}; group into feature sub-packages.")
    return errors


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "--audit-skills":
        repo_root = str(pathlib.Path(__file__).resolve().parents[3])
        if repo_root not in sys.path:
            sys.path.insert(0, repo_root)
        from shared.tools.guardrails.skill_audit import audit_skills_tree

        root = pathlib.Path(sys.argv[2] if len(sys.argv) > 2 else ".")
        res = audit_skills_tree(root)
        if res["errors"]:
            print("\n".join(res["errors"]), file=sys.stderr)
            return 1
        print(f"[OK] Audited {res['total']} SKILL.md files under {root.resolve()} (stray=0, evaluator={res['evaluator_used']}).")
        return 0
    if len(sys.argv) > 1 and sys.argv[1] == "--audit-repo":
        root = pathlib.Path(sys.argv[2] if len(sys.argv) > 2 else ".")
        errs = audit_repository(root)
        if errs:
            print("\n".join(errs), file=sys.stderr)
            return 1
        print(f"[OK] All files in {root.resolve()} comply with <= {MAX_LINES} line cap.")
        return 0

    raw = sys.stdin.read().strip()
    if not raw:
        return 0
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return 0

    ti = payload.get("tool_input") if isinstance(payload.get("tool_input"), dict) else {}
    cmd = str(payload.get("command") or payload.get("CommandLine") or ti.get("command") or "")
    errs = check_command_safety(cmd)
    content = payload.get("CodeContent") or payload.get("ReplacementContent") or ti.get("content") or ti.get("new_string")
    target = payload.get("TargetFile") or ti.get("file_path")
    target_path = pathlib.Path(target) if target else None
    if target_path and target_path.suffix in CODE_EXTS and BAD_SPLIT_RE.search(target_path.stem):
        errs.append(f"Blocked write ({target_path.name}): Anti-flat-split triggered; use a feature package folder.")
    if isinstance(content, str) and (not target_path or target_path.name not in EXEMPT_NAMES):
        cap = MAX_SKILL_LINES if (target_path and _is_extended_markdown(target_path)) else MAX_LINES
        if len(content.splitlines()) > cap:
            errs.append(f"Blocked write: content has {len(content.splitlines())} lines (> {cap}).")
    if errs:
        print("\n".join(errs), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
