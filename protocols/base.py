"""Protocol backend abstraction.

The controller and scheduler know only this interface. They hand a backend a
target, username, and candidate, and receive a protocol-independent
:class:`~core.models.AttemptStatus`. Whether the wire protocol is SMB, SSH,
FTP, HTTP, or RDP is entirely the backend's concern.

A backend's ``authenticate`` MUST NOT raise for an ordinary bad password: that
is a normal FAILURE. It should translate transport problems into TIMEOUT /
CONNECTION_ERROR / AUTHENTICATION_ERROR rather than letting library exceptions
escape, so the scheduler can classify uniformly.
"""

from __future__ import annotations

import abc

from core.models import AttemptStatus, Target


class AuthenticationBackend(abc.ABC):
    """Base class every protocol backend implements."""

    #: Short protocol identifier, e.g. ``"smb"``. Used for reporting/config.
    name: str = ""

    @abc.abstractmethod
    def authenticate(
        self, target: Target, username: str, password: str
    ) -> AttemptStatus:
        """Attempt authentication and classify the outcome.

        Returns one of the :class:`AttemptStatus` values. Implementations
        should treat their own connection/timeout errors as the corresponding
        status rather than raising.
        """

    def validate_target(self, target: Target) -> None:  # noqa: B027
        """Optionally validate that ``target`` is usable by this backend.

        Default is a no-op. Backends may override to reject, e.g., a target
        with no reachable port. Raise :class:`~core.exceptions.TargetError`
        on rejection.
        """

    def close(self) -> None:  # noqa: B027  # pragma: no cover
        """Release any resources held by the backend."""
