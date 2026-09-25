"""SSH authentication backend (M2-D).

Mirrors :class:`~protocols.smb.authenticator.SMBBackend` exactly, which is the
point: if SSH slots into the same shape without the controller/scheduler/
reporter noticing, the protocol abstraction is genuinely protocol-independent.

Connection lifecycle is one fresh connection per attempt (the connector opens
and closes it). Timeouts: connect / banner / auth are bounded at the paramiko
layer; the scheduler applies its own wall-clock deadline on top.
"""

from __future__ import annotations

import logging

from core.exceptions import TargetError
from core.models import AttemptStatus, Target
from protocols.base import AuthenticationBackend
from protocols.ssh import errors
from protocols.ssh.client import SshConnector
from security.logging import get_logger


class SSHBackend(AuthenticationBackend):
    name = "ssh"

    def __init__(
        self,
        connector: SshConnector | None = None,
        *,
        port: int = 22,
        connect_timeout: float = 5.0,
        auth_timeout: float = 5.0,
    ) -> None:
        if connector is None:
            from protocols.ssh.paramiko_connector import ParamikoConnector

            connector = ParamikoConnector()
        self._connector = connector
        self._port = port
        self._connect_timeout = connect_timeout
        self._auth_timeout = auth_timeout
        self._log = get_logger()

    def validate_target(self, target: Target) -> None:
        if not (0 < self._port < 65536):
            raise TargetError(f"invalid SSH port: {self._port}")
        self._connector.check_ready()

    def authenticate(
        self, target: Target, username: str, password: str
    ) -> AttemptStatus:
        try:
            self._connector.attempt(
                target.host,
                self._port,
                username,
                password,
                connect_timeout=self._connect_timeout,
                auth_timeout=self._auth_timeout,
            )
            return AttemptStatus.SUCCESS
        except errors.SshError as exc:
            status = errors.classify_exception(exc)
            level = (
                logging.DEBUG if status is AttemptStatus.FAILURE else logging.INFO
            )
            self._log.log(
                level,
                "ssh attempt: user=%s status=%s (%s)",
                username,
                status.value,
                type(exc).__name__,
            )
            return status
        except Exception as exc:  # defensive: never let a run crash
            self._log.warning(
                "ssh attempt: unexpected error %s -> CONNECTION_ERROR",
                type(exc).__name__,
            )
            return AttemptStatus.CONNECTION_ERROR
