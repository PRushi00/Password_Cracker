"""M2-D integration tests against a live, authorized, isolated SSH lab.

Verifies the real paramiko-backed connector classifies success/failure/
connection-error correctly against a running sshd, and that a full pipeline run
finds the credential and stops.

Opt-in and self-skipping (paramiko importable + lab env set + port reachable).
Configure via environment (see tests/fixtures/lab.env.example):
  SSH_LAB_HOST (default 127.0.0.1)
  SSH_LAB_PORT (default 22)
  SSH_LAB_USER (required)
  SSH_LAB_VALID (required)
  SSH_LAB_INVALID (optional)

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

HOST = os.environ.get("SSH_LAB_HOST", "127.0.0.1")
PORT = int(os.environ.get("SSH_LAB_PORT", "22"))
USER = os.environ.get("SSH_LAB_USER")
VALID = os.environ.get("SSH_LAB_VALID")
INVALID = os.environ.get("SSH_LAB_INVALID", "almost-certainly-not-the-password")


def _port_open(host: str, port: int, timeout: float = 3.0) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _requirements_met() -> tuple[bool, str]:
    try:
        import paramiko  # noqa: F401
    except ImportError:
        return False, "paramiko not installed"
    if not (USER and VALID):
        return False, "SSH_LAB_USER / SSH_LAB_VALID not set"
    if not _port_open(HOST, PORT):
        return False, f"lab SSH port {HOST}:{PORT} not reachable"
    return True, ""


_ok, _why = _requirements_met()
pytestmark = [pytest.mark.integration, pytest.mark.skipif(not _ok, reason=_why)]


def _backend(port=None):
    from protocols.ssh.authenticator import SSHBackend
    from protocols.ssh.paramiko_connector import ParamikoConnector

    return SSHBackend(
        ParamikoConnector(),
        port=port or PORT,
        connect_timeout=6,
        auth_timeout=6,
    )


def _target():
    return Target(host=HOST, protocol="ssh", username=USER)


def test_valid_credential_is_success():
    assert _backend().authenticate(_target(), USER, VALID) is AttemptStatus.SUCCESS


def test_invalid_credential_is_failure():
    assert (
        _backend().authenticate(_target(), USER, INVALID) is AttemptStatus.FAILURE
    )


def test_connection_error_on_closed_port():
    status = _backend(port=1).authenticate(_target(), USER, VALID)
    assert status in (AttemptStatus.CONNECTION_ERROR, AttemptStatus.TIMEOUT)


def test_full_pipeline_finds_credential_and_stops(tmp_path):
    wl = tmp_path / "wl.txt"
    wl.write_text("\n".join(["wrong1", "wrong2", VALID, "after"]) + "\n")

    cfg = Config(protocol="ssh")
    cfg.timeouts.connection = 6
    cfg.timeouts.authentication = 6
    out = io.StringIO()
    ctrl = Controller(cfg, _backend(), TerminalReporter(out, show_attempts=True))

    report, attempts = ctrl.run(
        RunRequest(host=HOST, username=USER, wordlist=str(wl))
    )

    assert report.status is AttemptStatus.SUCCESS
    assert report.total_attempts == 3
    assert report.success.reveal_secret() == VALID
    assert VALID not in out.getvalue()
    assert "********" in out.getvalue()
