"""End-to-end pipeline test using the mock backend (no network).

Exercises wordlist -> scheduler -> controller -> reporter -> exports with the
credential-safety invariants asserted on the real output files.
"""

import io
import json

from core.config import Config
from core.controller import Controller, RunRequest
from core.models import AttemptStatus
from protocols.mock import MockBackend
from results.reporter import TerminalReporter


def _wordlist(tmp_path, lines):
    p = tmp_path / "wl.txt"
    p.write_text("\n".join(lines) + "\n")
    return str(p)


def test_finds_valid_credential_and_stops(tmp_path):
    wl = _wordlist(tmp_path, ["wrong1", "wrong2", "letmein", "wrong3"])
    cfg = Config(protocol="mock")
    backend = MockBackend(valid_passwords=["letmein"])
    out = io.StringIO()
    reporter = TerminalReporter(out, show_attempts=True)
    ctrl = Controller(cfg, backend, reporter)

    report, attempts = ctrl.run(
        RunRequest(host="10.0.0.9", username="admin", wordlist=wl)
    )

    assert report.status is AttemptStatus.SUCCESS
    assert report.total_attempts == 3  # stopped at "letmein"
    assert report.success.reveal_secret() == "letmein"
    # Terminal output masks the password.
    assert "letmein" not in out.getvalue()
    assert "********" in out.getvalue()


def test_empty_password_lines_are_skipped(tmp_path):
    wl = _wordlist(tmp_path, ["", "   ", "onlyone"])
    cfg = Config(protocol="mock")
    backend = MockBackend(valid_passwords=[])
    ctrl = Controller(cfg, backend, TerminalReporter(io.StringIO()))
    report, attempts = ctrl.run(
        RunRequest(host="10.0.0.9", username="admin", wordlist=wl)
    )
    assert report.total_attempts == 1  # blanks discarded


def test_export_files_never_leak_failed_passwords(tmp_path):
    wl = _wordlist(tmp_path, ["bad", "letmein"])
    cfg = Config(protocol="mock")
    cfg.output.store_successful_password = False
    backend = MockBackend(valid_passwords=["letmein"])
    ctrl = Controller(cfg, backend, TerminalReporter(io.StringIO()))
    report, attempts = ctrl.run(
        RunRequest(host="10.0.0.9", username="admin", wordlist=wl)
    )

    from results import json_exporter

    buf = io.StringIO()
    json_exporter.write_json(
        buf, report, attempts, store_successful_password=False
    )
    text = buf.getvalue()
    assert "bad" not in text  # failed candidate not persisted
    assert "letmein" not in text  # success not persisted unless enabled
    payload = json.loads(text)
    assert payload["status"] == "SUCCESS"
