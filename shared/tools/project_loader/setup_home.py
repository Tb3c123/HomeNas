#!/usr/bin/env python3
"""Interactive & CLI Setup Wizard for HomeNas: Main-First core + dynamic department expansion."""

import argparse
import pathlib
import re
import sys
from typing import Any

from shared.tools.kanboard_client.bootstrap import PRESET_ROLES, bootstrap_homenas_board
from shared.tools.kanboard_client.rpc_client import KanboardClient, KanboardRPCError
from shared.tools.project_loader.loader import load_project_manifest

PRESET_TAB_NAMES = {
    "director": "Main",
    "dept-nas-ops": "Dept-NasOps",
    "dept-media": "Dept-Media",
    "tech-secretary": "Liam - Tech Secretary",
}
PRESET_TOOLS = {
    "dept-nas-ops": '["kanboard-client", "nas-inspector"]',
    "dept-media": '["kanboard-client", "media-inspector"]',
    "tech-secretary": '["kanboard-client", "git", "pytest"]',
}


def _slugify(val: str) -> str:
    return re.sub(r"[^a-z0-9_-]+", "-", val.strip().lower()).strip("-") or "custom-dept"


def _parse_custom(spec: str) -> tuple[str, str, str]:
    parts = [p.strip() for p in spec.split(":")]
    slug = _slugify(parts[0])
    display = parts[1] if len(parts) > 1 and parts[1] else slug.replace("-", " ").title()
    swimlane = parts[2] if len(parts) > 2 and parts[2] else display
    return slug, display, swimlane


def _prompt_interactive() -> list[tuple[str, str, str, str]]:
    print("=== HomeNas Setup Wizard (Nhân sự chủ chốt mặc định: Main / director) ===")
    print("Chọn thêm phòng ban ban đầu (cách nhau dấu phẩy, Enter = chỉ dùng Main trước):")
    print("  1. dept-nas-ops   (Marcus — Nhiệt độ, SMART, Docker, Backup)")
    print("  2. dept-media     (Elena — Sub Việt, Phim, Fshare/Drive, Disk1/2)")
    print("  3. tech-secretary (Liam — Thư ký Kỹ thuật sửa script hệ thống)")
    raw = input("Lựa chọn [1,2,3 hoặc Enter]: ").strip()
    picked: list[tuple[str, str, str, str]] = []
    idx_map = {"1": "dept-nas-ops", "2": "dept-media", "3": "tech-secretary"}
    for tok in [t.strip() for t in raw.split(",") if t.strip()]:
        key = idx_map.get(tok, tok)
        if key in PRESET_ROLES:
            u, d, sw = PRESET_ROLES[key]
            picked.append((key, u, d, sw))
    custom_raw = input("Thêm phòng ban riêng? (slug:Tên:Swimlane, Enter để bỏ qua): ").strip()
    if custom_raw:
        s, d, sw = _parse_custom(custom_raw)
        picked.append((s, s, d, sw))
    return picked


def _append_dept_yaml(manifest_path: pathlib.Path, role_key: str, kb_user: str, display: str, swimlane: str) -> bool:
    manifest = load_project_manifest(manifest_path)
    if role_key in manifest.get("departments", {}):
        return False
    tools = PRESET_TOOLS.get(role_key, '["kanboard-client"]')
    block = (
        f"\n  {role_key}:\n"
        f'    kanboard_author: "{kb_user}"\n'
        f'    display_name: "{display}"\n'
        f'    swimlane: "{swimlane}"\n'
        f'    memory_file: "./memory/{kb_user}/MEMORY.md"\n'
        f'    skills_dir: "./skills/{role_key}"\n'
        f"    allowed_tools: {tools}\n"
    )
    manifest_path.write_text(manifest_path.read_text(encoding="utf-8").rstrip() + "\n" + block, encoding="utf-8")
    return True


def setup_home(
    repo_root: pathlib.Path,
    roles: list[tuple[str, str, str, str]],
    kb_client: KanboardClient | None = None,
    skip_kanboard: bool = False,
) -> dict[str, Any]:
    manifest_path = repo_root / "project.yaml"
    added: list[str] = []
    for role_key, kb_user, display, swimlane in roles:
        if _append_dept_yaml(manifest_path, role_key, kb_user, display, swimlane):
            added.append(role_key)
        mem_file = repo_root / "memory" / kb_user / "MEMORY.md"
        if not mem_file.exists():
            mem_file.parent.mkdir(parents=True, exist_ok=True)
            mem_file.write_text(f"# Tier 2 Memory: {display}\n\n## Learned Observations\n", encoding="utf-8")
        (repo_root / "skills" / role_key).mkdir(parents=True, exist_ok=True)

    kb_pid = 0
    if not skip_kanboard:
        try:
            kb_pid = bootstrap_homenas_board(kb_client, roles=[(u, d, sw) for _, u, d, sw in roles])
        except KanboardRPCError:
            kb_pid = 0

    tabs = ["[HomeNas] Main"] + [f"[HomeNas] {PRESET_TAB_NAMES.get(r, d)}" for r, _, d, _ in roles]
    return {"added_roles": added, "kanboard_project_id": kb_pid, "tabs_to_open": tabs}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="setup-home", description="HomeNas Main-First Setup & Expansion Wizard")
    p.add_argument("--root", default=".")
    p.add_argument("--minimal", action="store_true", help="Chỉ khởi tạo Main (director)")
    p.add_argument("--roles", default="", help="Danh sách preset cách nhau dấu phẩy (vd: dept-nas-ops,dept-media)")
    p.add_argument("--custom", action="append", default=[], help="Thêm phòng ban riêng: slug:Tên:Swimlane")
    p.add_argument("--add-role", default="", help="Mở rộng nhanh 1 phòng ban mới")
    p.add_argument("--display-name", default="")
    p.add_argument("--swimlane", default="")
    p.add_argument("--skip-kanboard", action="store_true")
    args = p.parse_args(argv)

    selected: list[tuple[str, str, str, str]] = []
    if args.add_role:
        k = _slugify(args.add_role)
        if k in PRESET_ROLES:
            u, d, sw = PRESET_ROLES[k]
            selected.append((k, u, d, sw))
        else:
            d = args.display_name or k.replace("-", " ").title()
            selected.append((k, k, d, args.swimlane or d))
    elif not args.minimal and not args.roles and not args.custom:
        selected = _prompt_interactive()
    else:
        for r in [x.strip() for x in args.roles.split(",") if x.strip()]:
            if r in PRESET_ROLES:
                u, d, sw = PRESET_ROLES[r]
                selected.append((r, u, d, sw))
        for c in args.custom:
            s, d, sw = _parse_custom(c)
            selected.append((s, s, d, sw))

    res = setup_home(pathlib.Path(args.root).resolve(), selected, skip_kanboard=args.skip_kanboard)
    print(f"[✅ SETUP OK] Kanboard=#{res['kanboard_project_id']} | Mở các tab trên agy UI: {', '.join(res['tabs_to_open'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
