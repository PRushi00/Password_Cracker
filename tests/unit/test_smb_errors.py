import pytest

from core.models import AttemptStatus
from protocols.smb import errors


@pytest.mark.parametrize(
    "code,expected",
    [
        (errors.STATUS_SUCCESS, AttemptStatus.SUCCESS),
        (errors.STATUS_LOGON_FAILURE, AttemptStatus.FAILURE),
        (errors.STATUS_NO_SUCH_USER, AttemptStatus.FAILURE),
        (errors.STATUS_WRONG_PASSWORD, AttemptStatus.FAILURE),
        (errors.STATUS_ACCOUNT_LOCKED_OUT, AttemptStatus.LOCKED_OUT),
        (errors.STATUS_PASSWORD_EXPIRED, AttemptStatus.AUTHENTICATION_ERROR),
        (errors.STATUS_PASSWORD_MUST_CHANGE, AttemptStatus.AUTHENTICATION_ERROR),
        (errors.STATUS_ACCOUNT_RESTRICTION, AttemptStatus.AUTHENTICATION_ERROR),
        (errors.STATUS_ACCOUNT_DISABLED, AttemptStatus.AUTHENTICATION_ERROR),
        (errors.STATUS_ACCESS_DENIED, AttemptStatus.AUTHENTICATION_ERROR),
        (0xDEADBEEF, AttemptStatus.AUTHENTICATION_ERROR),  # unknown code
    ],
)
def test_classify_nt_status(code, expected):
    assert errors.classify_nt_status(code) is expected


def test_nt_status_name_known_and_unknown():
    assert errors.nt_status_name(errors.STATUS_LOGON_FAILURE) == "STATUS_LOGON_FAILURE"
    assert errors.nt_status_name(0xDEADBEEF) == "0xDEADBEEF"


def test_classify_exception():
    assert errors.classify_exception(errors.SmbTimeout()) is AttemptStatus.TIMEOUT
    assert (
        errors.classify_exception(errors.SmbConnectError())
        is AttemptStatus.CONNECTION_ERROR
    )
    assert (
        errors.classify_exception(errors.SmbAuthFailed(errors.STATUS_LOGON_FAILURE))
        is AttemptStatus.FAILURE
    )
    assert (
        errors.classify_exception(
            errors.SmbAuthFailed(errors.STATUS_ACCOUNT_LOCKED_OUT)
        )
        is AttemptStatus.LOCKED_OUT
    )
    # Unknown exception is contained as a connection error.
    assert (
        errors.classify_exception(RuntimeError("boom"))
        is AttemptStatus.CONNECTION_ERROR
    )


def test_authfailed_carries_status_and_name():
    exc = errors.SmbAuthFailed(errors.STATUS_ACCOUNT_LOCKED_OUT)
    assert exc.nt_status == errors.STATUS_ACCOUNT_LOCKED_OUT
    assert "LOCKED_OUT" in str(exc)
