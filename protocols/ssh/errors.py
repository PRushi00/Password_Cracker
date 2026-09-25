"""SSH result / error mapping.

Unlike SMB (which speaks NT status codes), SSH surfaces outcomes as library
exception *types*. This module defines the internal exception vocabulary the
connector raises and maps it onto the shared
:class:`~core.models.AttemptStatus`. It is library-agnostic: the paramiko
adapter translates paramiko's exceptions into these, and nothing upstream knows
which SSH library is in use.

SSH has no distinct account-lockout status the way SMB does — a server that
throttles (e.g. fail2ban, MaxAuthTries) typically drops the connection, which
surfaces here as CONNECTION_ERROR rather than LOCKED_OUT. We do not fabricate a
lockout signal.
"""

from __future__ import annotations

from core.models import AttemptStatus


class SshError(Exception):
    """Base for all SSH-adapter errors, translated from the library."""


class SshConnectError(SshError):
    """TCP connect, DNS, banner, or protocol negotiation failed."""


class SshTimeout(SshError):
    """A socket / operation timeout elapsed."""


class SshAuthFailed(SshError):
    """The server rejected the supplied credential (a normal FAILURE)."""


def classify_exception(exc: BaseException) -> AttemptStatus:
    if isinstance(exc, SshTimeout):
        return AttemptStatus.TIMEOUT
    if isinstance(exc, SshAuthFailed):
        return AttemptStatus.FAILURE
    if isinstance(exc, SshConnectError):
        return AttemptStatus.CONNECTION_ERROR
    return AttemptStatus.CONNECTION_ERROR
