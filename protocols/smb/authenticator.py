"""SMB authentication backend (M2-A).

Structure and lifecycle only — no library is bound here. The backend drives an
injected :class:`~protocols.smb.client.SmbConnector`, so it is fully testable
against the controlled fake connector. The live library adapter plugs into the
connector seam in M2-B without any change to this class.

Connection lifecycle
--------------------
One fresh connection per attempt. That is slightly more expensive than reusing
a session, but it avoids carrying stale authentication/session state between
candidates and guarantees a clean verdict for each. The connector owns its
socket and releases it on every path (success, failure, timeout, error).

Timeout / cancellation design
-----------------------------
There are three independent layers, chosen because a blocking socket call in a
worker thread cannot be force-killed safely from outside:

1. **Per-attempt socket timeouts** (``connect_timeout`` + ``auth_timeout``)
   bound how long any single attempt can block. The connector translates an
   elapsed timeout into :class:`~protocols.smb.errors.SmbTimeout` -> TIMEOUT.
2. **Scheduler-level cancellation**: on success the scheduler stops pulling new
   candidates and cancels futures that have not started (see ``core.scheduler``).
3. **Late-result discard**: an attempt already in flight when success is
   confirmed runs out its own timeout; the scheduler discards its result.

So "cancellation" is bounded and honest: queued work is cancelled immediately;
in-flight work is bounded by (1) and its result ignored by (3). We do not
pretend an in-progress network call can be interrupted instantly.
"""

from __future__ import annotations

import logging

from core.exceptions import TargetError
from core.models import AttemptStatus, Target
from protocols.base import AuthenticationBackend
from protocols.smb import errors
from protocols.smb.client import SmbConnector
from security.logging import get_logger


class SMBBackend(AuthenticationBackend):
    name = "smb"

    def __init__(
        self,
        connector: SmbConnector | None = None,
        *,
        port: int = 445,
        connect_timeout: float = 5.0,
        auth_timeout: float = 5.0,
        domain: str = "",
    ) -> None:
        if connector is None:
            # Default to the live impacket adapter. Imported here (not at module
            # top) so the app stays importable without impacket; check_ready()
            # surfaces a clear error if it is missing.
            from protocols.smb.impacket_connector import ImpacketConnector

            connector = ImpacketConnector()
        self._connector = connector
        self._port = port
        self._connect_timeout = connect_timeout
        self._auth_timeout = auth_timeout
        self._domain = domain
        self._log = get_logger()

    def validate_target(self, target: Target) -> None:
        if not (0 < self._port < 65536):
            raise TargetError(f"invalid SMB port: {self._port}")
        # Fail fast if the connector is not usable (e.g. library not wired).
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
                domain=self._domain,
                connect_timeout=self._connect_timeout,
                auth_timeout=self._auth_timeout,
            )
            return AttemptStatus.SUCCESS
        except errors.SmbAuthFailed as exc:
            status = errors.classify_nt_status(exc.nt_status)
            # Ordinary FAILURE is high-volume on a wordlist run, so it goes to
            # DEBUG. Noteworthy verdicts (lockout, "valid but blocked", access
            # denied) stay at INFO so they are never lost. Always credential-free.
            level = (
                logging.DEBUG if status is AttemptStatus.FAILURE else logging.INFO
            )
            self._log.log(
                level,
                "smb attempt: user=%s status=%s nt=%s",
                username,
                status.value,
                errors.nt_status_name(exc.nt_status),
            )
            return status
        except errors.SmbError as exc:
            status = errors.classify_exception(exc)
            self._log.info(
                "smb attempt: user=%s status=%s (%s)",
                username,
                status.value,
                type(exc).__name__,
            )
            return status
        except Exception as exc:  # defensive: never let a run crash
            self._log.warning(
                "smb attempt: unexpected error %s -> CONNECTION_ERROR",
                type(exc).__name__,
            )
            return AttemptStatus.CONNECTION_ERROR
