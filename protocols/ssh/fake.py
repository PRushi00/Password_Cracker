"""Controlled test connector for SSH (network-free)."""

from __future__ import annotations

import time
from typing import Iterable, Optional

from protocols.ssh import errors
from protocols.ssh.client import SshConnector


class FakeSshConnector(SshConnector):
    def __init__(
        self,
        *,
        valid_passwords: Iterable[str] = (),
        refuse: bool = False,
        timeout: bool = False,
        raise_unexpected: bool = False,
        delay: float = 0.0,
    ) -> None:
        self._valid = set(valid_passwords)
        self._refuse = refuse
        self._timeout = timeout
        self._raise_unexpected = raise_unexpected
        self._delay = delay
        self.opened = 0
        self.closed = 0
        self.attempts = 0

    @property
    def balanced(self) -> bool:
        return self.opened == self.closed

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
        self.attempts += 1
        self.opened += 1
        try:
            if self._delay:
                time.sleep(self._delay)
            if self._refuse:
                raise errors.SshConnectError("connection refused")
            if self._timeout:
                raise errors.SshTimeout("timed out")
            if self._raise_unexpected:
                raise RuntimeError("library blew up")
            if password in self._valid:
                return
            raise errors.SshAuthFailed("authentication failed")
        finally:
            self.closed += 1
