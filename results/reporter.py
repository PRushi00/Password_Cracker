"""Terminal reporting.

Renders per-attempt progress and the final summary block. The password is
always masked here regardless of configuration — the terminal is a shared,
scrollback-retaining surface, so a confirmed credential is only ever written
to an export file (and only when explicitly enabled).
"""

from __future__ import annotations

from typing import TextIO

from core.models import AttemptResult, TestReport

_RULE = "=" * 42


class TerminalReporter:
    def __init__(self, stream: TextIO, *, show_attempts: bool = True) -> None:
        self._stream = stream
        self._show_attempts = show_attempts

    def on_attempt(self, result: AttemptResult) -> None:
        if not self._show_attempts:
            return
        mask = result.masked_password or ""
        suffix = f" [{mask}]" if mask else ""
        self._write(
            f"[ATTEMPT {result.attempt_number}]{suffix} -> {result.status.value}"
        )

    def summary(self, report: TestReport) -> None:
        self._write("")
        self._write(_RULE)
        self._write(f"STATUS       : {report.status.value}")
        self._write(f"TARGET       : {report.target.host}")
        self._write(f"PROTOCOL     : {report.target.protocol}")
        self._write(f"USERNAME     : {report.target.username}")
        if report.success is not None:
            # Masked in the terminal, always.
            self._write(f"PASSWORD     : {report.success.masked_password}")
        self._write(f"ATTEMPTS     : {report.total_attempts}")
        self._write(f"ELAPSED      : {report.elapsed:.2f}s")
        if report.halt_reason:
            self._write(f"REASON       : {report.halt_reason}")
        self._write(_RULE)

    def _write(self, line: str) -> None:
        self._stream.write(line + "\n")
