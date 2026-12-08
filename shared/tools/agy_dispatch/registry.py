"""Multi-Project Registry: discovers HomeNas and standalone child projects via project.yaml."""

import pathlib
from typing import Any

from shared.tools.project_loader.loader import load_project_manifest

DEFAULT_WORKSPACE_ROOT = pathlib.Path("/mnt/disk1/Workspace")


def discover_projects(workspace_root: pathlib.Path = DEFAULT_WORKSPACE_ROOT) -> dict[str, dict[str, Any]]:
    projects: dict[str, dict[str, Any]] = {}
    if not workspace_root.is_dir():
        return projects
    for entry in sorted(workspace_root.iterdir()):
        if not entry.is_dir() or entry.name.startswith(".") or entry.name == "shared":
            continue
        manifest_path = entry / "project.yaml"
        if not manifest_path.is_file():
            continue
        info = load_project_manifest(manifest_path)
        pid = str(info.get("project_id") or entry.name).strip().lower()
        projects[pid] = {
            "id": pid,
            "name": str(info.get("name") or entry.name),
            "dir": str(entry.resolve()),
            "kanboard_project_id": int(info.get("kanboard_project_id") or 0),
            "plugins": list(info.get("plugins") or []),
        }
    return projects


def resolve_project(project_key: str, workspace_root: pathlib.Path = DEFAULT_WORKSPACE_ROOT) -> dict[str, Any]:
    projects = discover_projects(workspace_root)
    key = project_key.strip().lower()
    if key in projects:
        return projects[key]
    for info in projects.values():
        if pathlib.Path(info["dir"]).name.lower() == key:
            return info
    available = ", ".join(sorted(projects)) or "(none)"
    raise KeyError(f"Unknown project '{project_key}'. Available: {available}")
