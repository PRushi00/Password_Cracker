"""Dynamic project-root discovery.

The project root is wherever ``pyproject.toml`` lives, found by walking up from
this module at runtime. Nothing hardcodes an absolute path or a mount point, so
the toolkit works from any USB mount location and after a restore to different
media. All internal paths are derived relative to this root.
"""

from __future__ import annotations

import os
from functools import lru_cache

from core.exceptions import DeploymentError

_MARKER = "pyproject.toml"


@lru_cache(maxsize=1)
def find_project_root(start: str | None = None) -> str:
    cur = os.path.abspath(start or os.path.dirname(os.path.abspath(__file__)))
    while True:
        if os.path.isfile(os.path.join(cur, _MARKER)):
            return cur
        parent = os.path.dirname(cur)
        if parent == cur:
            raise DeploymentError(
                "could not locate project root (no pyproject.toml found "
                "walking up from the running module)"
            )
        cur = parent


def project_path(*parts: str) -> str:
    """Resolve a path relative to the project root."""
    return os.path.join(find_project_root(), *parts)
