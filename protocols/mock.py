"""In-memory mock backend.

Used by the test suite and by ``--dry-run`` so the whole pipeline (wordlist ->
scheduler -> reporting -> export) can be exercised end to end without any
network activity or a real SMB service. It authenticates against a configured
set of valid passwords.
"""

from __future__ import annotations

import time
from typing import Iterable, Optional

from core.models import AttemptStatus, Target
from protocols.base import AuthenticationBackend


class MockBackend(AuthenticationBackend):
    name = "mock"

    def __init__(
        self,
        valid_passwords: Iterable[str] = (),
        *,
        delay: float = 0.0,
        fail_status: AttemptStatus = AttemptStatus.FAILURE,
        error_on: Optional[Iterable[str]] = None,
        error_status: AttemptStatus = AttemptStatus.CONNECTION_ERROR,
    ) -> None:
        self._valid = set(valid_passwords)
        self._delay = delay
        self._fail_status = fail_status
        self._error_on = set(error_on or ())
        self._error_status = error_status

    def authenticate(
        self, target: Target, username: str, password: str
    ) -> AttemptStatus:
        if self._delay:
            time.sleep(self._delay)
        if password in self._error_on:
            return self._error_status
        if password in self._valid:
            return AttemptStatus.SUCCESS
        return self._fail_status
