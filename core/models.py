"""Core data models.

The most important design property here is *credential retention safety*:

* A failed :class:`AttemptResult` NEVER carries the password that was tried.
  The value is simply not stored on the object, so it cannot leak into logs,
  reports, or export files by accident.
* A successful attempt may hold the confirmed password, but the raw value is
  kept behind :meth:`AttemptResult.reveal_secret` and is only ever surfaced
  when the caller explicitly asks for it (i.e. an export path gated by
  ``output.store_successful_password``). The default string / repr forms are
  always masked.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class AttemptStatus(str, Enum):
    """The classified outcome of a single authentication attempt.

    Values are the protocol-independent result vocabulary the scheduler and
    reporter operate on. A backend translates its own protocol errors into one
    of these.
    """

    SUCCESS = "SUCCESS"
    FAILURE = "FAILURE"
    TIMEOUT = "TIMEOUT"
    CONNECTION_ERROR = "CONNECTION_ERROR"
    AUTHENTICATION_ERROR = "AUTHENTICATION_ERROR"
    # The target account is locked out. This is distinct from FAILURE: it means
    # the account-lockout threshold has been hit, so continuing to try
    # candidates is both useless and harmful. The run should halt on it.
    LOCKED_OUT = "LOCKED_OUT"

    @property
    def is_success(self) -> bool:
        return self is AttemptStatus.SUCCESS

    @property
    def is_lockout(self) -> bool:
        return self is AttemptStatus.LOCKED_OUT

    @property
    def is_terminal_error(self) -> bool:
        """True for outcomes that indicate the attempt could not complete.

        FAILURE is a valid negative result, not an error. The others mean the
        attempt did not produce a trustworthy authentication verdict.
        """
        return self in (
            AttemptStatus.TIMEOUT,
            AttemptStatus.CONNECTION_ERROR,
            AttemptStatus.AUTHENTICATION_ERROR,
            AttemptStatus.LOCKED_OUT,
        )


# Sentinel used to distinguish "no secret" from "empty-string secret".
_NO_SECRET = object()

MASK = "********"


@dataclass(frozen=True)
class Target:
    """An authentication target the operator is authorized to test."""

    host: str
    protocol: str
    username: str

    def __str__(self) -> str:  # pragma: no cover - trivial
        return f"{self.protocol}://{self.username}@{self.host}"


@dataclass
class AttemptResult:
    """The outcome of one candidate attempt.

    Construct FAILURE / error results with the plain constructor (no secret is
    ever passed). Construct a confirmed SUCCESS via :meth:`success`, which is
    the only path that accepts a secret.
    """

    attempt_number: int
    status: AttemptStatus
    elapsed: float
    # Never populated for non-success results. Access is mediated so the raw
    # value cannot be printed or serialized without an explicit call.
    _secret: object = field(default=_NO_SECRET, repr=False, compare=False)

    def __post_init__(self) -> None:
        if self._secret is not _NO_SECRET and not self.status.is_success:
            # Structural guarantee: only a confirmed success may retain a
            # credential. This prevents a failed-attempt password from ever
            # living on a persistent result object.
            raise ValueError("only a SUCCESS result may carry a credential")

    @classmethod
    def success(
        cls, attempt_number: int, elapsed: float, secret: str
    ) -> "AttemptResult":
        return cls(
            attempt_number=attempt_number,
            status=AttemptStatus.SUCCESS,
            elapsed=elapsed,
            _secret=secret,
        )

    @property
    def has_secret(self) -> bool:
        return self._secret is not _NO_SECRET

    @property
    def masked_password(self) -> Optional[str]:
        """A fixed-width mask, or ``None`` when there is nothing to mask."""
        return MASK if self.has_secret else None

    def reveal_secret(self) -> Optional[str]:
        """Return the raw confirmed credential.

        This is the *only* way to read the secret. Callers must gate it behind
        the operator's ``store_successful_password`` choice. Nothing in the
        default rendering path calls this.
        """
        if not self.has_secret:
            return None
        return self._secret  # type: ignore[return-value]

    def to_public_dict(self) -> dict:
        """A dict safe to log, print, or persist for any status.

        The password is never included here — not even masked-with-length —
        so failed candidates leave no trace of what was tried.
        """
        return {
            "attempt_number": self.attempt_number,
            "status": self.status.value,
            "elapsed": round(self.elapsed, 4),
        }


@dataclass
class TestReport:
    """Aggregate outcome of a run."""

    __test__ = False  # not a pytest test class despite the name

    target: Target
    started_at: float = field(default_factory=time.time)
    finished_at: Optional[float] = None
    total_attempts: int = 0
    success: Optional[AttemptResult] = None
    # Set when the run was halted for an operational-safety reason (e.g. the
    # account was detected as locked out). Credential-free.
    locked_out: bool = False
    halt_reason: Optional[str] = None

    @property
    def elapsed(self) -> float:
        end = self.finished_at if self.finished_at is not None else time.time()
        return end - self.started_at

    @property
    def status(self) -> AttemptStatus:
        if self.success:
            return AttemptStatus.SUCCESS
        if self.locked_out:
            return AttemptStatus.LOCKED_OUT
        return AttemptStatus.FAILURE

    def to_public_dict(self) -> dict:
        return {
            "target": self.target.host,
            "protocol": self.target.protocol,
            "username": self.target.username,
            "status": self.status.value,
            "total_attempts": self.total_attempts,
            "elapsed": round(self.elapsed, 4),
            "success_attempt": (
                self.success.attempt_number if self.success else None
            ),
            "halt_reason": self.halt_reason,
        }
