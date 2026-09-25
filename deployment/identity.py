"""Project identity vs deployment identity.

Three concerns are kept separate (per the toolkit's portability requirements):

* **Project identity** — a stable ``project_id`` in ``pyproject.toml``. Same in
  every copy, clone, and backup. It says *what the software is*.
* **Deployment identity** — ``deployment.json`` at the project root, created
  when a copy is *activated* on removable media. It holds a freshly generated
  ``deployment_id`` (never a hardware serial) and ``active: true``. It says
  *this particular installed copy is an authorized live deployment*. It is
  gitignored and is NOT copied into backups as active.
* **Backup/recovery** — a plain copy of the tree carries the project identity
  but no active deployment. It only becomes runnable after being activated on
  new removable media (regenerating a new deployment_id).

This separation is what makes a stray local copy or a backup inert until it is
deliberately activated on authorized media.
"""

from __future__ import annotations

import json
import os
import time
import tomllib
import uuid
from typing import Optional

from deployment.paths import find_project_root

DEPLOYMENT_FILE = "deployment.json"


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def load_project_identity(root: Optional[str] = None) -> dict:
    root = root or find_project_root()
    with open(os.path.join(root, "pyproject.toml"), "rb") as fh:
        data = tomllib.load(fh)
    project = data.get("project", {})
    tool = data.get("tool", {}).get("auth_tester", {})
    return {
        "name": project.get("name"),
        "version": project.get("version"),
        "project_id": tool.get("project_id"),
    }


def deployment_path(root: Optional[str] = None) -> str:
    return os.path.join(root or find_project_root(), DEPLOYMENT_FILE)


def load_deployment(root: Optional[str] = None) -> Optional[dict]:
    path = deployment_path(root)
    if not os.path.isfile(path):
        return None
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def activate(root: Optional[str] = None, note: str = "") -> dict:
    """Mark this location as an active deployment with a fresh deployment_id."""
    root = root or find_project_root()
    identity = load_project_identity(root)
    record = {
        "deployment_id": str(uuid.uuid4()),
        "active": True,
        "activated_at": _now(),
        "note": note,
        "project_id": identity.get("project_id"),
        "project_version": identity.get("version"),
    }
    with open(deployment_path(root), "w", encoding="utf-8") as fh:
        json.dump(record, fh, indent=2)
        fh.write("\n")
    return record


def deactivate(root: Optional[str] = None) -> None:
    path = deployment_path(root)
    if os.path.isfile(path):
        os.unlink(path)
