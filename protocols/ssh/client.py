"""SSH connector seam.

The single, narrow boundary the SSH library lives behind — the SSH analogue of
:class:`~protocols.smb.client.SmbConnector`. Contract for :meth:`attempt`:

* Return ``None`` when authentication succeeds.
* Raise :class:`~protocols.ssh.errors.SshAuthFailed` for a rejected credential.
* Raise :class:`~protocols.ssh.errors.SshTimeout` on a socket/op timeout.
* Raise :class:`~protocols.ssh.errors.SshConnectError` when the transport,
  banner, or negotiation fails before an auth verdict.
* Never leak the underlying library's own exception types upward.
* Open and release its own per-attempt resources on every path.
"""

from __future__ import annotations

import abc


class SshConnector(abc.ABC):
    def check_ready(self) -> None:  # noqa: B027
        """Raise if the connector cannot be used (e.g. library missing)."""

    @abc.abstractmethod
    def attempt(
        self,
        host: str,
        port: int,
        username: str,
        password: str,
        *,
        connect_timeout: float,
        auth_timeout: float,
    ) -> None:
        """Perform one authentication attempt (see module contract)."""
