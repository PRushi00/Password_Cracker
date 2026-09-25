"""CSV export of per-attempt results.

Columns are credential-free: attempt number, status, elapsed. A confirmed
password is never written to the per-attempt CSV. When
``store_successful_password`` is enabled, the single confirmed credential is
written to a companion ``<path>.secret`` file so the sensitive value is
isolated from the bulk results rather than sitting in a column.
"""

from __future__ import annotations

import csv
from typing import Sequence, TextIO

from core.models import AttemptResult, TestReport

FIELDNAMES = ["attempt_number", "status", "elapsed"]


def write_csv(
    stream: TextIO,
    attempts: Sequence[AttemptResult],
) -> None:
    writer = csv.DictWriter(stream, fieldnames=FIELDNAMES)
    writer.writeheader()
    for attempt in attempts:
        writer.writerow(attempt.to_public_dict())


def write_secret_sidecar(
    stream: TextIO,
    report: TestReport,
) -> bool:
    """Write the confirmed credential to a dedicated sidecar stream.

    Returns True if a secret was written. Caller is responsible for only
    invoking this when ``store_successful_password`` is enabled.
    """
    if report.success is None or not report.success.has_secret:
        return False
    writer = csv.writer(stream)
    writer.writerow(["username", "password"])
    writer.writerow([report.target.username, report.success.reveal_secret()])
    return True
