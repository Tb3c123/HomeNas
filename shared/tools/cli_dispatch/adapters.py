"""Multi-CLI Command Adapters, Stage Routing & Narrow Codex Diff Context."""

import pathlib
import shutil
import subprocess

SUPPORTED_BACKENDS = ("agy", "claude", "codex")
AUTO_PRIORITY = ("agy", "claude", "codex")
STAGE_PRIORITY: dict[str, tuple[str, ...]] = {
    "plan": ("agy", "claude"),
    "ui": ("agy", "claude"),
    "code": ("claude", "agy"),
    "review": ("codex",),
}
ALLOWED_EFFORTS = ("low", "medium")
TIER_PRESETS: dict[str, tuple[str, str]] = {
    "light": ("gemini-4-hydrogen", "low"),
    "balanced": ("gemini-4-hydrogen", "medium"),
    "deep": ("gemini-4-neon", "medium"),
    "carbon": ("gemini-4-carbon", "medium"),
}
MAX_CODEX_DIFF_LINES = 250
MAX_PLAN_EXCERPT_LINES = 40


def resolve_model_effort(model: str | None, effort: str | None, tier: str = "light") -> tuple[str, str]:
    base_model, base_effort = TIER_PRESETS.get(tier, TIER_PRESETS["light"])
    chosen_effort = (effort or base_effort).strip().lower()
    return (model or base_model), (chosen_effort if chosen_effort in ALLOWED_EFFORTS else "medium")


def build_review_context(proj_dir: pathlib.Path, max_diff_lines: int = MAX_CODEX_DIFF_LINES) -> str:
    """Build narrow review context (<= 250 diff lines + <= 40 PLAN lines) for Codex Free."""
    parts: list[str] = []
    plan_file = proj_dir / ".ai" / "PLAN.md"
    if plan_file.is_file():
        excerpt = "\n".join(plan_file.read_text(encoding="utf-8").splitlines()[:MAX_PLAN_EXCERPT_LINES])
        parts.append(f"### .ai/PLAN.md (Excerpt)\n{excerpt}")
    diff_text = ""
    for args in (["git", "diff", "--staged"], ["git", "diff"]):
        try:
            proc = subprocess.run(
                [*args, "--", ".", ":!*lock*", ":!*.min.*"],
                cwd=str(proj_dir), text=True, capture_output=True, timeout=10, check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                diff_text = proc.stdout
                break
        except (OSError, subprocess.TimeoutExpired):
            break
    if diff_text:
        lines = diff_text.splitlines()
        clipped = "\n".join(lines[:max_diff_lines])
        if len(lines) > max_diff_lines:
            clipped += f"\n... [TRUNCATED: {len(lines) - max_diff_lines} more lines]"
        parts.append(f"### Git Diff\n```diff\n{clipped}\n```")
    return "\n\n".join(parts)


def build_prompt(project_name: str, role: str, task_id: str, prompt: str, resumed: bool = False) -> str:
    real_task = bool(task_id and task_id not in ("adhoc", "batch", "async"))
    tag = f" *(Task #{task_id})*" if real_task else ""
    head = f"📩 **Tin nhắn điều phối**{tag}" if resumed else f"📩 **Yêu cầu cho `{role}` ({project_name})**{tag}\nTuân thủ `AGENTS.md`."
    kb_note = f" Cập nhật cột & comment <= 5 dòng lên Kanboard #{task_id} trước khi báo DONE." if real_task else ""
    role_line = f"Dòng 1: `🎭 Role: {role} ({project_name}) | 🧩 Skills: <skills|none>` + dòng trống; "
    foot = f"_{role_line}Caveman Worker Mode: điện tín `STATUS | FILES | CHECK | NOTES`, bỏ lời chào/từ nối, giữ nguyên code/path/lỗi; dừng nếu tool lỗi 2 lần.{kb_note}_"
    return f"{head}\n\n{prompt.strip()}\n\n---\n{foot}"


def build_backend_cmd(
    backend: str, bin_path: str, proj_name: str, role: str, task_id: str, prompt: str,
    model: str | None = None, effort: str | None = None, tier: str = "light",
    conversation_id: str | None = None, new_project: bool = False,
) -> list[str]:
    text = build_prompt(proj_name, role, task_id, prompt, resumed=bool(conversation_id))
    if backend == "claude":
        cmd = [bin_path, "-p"]
        if conversation_id:
            cmd.extend(["--resume", conversation_id])
        if model:
            cmd.extend(["--model", model])
        cmd.append(text)
        return cmd
    if backend == "codex":
        if conversation_id:
            return [bin_path, "exec", "resume", conversation_id, text]
        cmd = [bin_path, "exec", "--sandbox", "workspace-write"]
        if model:
            cmd.extend(["--model", model])
        cmd.append(text)
        return cmd
    m, eff = resolve_model_effort(model, effort, tier)
    if conversation_id:
        return [bin_path, "-r", conversation_id, "-p", text, "--model", m, "--effort", eff]
    if new_project:
        return [bin_path, "-p", text, "--model", m, "--effort", eff, "--new-project"]
    return [bin_path, "-p", text, "--model", m, "--effort", eff, "--project", proj_name]


def _bin_exists(bin_name: str) -> bool:
    return pathlib.Path(bin_name).is_file() or bool(shutil.which(bin_name))


def resolve_backend_candidates(
    backend: str = "agy", agy_bin: str = "agy", backend_bins: dict[str, str] | None = None,
    stage: str | None = None,
) -> list[tuple[str, str]]:
    bins = {"agy": agy_bin, "claude": "claude", "codex": "codex", **(backend_bins or {})}
    if stage and stage in STAGE_PRIORITY and backend in ("agy", "auto"):
        order = STAGE_PRIORITY[stage]
        found = [(b, bins[b]) for b in order if _bin_exists(bins[b])]
        return found or [(order[0], bins[order[0]])]
    if backend != "auto":
        b = backend if backend in SUPPORTED_BACKENDS else "agy"
        return [(b, bins[b])]
    found = [(b, bins[b]) for b in AUTO_PRIORITY if _bin_exists(bins[b])]
    return found or [("agy", bins["agy"])]
