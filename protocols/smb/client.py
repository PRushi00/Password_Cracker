"""SMB connector seam.

``SmbConnector`` is the single, narrow boundary the SMB library lives behind.
Everything above it (the backend, controller, scheduler, reporting) deals only
in this interface and the internal exceptions from ``errors.py`` — so the
concrete library can be swapped without touching the rest of the app.

Contract for :meth:`SmbConnector.attempt`:

* Return ``None`` when authentication *succeeds* (a session was established).
* Raise :class:`~protocols.smb.errors.SmbAuthFailed` (carrying the NT status)
  for any logon-related rejection, including lockout.
* Raise :class:`~protocols.smb.errors.SmbTimeout` on a socket/op timeout.
* Raise :class:`~protocols.smb.errors.SmbConnectError` when the transport or
  SMB negotiation fails before a logon verdict is possible.
* Never leak the underlying library's own exception types upward.
* Open and release its own per-attempt resources; ``attempt`` must not leave a
  socket or session dangling on any path.

The live adapter is :class:`~protocols.smb.impacket_connector.ImpacketConnector`;
tests use :class:`~protocols.smb.fake.FakeSmbConnector`. Both implement this
interface, and it is all the rest of the app knows about SMB.
"""

from __future__ import annotations

import abc


class SmbConnector(abc.ABC):
    """Abstract SMB transport+auth boundary."""

    def check_ready(self) -> None:  # noqa: B027
        """Raise if the connector cannot be used (e.g. library missing).

        Called once by the backend before a run so an unusable backend fails
        fast instead of emitting a stream of misleading per-candidate errors.
        Default is a no-op.
        """

    @abc.abstractmethod
    def attempt(
        self,
        host: str,
        port: int,
        username: str,
        password: str,
        *,
        domain: str,
        connect_timeout: float,
        auth_timeout: float,
    ) -> None:
        """Perform one authentication attempt (see module contract)."""
