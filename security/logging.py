"""Logging setup that never records credentials.

We only ever hand this logger public, credential-free data. As a belt-and-
braces measure, :class:`RedactingFilter` masks any registered secret substring
that might reach a log record, in case a value is ever passed in by mistake.
"""

from __future__ import annotations

import logging
import threading

from core.models import MASK

_LOGGER_NAME = "auth_tester"


class RedactingFilter(logging.Filter):
    """Replace any registered secret with a mask in log output."""

    def __init__(self) -> None:
        super().__init__()
        self._secrets: set[str] = set()
        self._lock = threading.Lock()

    def register(self, secret: str) -> None:
        if secret:
            with self._lock:
                self._secrets.add(secret)

    def clear(self) -> None:
        with self._lock:
            self._secrets.clear()

    def filter(self, record: logging.LogRecord) -> bool:
        with self._lock:
            secrets = tuple(self._secrets)  # snapshot; avoids iteration races
        if secrets:
            msg = record.getMessage()
            for secret in secrets:
                if secret in msg:
                    msg = msg.replace(secret, MASK)
            record.msg = msg
            record.args = ()
        return True


_redactor = RedactingFilter()


def get_logger(level: int = logging.INFO) -> logging.Logger:
    logger = logging.getLogger(_LOGGER_NAME)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(message)s")
        )
        logger.addHandler(handler)
        # Attach the redactor to the LOGGER (not just the handler) and stop
        # propagation, so a secret can never reach a root handler unredacted.
        logger.addFilter(_redactor)
        logger.propagate = False
    logger.setLevel(level)
    return logger


def register_secret(secret: str) -> None:
    """Register a secret to be redacted if it ever reaches a log record."""
    _redactor.register(secret)


def clear_secrets() -> None:
    """Forget all registered secrets (call once a run has fully completed)."""
    _redactor.clear()
