"""Controller-level operational-safety: halt on lockout (M2-C #7)."""

import io

from core.config import Config
from core.controller import Controller, RunRequest
from core.models import AttemptStatus
from protocols.smb.authenticator import SMBBackend
from protocols.smb.fake import FakeSmbConnector
from results.reporter import TerminalReporter


def _wordlist(tmp_path, lines):
    p = tmp_path / "wl.txt"
    p.write_text("\n".join(lines) + "\n")
    return str(p)


def test_run_halts_on_lockout(tmp_path):
    # Third candidate triggers a lockout; the run must stop there and report it.
    conn = FakeSmbConnector(locked_passwords=["boom"])
    backend = SMBBackend(conn, connect_timeout=1, auth_timeout=1)
    cfg = Config(protocol="smb")
    out = io.StringIO()
    ctrl = Controller(cfg, backend, TerminalReporter(out, show_attempts=True))

    wl = _wordlist(tmp_path, ["a", "b", "boom", "c", "d"])
    report, attempts = ctrl.run(
        RunRequest(host="10.0.0.5", username="admin", wordlist=wl)
    )

    assert report.status is AttemptStatus.LOCKED_OUT
    assert report.locked_out is True
    assert report.halt_reason and "lockout" in report.halt_reason.lower()
    assert report.total_attempts == 3  # stopped at the lockout, c/d untried
    assert conn.attempts == 3
    assert conn.balanced  # sessions still cleaned up
    # Reason is surfaced to the terminal.
    assert "REASON" in out.getvalue()


def test_public_dict_reports_lockout(tmp_path):
    conn = FakeSmbConnector(locked_passwords=["x"])
    backend = SMBBackend(conn, connect_timeout=1, auth_timeout=1)
    cfg = Config(protocol="smb")
    ctrl = Controller(cfg, backend, TerminalReporter(io.StringIO()))
    wl = _wordlist(tmp_path, ["x"])
    report, _ = ctrl.run(
        RunRequest(host="10.0.0.5", username="admin", wordlist=wl)
    )
    d = report.to_public_dict()
    assert d["status"] == "LOCKED_OUT"
    assert d["halt_reason"]
