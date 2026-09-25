"""SMB result / error mapping.

This layer is deliberately *library-agnostic*. It speaks in NT status codes
(the protocol-level truth every SMB library ultimately surfaces) and a small
internal exception hierarchy. Whatever concrete library we choose for the live
backend, its adapter (``client.py``) translates the library's own exceptions
into these, and this module maps them onto the shared
:class:`~core.models.AttemptStatus` vocabulary.

Keeping the mapping here means the classification logic is unit-testable
without any network, any SMB service, or the library even being installed.
"""

from __future__ import annotations

from typing import Optional

from core.models import AttemptStatus

# -- NT status codes we care about for an authentication attempt -------------
# (32-bit values; see MS-ERREF. Only the subset relevant to logon is listed.)
STATUS_SUCCESS = 0x00000000
STATUS_ACCESS_DENIED = 0xC0000022
STATUS_LOGON_FAILURE = 0xC000006D  # bad username or password
STATUS_ACCOUNT_RESTRICTION = 0xC000006E  # correct pw, but account restricted
STATUS_INVALID_LOGON_HOURS = 0xC000006F
STATUS_INVALID_WORKSTATION = 0xC0000070
STATUS_PASSWORD_EXPIRED = 0xC0000071  # correct pw, expired
STATUS_ACCOUNT_DISABLED = 0xC0000072
STATUS_NONE_MAPPED = 0xC0000073
STATUS_NO_SUCH_USER = 0xC0000064
STATUS_WRONG_PASSWORD = 0xC000006A
STATUS_PASSWORD_MUST_CHANGE = 0xC0000224  # correct pw, must change
STATUS_ACCOUNT_LOCKED_OUT = 0xC0000234
STATUS_ACCOUNT_EXPIRED = 0xC0000193
STATUS_LOGON_TYPE_NOT_GRANTED = 0xC000015B
STATUS_NOT_SUPPORTED = 0xC00000BB

_NAMES = {
    STATUS_SUCCESS: "STATUS_SUCCESS",
    STATUS_ACCESS_DENIED: "STATUS_ACCESS_DENIED",
    STATUS_LOGON_FAILURE: "STATUS_LOGON_FAILURE",
    STATUS_ACCOUNT_RESTRICTION: "STATUS_ACCOUNT_RESTRICTION",
    STATUS_INVALID_LOGON_HOURS: "STATUS_INVALID_LOGON_HOURS",
    STATUS_INVALID_WORKSTATION: "STATUS_INVALID_WORKSTATION",
    STATUS_PASSWORD_EXPIRED: "STATUS_PASSWORD_EXPIRED",
    STATUS_ACCOUNT_DISABLED: "STATUS_ACCOUNT_DISABLED",
    STATUS_NONE_MAPPED: "STATUS_NONE_MAPPED",
    STATUS_NO_SUCH_USER: "STATUS_NO_SUCH_USER",
    STATUS_WRONG_PASSWORD: "STATUS_WRONG_PASSWORD",
    STATUS_PASSWORD_MUST_CHANGE: "STATUS_PASSWORD_MUST_CHANGE",
    STATUS_ACCOUNT_LOCKED_OUT: "STATUS_ACCOUNT_LOCKED_OUT",
    STATUS_ACCOUNT_EXPIRED: "STATUS_ACCOUNT_EXPIRED",
    STATUS_LOGON_TYPE_NOT_GRANTED: "STATUS_LOGON_TYPE_NOT_GRANTED",
    STATUS_NOT_SUPPORTED: "STATUS_NOT_SUPPORTED",
}

# Codes where the *password itself is correct* but the login is administratively
# blocked. For an authorized lab the operator almost certainly wants to know:
# the credential is valid even though a session was refused. We classify these
# as AUTHENTICATION_ERROR (not SUCCESS, because no session was established, and
# not FAILURE, because the password was accepted) and always log the specific
# reason so the finding is not silently lost.
CREDENTIAL_VALID_BUT_BLOCKED = frozenset(
    {
        STATUS_ACCOUNT_RESTRICTION,
        STATUS_PASSWORD_EXPIRED,
        STATUS_PASSWORD_MUST_CHANGE,
        STATUS_INVALID_LOGON_HOURS,
        STATUS_INVALID_WORKSTATION,
        STATUS_ACCOUNT_DISABLED,
        STATUS_ACCOUNT_EXPIRED,
        STATUS_LOGON_TYPE_NOT_GRANTED,
    }
)

# Plain "wrong credential" outcomes.
CREDENTIAL_REJECTED = frozenset(
    {
        STATUS_LOGON_FAILURE,
        STATUS_NO_SUCH_USER,
        STATUS_WRONG_PASSWORD,
        STATUS_NONE_MAPPED,
    }
)


def nt_status_name(code: int) -> str:
    return _NAMES.get(code, f"0x{code & 0xFFFFFFFF:08X}")


def classify_nt_status(code: int) -> AttemptStatus:
    """Map an NT status code to the shared result vocabulary."""
    if code == STATUS_SUCCESS:
        return AttemptStatus.SUCCESS
    if code == STATUS_ACCOUNT_LOCKED_OUT:
        return AttemptStatus.LOCKED_OUT
    if code in CREDENTIAL_REJECTED:
        return AttemptStatus.FAILURE
    if code in CREDENTIAL_VALID_BUT_BLOCKED:
        return AttemptStatus.AUTHENTICATION_ERROR
    # ACCESS_DENIED / NOT_SUPPORTED / anything unexpected: we could not get a
    # trustworthy verdict, so treat as an authentication error rather than a
    # clean negative.
    return AttemptStatus.AUTHENTICATION_ERROR


# -- internal exception hierarchy the connector raises -----------------------


class SmbError(Exception):
    """Base for all SMB-adapter errors, translated from the library."""


class SmbConnectError(SmbError):
    """TCP connect, DNS, or SMB negotiation failed (no auth verdict)."""


class SmbTimeout(SmbError):
    """A socket / operation timeout elapsed."""


class SmbAuthFailed(SmbError):
    """The server returned a logon-related NT status.

    Carries the NT code so classification stays centralized in
    :func:`classify_nt_status`.
    """

    def __init__(self, nt_status: int, message: Optional[str] = None) -> None:
        self.nt_status = nt_status
        super().__init__(message or nt_status_name(nt_status))


def classify_exception(exc: BaseException) -> AttemptStatus:
    """Map a raised adapter exception to an :class:`AttemptStatus`.

    Unknown exceptions are treated as CONNECTION_ERROR so a misbehaving backend
    never crashes the run — the same containment the scheduler applies.
    """
    if isinstance(exc, SmbTimeout):
        return AttemptStatus.TIMEOUT
    if isinstance(exc, SmbAuthFailed):
        return classify_nt_status(exc.nt_status)
    if isinstance(exc, SmbConnectError):
        return AttemptStatus.CONNECTION_ERROR
    return AttemptStatus.CONNECTION_ERROR
