"""JSON export.

Only public, credential-free attempt data is written. The confirmed password
is included solely when ``store_successful_password`` is enabled, and only for
the single successful attempt. Failed candidates never contribute a password.
"""

from __future__ import annotations

import json
from typing import Sequence, TextIO

from core.models import AttemptResult, TestReport


def build_payload(
    report: TestReport,
    attempts: Sequence[AttemptResult],
    *,
    store_successful_password: bool,
) -> dict:
    payload = report.to_public_dict()
    payload["attempts"] = [a.to_public_dict() for a in attempts]

    if (
        store_successful_password
        and report.success is not None
        and report.success.has_secret
    ):
        payload["successful_password"] = report.success.reveal_secret()

    return payload


def write_json(
    stream: TextIO,
    report: TestReport,
    attempts: Sequence[AttemptResult],
    *,
    store_successful_password: bool,
    indent: int = 2,
) -> None:
    payload = build_payload(
        report, attempts, store_successful_password=store_successful_password
    )
    json.dump(payload, stream, indent=indent)
    stream.write("\n")
