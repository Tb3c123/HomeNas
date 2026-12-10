"""Unified Multi-CLI Dispatcher (agy | claude | codex) with Stage Routing & Failover."""

from shared.tools.cli_dispatch.registry import (
    DEFAULT_WORKSPACE_ROOT,
    discover_projects,
    resolve_project,
)
from shared.tools.cli_dispatch.runner import (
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
    "dispatch_async",
    "dispatch_batch",
    "dispatch_call",
    "resolve_project",
]
