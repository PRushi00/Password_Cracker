"""Credential-export filesystem-safety gate + authorized-lab override.

Covers the interaction between an unsafe filesystem (one that cannot enforce
0600, e.g. exFAT/FAT/NTFS) and ``security.allow_credential_store_on_unsafe_fs``.

The behaviour under test lives in ``interface.cli._export``; we drive it with a
monkeypatched ``preserves_unix_perms`` so the cases are deterministic and need
no real USB. Failed candidates are structurally incapable of holding a secret,
so "failed credentials absent" is asserted directly on the output files.
"""

import json
import os

import pytest

from core.config import Config
from core.models import AttemptResult, AttemptStatus, Target, TestReport
from interface import cli

SECRET = "hunter2"          # the confirmed successful credential
FAILED = "wrongpass"        # a failed candidate; must never be persisted


def _report_with_success():
    target = Target(host="10.0.0.5", protocol="mock", username="admin")
    report = TestReport(target=target, total_attempts=2)
    report.success = AttemptResult.success(2, 0.10, SECRET)
    attempts = [
        AttemptResult(1, AttemptStatus.FAILURE, 0.10),  # holds no secret
        report.success,
    ]
    return report, attempts


def _cfg(tmp_path, *, allow_unsafe):
    cfg = Config(protocol="mock")
    cfg.output.json = True
    cfg.output.csv = True
    cfg.output.store_successful_password = True
    cfg.output.json_path = str(tmp_path / "out.json")
    cfg.output.csv_path = str(tmp_path / "out.csv")
    cfg.security.allow_credential_store_on_unsafe_fs = allow_unsafe
    return cfg


def _all_output_text(cfg):
    blob = ""
    for path in (
        cfg.output.json_path,
        cfg.output.csv_path,
        cfg.output.csv_path + ".secret",
    ):
        if os.path.exists(path):
            with open(path, encoding="utf-8") as fh:
                blob += fh.read()
    return blob


def _mark_fs(monkeypatch, *, safe):
    # _export calls media.preserves_unix_perms; patch it deterministically.
    monkeypatch.setattr(cli.media, "preserves_unix_perms", lambda _p: safe)


def _assert_secret_refused(cfg):
    text = _all_output_text(cfg)
    assert SECRET not in text                       # credential not persisted
    assert not os.path.exists(cfg.output.csv_path + ".secret")
    payload = json.loads(open(cfg.output.json_path, encoding="utf-8").read())
    assert "successful_password" not in payload      # json has no secret
    # Exports were still produced, just credential-free.
    assert os.path.exists(cfg.output.json_path)


# Case 1: unsafe filesystem + option missing (default) -> refused.
def test_case1_unsafe_fs_option_missing_refuses(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path, allow_unsafe=False)  # matches "missing" (default False)
    _mark_fs(monkeypatch, safe=False)
    report, attempts = _report_with_success()
    cli._export(cfg, report, attempts)
    _assert_secret_refused(cfg)


# Case 2: unsafe filesystem + option explicitly false -> refused.
def test_case2_unsafe_fs_option_false_refuses(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path, allow_unsafe=False)
    _mark_fs(monkeypatch, safe=False)
    report, attempts = _report_with_success()
    cli._export(cfg, report, attempts)
    _assert_secret_refused(cfg)


# Case 3: unsafe filesystem + option true -> stores ONLY the success credential.
def test_case3_unsafe_fs_option_true_stores_only_success(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path, allow_unsafe=True)
    _mark_fs(monkeypatch, safe=False)
    report, attempts = _report_with_success()
    cli._export(cfg, report, attempts)

    # Success credential is stored (json field + isolated .secret sidecar).
    payload = json.loads(open(cfg.output.json_path, encoding="utf-8").read())
    assert payload["successful_password"] == SECRET
    sidecar = cfg.output.csv_path + ".secret"
    assert os.path.exists(sidecar)
    assert SECRET in open(sidecar, encoding="utf-8").read()

    # Failed candidate is absent from every output; bulk CSV stays credential-free.
    assert FAILED not in _all_output_text(cfg)
    with open(cfg.output.csv_path, encoding="utf-8") as fh:
        assert SECRET not in fh.read()


# Case 4: safe filesystem -> existing behaviour (secret stored regardless of override).
def test_case4_safe_fs_stores_success(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path, allow_unsafe=False)  # override irrelevant on safe fs
    _mark_fs(monkeypatch, safe=True)
    report, attempts = _report_with_success()
    cli._export(cfg, report, attempts)

    payload = json.loads(open(cfg.output.json_path, encoding="utf-8").read())
    assert payload["successful_password"] == SECRET
    assert os.path.exists(cfg.output.csv_path + ".secret")
    assert FAILED not in _all_output_text(cfg)


# Guard remains: without store_successful_password, nothing is ever written even
# on a safe fs with the override enabled.
def test_no_store_flag_never_writes_secret(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path, allow_unsafe=True)
    cfg.output.store_successful_password = False
    _mark_fs(monkeypatch, safe=True)
    report, attempts = _report_with_success()
    cli._export(cfg, report, attempts)
    assert not os.path.exists(cfg.output.csv_path + ".secret")
    assert SECRET not in _all_output_text(cfg)
