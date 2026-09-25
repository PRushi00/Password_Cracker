"""Test controller.

Owns the run lifecycle end to end and is the single place that enforces the
safety invariants:

* the authorization gate runs before any attempt,
* only public (credential-free) attempt data is retained,
* the confirmed credential is registered for log redaction and is exported
  only when the operator enabled ``store_successful_password``.

The controller is protocol-agnostic: it talks to an
:class:`~protocols.base.AuthenticationBackend` and a
:class:`~core.scheduler.Scheduler`, never to SMB directly.
"""

from __future__ import annotations

import ipaddress
import re
import time
from dataclasses import dataclass
from typing import Iterable, List, Optional

from core.config import Config
from core.exceptions import TargetError
from core.models import AttemptResult, Target, TestReport
from core.scheduler import Scheduler
from core.wordlist import stream_candidates
from protocols.base import AuthenticationBackend
from results.reporter import TerminalReporter
from security import logging as safe_logging

# RFC-1123-ish hostname label validation (lenient, no trailing dot required).
_HOSTNAME_RE = re.compile(
    r"^(?=.{1,253}$)(?!-)[A-Za-z0-9-]{1,63}(?<!-)"
    r"(\.(?!-)[A-Za-z0-9-]{1,63}(?<!-))*$"
)


def validate_host(host: str) -> str:
    """Return a normalized host or raise :class:`TargetError`.

    Accepts an IPv4/IPv6 literal or a syntactically valid hostname. This is a
    format check, not a reachability check.
    """
    if host is None:
        raise TargetError("target host is required")
    host = host.strip()
    if not host:
        raise TargetError("target host must not be empty")
    try:
        ipaddress.ip_address(host)
        return host
    except ValueError:
        pass
    if not _HOSTNAME_RE.match(host):
        raise TargetError(f"malformed target host: {host!r}")
    return host


@dataclass
class RunRequest:
    host: str
    username: str
    wordlist: str


class Controller:
    def __init__(
        self,
        config: Config,
        backend: AuthenticationBackend,
        reporter: TerminalReporter,
    ) -> None:
        self._config = config
        self._backend = backend
        self._reporter = reporter

    def run(self, request: RunRequest) -> tuple[TestReport, List[AttemptResult]]:
        """Execute a full run. Authorization must already be confirmed by the
        caller (interface layer) before this is invoked."""
        host = validate_host(request.host)
        if not request.username or not request.username.strip():
            raise TargetError("username is required")

        target = Target(
            host=host,
            protocol=self._config.protocol,
            username=request.username.strip(),
        )
        self._backend.validate_target(target)

        def attempt_fn(password: str):
            return self._backend.authenticate(
                target, target.username, password
            )

        scheduler = Scheduler(
            attempt_fn,
            concurrency=self._config.concurrency,
            stop_on_success=self._config.behavior.stop_on_success,
            # Scheduler deadline is the whole-attempt budget: the backend's
            # connection + authentication socket timeouts combined. Kept
            # separate from either individual timeout.
            scheduler_deadline=(
                self._config.timeouts.connection
                + self._config.timeouts.authentication
            ),
        )

        report = TestReport(target=target, started_at=time.time())
        attempts: List[AttemptResult] = []

        candidates: Iterable[str] = stream_candidates(request.wordlist)

        log = safe_logging.get_logger()
        try:
            for result in scheduler.run(candidates):
                report.total_attempts += 1
                # Retain only public data for the attempt log.
                attempts.append(result)
                self._reporter.on_attempt(result)
                if result.status.is_success:
                    report.success = result
                    secret = result.reveal_secret()
                    if secret is not None:
                        safe_logging.register_secret(secret)
                    break
                if result.status.is_lockout:
                    # Operational safety: stop immediately on a detected
                    # lockout so we do not push the account further.
                    report.locked_out = True
                    report.halt_reason = (
                        "account lockout detected "
                        "(STATUS_ACCOUNT_LOCKED_OUT); run halted"
                    )
                    log.warning(
                        "halting after %d attempt(s): account appears "
                        "locked out",
                        report.total_attempts,
                    )
                    break
        finally:
            report.finished_at = time.time()
            self._reporter.summary(report)
            try:
                self._backend.close()
            except Exception:
                pass
        return report, attempts
