import pytest

from core.models import MASK, AttemptResult, AttemptStatus, Target, TestReport


def test_failure_result_carries_no_secret():
    r = AttemptResult(attempt_number=1, status=AttemptStatus.FAILURE, elapsed=0.1)
    assert not r.has_secret
    assert r.masked_password is None
    assert r.reveal_secret() is None
    assert "secret" not in r.to_public_dict()
    assert "password" not in r.to_public_dict()


def test_cannot_attach_secret_to_non_success():
    # Structural guarantee: failed attempts may not retain a credential.
    with pytest.raises(ValueError):
        AttemptResult(
            attempt_number=1,
            status=AttemptStatus.FAILURE,
            elapsed=0.1,
            _secret="hunter2",
        )


def test_success_result_masks_by_default_but_can_reveal():
    r = AttemptResult.success(attempt_number=5, elapsed=0.2, secret="hunter2")
    assert r.has_secret
    assert r.masked_password == MASK
    # Raw value never appears in repr or public dict.
    assert "hunter2" not in repr(r)
    assert "hunter2" not in str(r.to_public_dict())
    # Only an explicit reveal returns it.
    assert r.reveal_secret() == "hunter2"


def test_status_classification():
    assert AttemptStatus.SUCCESS.is_success
    assert not AttemptStatus.FAILURE.is_terminal_error
    assert AttemptStatus.TIMEOUT.is_terminal_error
    assert AttemptStatus.CONNECTION_ERROR.is_terminal_error


def test_report_public_dict_has_no_password():
    target = Target(host="10.0.0.1", protocol="mock", username="admin")
    report = TestReport(target=target, total_attempts=3)
    report.success = AttemptResult.success(3, 0.1, "hunter2")
    d = report.to_public_dict()
    assert "hunter2" not in str(d)
    assert d["status"] == "SUCCESS"
    assert d["success_attempt"] == 3
