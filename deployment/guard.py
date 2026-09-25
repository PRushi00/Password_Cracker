"""Runtime deployment guard.

Enforces that the toolkit runs only from an *activated removable-media
deployment*. This is an operational-safety guardrail — it keeps the toolkit
from running or persisting on a client/local disk by accident — NOT a
tamper-proof control: the source is editable, so anyone with the code can
remove the check. Do not rely on it as a security boundary.

Development / CI bypass: set ``AUTHTESTER_ALLOW_ANY=1``.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional

from core.exceptions import DeploymentError
from deployment import media
from deployment.identity import load_deployment
from deployment.paths import find_project_root

BYPASS_ENV = "AUTHTESTER_ALLOW_ANY"


def dev_bypass_active() -> bool:
    return os.environ.get(BYPASS_ENV) == "1"


@dataclass
class DeploymentStatus:
    root: str
    deployment_id: Optional[str]
    removable: Optional[bool]
    reason: str
    bypassed: bool


def verify_deployment(require_removable: bool = True) -> DeploymentStatus:
    """Verify the running copy is an authorized deployment, or raise.

    Raises :class:`DeploymentError` when the copy is not activated or (when
    required) is not on removable media.
    """
    root = find_project_root()

    if dev_bypass_active():
        return DeploymentStatus(
            root=root,
            deployment_id=None,
            removable=None,
            reason=f"{BYPASS_ENV}=1 (development bypass)",
            bypassed=True,
        )

    record = load_deployment(root)
    if not record or not record.get("active"):
        raise DeploymentError(
            "this copy is not an activated deployment. Activate it on "
            "authorized removable media with 'scripts/deploy.sh' "
            f"(or set {BYPASS_ENV}=1 for development)."
        )

    removable, reason = media.is_removable(root)
    if require_removable and not removable:
        raise DeploymentError(
            f"refusing to run: {reason}. The toolkit runs only from an "
            f"authorized removable-media deployment (set {BYPASS_ENV}=1 for "
            "development)."
        )

    return DeploymentStatus(
        root=root,
        deployment_id=record.get("deployment_id"),
        removable=removable,
        reason=reason,
        bypassed=False,
    )
