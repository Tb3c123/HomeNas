#!/usr/bin/env python3
"""Project Factory Scaffolder: Spins up an isolated 11-Agent Dev Project & Kickoff Prompt."""

import argparse
import json
import os
import pathlib
import re
import sys
import urllib.request
from typing import Any

from shared.tools.kanboard_client.rpc_client import KanboardClient, KanboardRPCError

DEV_COLUMNS = ["Backlog", "Ready", "In Progress", "Waiting Review", "Done"]
DEV_SWIMLANES = ["Product & Design", "Backend", "Frontend", "QA & DevOps"]


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", name.strip()).strip("-")
    return slug or "new-project"


def _create_kanboard_dev_project(kb: KanboardClient, project_name: str) -> int:
    projects = kb.call("getAllProjects") or []
    existing = next((p for p in projects if p.get("name") == project_name), None)
    pid = int(existing["id"]) if existing else int(kb.call("createProject", {"name": project_name}))
    kb.call("addProjectUser", {"project_id": pid, "user_id": 1, "role": "project-manager"})
    liam = kb.call("getUserByName", {"username": "dept-dev"})
    if isinstance(liam, dict) and liam.get("id"):
        kb.call("addProjectUser", {"project_id": pid, "user_id": int(liam["id"]), "role": "project-member"})

    cols = kb.call("getColumns", {"project_id": pid}) or []
    by_title = {c["title"]: int(c["id"]) for c in cols}
    if "Work in progress" in by_title and "In Progress" not in by_title:
        kb.call("updateColumn", {"column_id": by_title["Work in progress"], "title": "In Progress"})
    cols = kb.call("getColumns", {"project_id": pid}) or []
    existing_cols = {c["title"] for c in cols}
    for col in DEV_COLUMNS:
        if col not in existing_cols:
            kb.call("addColumn", {"project_id": pid, "title": col})

    lanes = kb.call("getAllSwimlanes", {"project_id": pid}) or []
    lane_map = {ln["name"]: int(ln["id"]) for ln in lanes}
    if "Default swimlane" in lane_map and DEV_SWIMLANES[0] not in lane_map:
        kb.call("updateSwimlane", {"project_id": pid, "swimlane_id": lane_map["Default swimlane"], "name": DEV_SWIMLANES[0]})
        lane_map[DEV_SWIMLANES[0]] = lane_map.pop("Default swimlane")
    for lane in DEV_SWIMLANES:
        if lane not in lane_map:
            kb.call("addSwimlane", {"project_id": pid, "name": lane})
    return pid


def ensure_cascade_lead(slug: str, name: str, token_file: pathlib.Path = pathlib.Path("/DATA/AppData/cascade/internal_token")) -> bool:
    token = os.environ.get("CASCADE_INTERNAL_TOKEN") or (token_file.read_text(encoding="utf-8").strip() if token_file.is_file() else "")
    if not token:
        return False
    body = json.dumps({"workspace_id": slug.lower(), "title": f"[{name}] Lead"}).encode("utf-8")
    req = urllib.request.Request("http://127.0.0.1:8098/internal/threads/ensure-lead", data=body, headers={"Content-Type": "application/json", "X-Internal-Token": token}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=5):
            return True
    except (OSError, TimeoutError):
        return False


def build_kickoff_prompt(project_name: str, project_dir: pathlib.Path, kb_project_id: int, summary: str) -> str:
    goal = summary.strip() or f"xây dựng sản phẩm {project_name}"
    return (
        f"✅ Đã khởi tạo xong không gian dự án **{project_name}** (Kanboard Project `#{kb_project_id}`).\n\n"
        f"### 🧭 Hướng dẫn 2 bước bắt đầu (Không cần chạy lệnh):\n"
        f"1. Mở trực tiếp khung chat **`[{project_name}] Lead`** ngay trên **Cascade (`:8098`)** hoặc trên **Antigravity IDE** bấm **New Chat / Open Folder** chọn `{project_dir}`\n"
        f"2. Bấm nút **Copy** ở góc phải khung dưới đây, dán vào khung chat mới đó và gửi:\n\n"
        f"```text\n"
        f"Chào đội ngũ! Hãy khởi động dự án {project_name} (Kanboard Project #{kb_project_id}) theo tệp AGENTS.md trong thư mục này và tệp luật gốc /mnt/disk1/Workspace/shared/templates/DEV_TEAM_RULES.md.\n"
        f"Mục tiêu sản phẩm của tôi: {goal}.\n"
        f"Hãy xác nhận đã nạp AGENTS.md, DEV_TEAM_RULES.md, USER.md cùng mục lục 105 skills tại /mnt/disk1/Workspace/shared/dev_skills/CATALOG.md; tự đánh giá xem dự án có cần cài thêm plugin `agy plugin install https://github.com/obra/superpowers` (chỉ cài nếu là dự án phức tạp nhiều module) hoặc `scenario-labs/skills` (chỉ nếu là Game/3D/AI Media), rồi chạy Idea Assessment Gate (`.agents/workflows/triage.md` -> `.ai/ASSESS.md`: `GO | NEEDS-CLARIFICATION | KILL`) báo PO trước khi lập `.ai/PLAN.md`.\n"
        f"```"
    )

def scaffold_project(
    name: str, summary: str = "", workspace_root: pathlib.Path = pathlib.Path("/mnt/disk1/Workspace"),
    kb_client: KanboardClient | None = None, skip_kanboard: bool = False,
) -> dict[str, Any]:
    from shared.tools.project_loader import bootstrap_workspace

    if (workspace_root / "HomeNas" / "shared").exists():
        bootstrap_workspace.bootstrap_workspace_shared(workspace_root=workspace_root)
    slug = _slugify(name)
    proj_dir = workspace_root / slug
    (proj_dir / "docs").mkdir(parents=True, exist_ok=True)
    (proj_dir / "memory").mkdir(parents=True, exist_ok=True)
    kb_pid = 0
    if not skip_kanboard:
        try:
            kb_pid = _create_kanboard_dev_project(kb_client or KanboardClient(), name)
        except KanboardRPCError:
            kb_pid = 0

    (proj_dir / "project.yaml").write_text(
        f"project:\n  id: {slug.lower()}\n  name: \"{name}\"\n  kanboard_project_id: {kb_pid}\n"
        f"  shared_rules: \"/mnt/disk1/Workspace/shared/templates/DEV_TEAM_RULES.md\"\n"
        f"  plugins: [\"agy-fast\", \"mcp-stitch\"]\n"
        f"  constraints:\n    max_lines_per_file: 150\n    max_retry_loops: 2\n"
        f"memory:\n  user_profile: \"/mnt/disk1/Workspace/shared/memory/USER.md\"\n"
        f"  project_memory: \"./memory/MEMORY.md\"\n"
        f"skills:\n  shared_dev_skills: \"/mnt/disk1/Workspace/shared/dev_skills\"\n",
        encoding="utf-8",
    )
    (proj_dir / "memory" / "MEMORY.md").write_text(
        f"# Tier 2 Memory: {name} (Max 100 Lines)\n\n## Pinned Facts\n"
        f"- [PINNED] Standalone project (Kanboard Project #{kb_pid}). Max 150 lines/file.\n\n## Learned Observations\n",
        encoding="utf-8",
    )
    (proj_dir / "AGENTS.md").write_text(
        f"# {name} — Project Identity (`AGENTS.md`)\n\n"
        f"> **BẮT BUỘC ĐẦU PHIÊN:** Đọc `/mnt/disk1/Workspace/shared/templates/DEV_TEAM_RULES.md` & `MULTI_CLI_PIPELINE.md` để nạp 11 Micro-Agents, phân công 3-CLI (`cli_dispatch --stage plan|code|review|ui`), mục lục 105 Skills (`/mnt/disk1/Workspace/shared/dev_skills/CATALOG.md`) và Guardrails.\n\n"
        f"- **Định danh Dự án:** `{slug.lower()}` (`{name}`) — Bộ nhớ riêng: `./memory/MEMORY.md`.\n"
        f"- **Triage Gate Bắt buộc (`.agents/workflows/triage.md`):** Dự án/tính năng mới phải chốt `.ai/ASSESS.md` (`GO`) trước `.ai/PLAN.md`; sửa lỗi phải tái hiện trước và chốt `VERIFIED | PARTIAL | FAILED`.\n"
        f"- **Đánh giá Plugin khi Khởi động:** Lead tự đánh giá quy mô để đề xuất PO bật hoặc bỏ qua `agy plugin install https://github.com/obra/superpowers` (chỉ bật cho dự án lớn, giữ nhẹ ngữ cảnh) và chỉ gợi ý `scenario-labs/skills` nếu làm Game/3D/AI Media.\n"
        f"- **Hệ thống Thiết kế (`DESIGN.md` & Cổng UI):** Trước khi code UI mới, đọc `./DESIGN.md`, tạo mockup (`mcp-stitch` hoặc prototype HTML) kèm `.ai/PLAN-*.html` chờ PO duyệt; xong UI phải chụp ảnh thực tế (Playwright) nhúng vào `.ai/REPORT-*.html`.\n"
        f"- **Bảng Kanboard riêng:** Project `#{kb_pid}` (`docker exec homenas-watchdog python3 -m shared.tools.kanboard_client.cli --project-id {kb_pid} ... --author dept-dev`).\n"
        f"- **Tự học Hermes (`💾 Memory`):** `python3 /mnt/disk1/Workspace/shared/tools/memory_manager/cli.py add --dept {slug.lower()} --fact \"...\"`.\n",
        encoding="utf-8",
    )
    (proj_dir / "GEMINI.md").write_text(
        f"# {name} — Workspace Entrypoint\n\nTuân thủ đầy đủ quy định dự án tại @[AGENTS.md](AGENTS.md) và hiến pháp dùng chung `/mnt/disk1/Workspace/shared/templates/DEV_TEAM_RULES.md`.\n",
        encoding="utf-8",
    )
    from shared.tools.project_loader.cli_bridge import ensure_cli_bridge
    ensure_cli_bridge(proj_dir, plugins=["agy-fast", "mcp-stitch"])
    ensure_cascade_lead(slug, name)
    prompt = build_kickoff_prompt(name, proj_dir, kb_pid, summary)
    return {"slug": slug.lower(), "project_dir": str(proj_dir), "kanboard_project_id": kb_pid, "kickoff_prompt": prompt}

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="scaffold", description="Create standalone 11-Agent Dev Project")
    parser.add_argument("--name", required=True)
    parser.add_argument("--summary", default="")
    parser.add_argument("--workspace-root", default="/mnt/disk1/Workspace")
    parser.add_argument("--skip-kanboard", action="store_true")
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args(argv)
    res = scaffold_project(args.name, args.summary, pathlib.Path(args.workspace_root), skip_kanboard=args.skip_kanboard)
    print(json.dumps(res, ensure_ascii=False) if args.as_json else res["kickoff_prompt"])
    return 0

if __name__ == "__main__":
    sys.exit(main())
