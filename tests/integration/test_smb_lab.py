"""M2-B integration tests against a live, authorized, isolated SMB lab.

These verify that the real impacket-backed connector actually classifies
success and failure correctly against a running SMB service — rather than
merely trusting the code.

Opt-in and self-skipping. They run only when:
  * impacket is importable, and
  * the lab env vars are set, and
  * the lab port is reachable.

Configure via environment (see tests/fixtures/lab.env.example):
  SMB_LAB_HOST   (default 127.0.0.1)
  SMB_LAB_PORT   (default 445)
  SMB_LAB_USER   (required)
  SMB_LAB_VALID  (required: the known-valid password)
  SMB_LAB_INVALID(optional: a known-invalid password)

Never point these at a host you are not authorized to test.
"""

from __future__ import annotations

import io
import os
import socket

import pytest

from core.config import Config
from core.controller import Controller, RunRequest
from core.models import AttemptStatus, Target
from results.reporter import TerminalReporter

pytestmark = pytest.mark.integration

HOST = os.environ.get("SMB_LAB_HOST", "127.0.0.1")
PORT = int(os.environ.get("SMB_LAB_PORT", "445"))
USER = os.environ.get("SMB_LAB_USER")
VALID = os.environ.get("SMB_LAB_VALID")
INVALID = os.environ.get("SMB_LAB_INVALID", "almost-certainly-not-the-password")


def _port_open(host: str, port: int, timeout: float = 3.0) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _requirements_met() -> tuple[bool, str]:
    try:
        import impacket  # noqa: F401
    except ImportError:
        return False, "impacket not installed"
    if not (USER and VALID):
        return False, "SMB_LAB_USER / SMB_LAB_VALID not set"
    if not _port_open(HOST, PORT):
        return False, f"lab SMB port {HOST}:{PORT} not reachable"
    return True, ""


_ok, _why = _requirements_met()
pytestmark = [pytest.mark.integration, pytest.mark.skipif(not _ok, reason=_why)]


def _backend():
    from protocols.smb.authenticator import SMBBackend
    from protocols.smb.impacket_connector import ImpacketConnector

    return SMBBackend(
        ImpacketConnector(), port=PORT, connect_timeout=5, auth_timeout=5
    )


def _target():
    return Target(host=HOST, protocol="smb", username=USER)


def test_valid_credential_is_success():
    assert _backend().authenticate(_target(), USER, VALID) is AttemptStatus.SUCCESS


def test_invalid_credential_is_failure():
    assert (
        _backend().authenticate(_target(), USER, INVALID) is AttemptStatus.FAILURE
    )


def test_connection_error_on_closed_port():
    from protocols.smb.authenticator import SMBBackend
    from protocols.smb.impacket_connector import ImpacketConnector

    backend = SMBBackend(
        ImpacketConnector(), port=1, connect_timeout=2, auth_timeout=2
    )
    status = backend.authenticate(_target(), USER, VALID)
    assert status in (AttemptStatus.CONNECTION_ERROR, AttemptStatus.TIMEOUT)


def test_full_pipeline_finds_credential_and_stops(tmp_path):
    wl = tmp_path / "wl.txt"
    wl.write_text("\n".join(["wrong1", "wrong2", VALID, "after"]) + "\n")

    cfg = Config(protocol="smb")
    cfg.timeouts.connection = 5
    cfg.timeouts.authentication = 5
    out = io.StringIO()
    ctrl = Controller(cfg, _backend(), TerminalReporter(out, show_attempts=True))

    report, attempts = ctrl.run(
        RunRequest(host=HOST, username=USER, wordlist=str(wl))
    )

    assert report.status is AttemptStatus.SUCCESS
    assert report.total_attempts == 3  # stopped at the valid candidate
    assert report.success.reveal_secret() == VALID
    # Terminal never shows the real password.
    assert VALID not in out.getvalue()
    assert "********" in out.getvalue()
