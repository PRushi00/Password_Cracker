"""Controlled test connector.

A deterministic, network-free :class:`SmbConnector` that simulates the full
range of SMB logon outcomes. It is the "controlled test backend" for M2-A:
unit tests drive the real :class:`~protocols.smb.authenticator.SMBBackend`
through it to verify classification and connection-lifecycle behavior without
any SMB service.

It also tracks resource accounting (``opened`` vs ``closed``) so tests can
prove the backend never leaks a session on any code path.
"""

from __future__ import annotations

import time
from typing import Iterable, Optional

from protocols.smb import errors
from protocols.smb.client import SmbConnector


class FakeSmbConnector(SmbConnector):
    def __init__(
        self,
        *,
        valid_passwords: Iterable[str] = (),
        locked_passwords: Iterable[str] = (),
        blocked: Optional[dict[str, int]] = None,
        refuse: bool = False,
        timeout_after: Optional[float] = None,
        raise_unexpected: bool = False,
        delay: float = 0.0,
    ) -> None:
        self._valid = set(valid_passwords)
        self._locked = set(locked_passwords)
        # password -> NT status for "valid but blocked" simulations
        self._blocked = dict(blocked or {})
        self._refuse = refuse
        self._timeout_after = timeout_after
        self._raise_unexpected = raise_unexpected
        self._delay = delay

        # resource accounting
        self.opened = 0
        self.closed = 0
        self.attempts = 0

    @property
    def balanced(self) -> bool:
        """True when every opened session was also closed."""
        return self.opened == self.closed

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
        self.attempts += 1
        self.opened += 1
        try:
            if self._delay:
                time.sleep(self._delay)
            if self._refuse:
                raise errors.SmbConnectError("connection refused")
            if self._timeout_after is not None:
                raise errors.SmbTimeout("operation timed out")
            if self._raise_unexpected:
                raise RuntimeError("library blew up unexpectedly")
            if password in self._locked:
                raise errors.SmbAuthFailed(errors.STATUS_ACCOUNT_LOCKED_OUT)
            if password in self._blocked:
                raise errors.SmbAuthFailed(self._blocked[password])
            if password in self._valid:
                return  # success
            raise errors.SmbAuthFailed(errors.STATUS_LOGON_FAILURE)
        finally:
            # Cleanup on every path, mirroring the real adapter's obligation.
            self.closed += 1
