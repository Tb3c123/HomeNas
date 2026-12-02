"""Cross-Role & Cross-Project Antigravity CLI Dispatcher (Thin Orchestrator + Ephemeral Worker)."""

from shared.tools.agy_dispatch.registry import DEFAULT_WORKSPACE_ROOT, discover_projects, resolve_project
from shared.tools.agy_dispatch.runner import (
    DEPTH_ENV_VAR,
    MAX_HOP_DEPTH,
    dispatch_async,
    dispatch_batch,
    dispatch_call,
)

__all__ = [
    "DEFAULT_WORKSPACE_ROOT",
    "DEPTH_ENV_VAR",
    "MAX_HOP_DEPTH",
    "discover_projects",
    "resolve_project",
    "dispatch_call",
    "dispatch_batch",
    "dispatch_async",
]
