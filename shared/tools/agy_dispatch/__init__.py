"""DEPRECATED shim: use `shared.tools.cli_dispatch` instead."""

import warnings

warnings.warn("shared.tools.agy_dispatch is deprecated; use shared.tools.cli_dispatch.", DeprecationWarning, stacklevel=2)

from shared.tools.cli_dispatch import (  # noqa: F401
    DEFAULT_WORKSPACE_ROOT,
    DEPTH_ENV_VAR,
    MAX_HOP_DEPTH,
    discover_projects,
    dispatch_async,
    dispatch_batch,
    dispatch_call,
    resolve_project,
)
