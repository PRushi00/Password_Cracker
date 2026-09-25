import pytest

from core.exceptions import BackendError, TargetError
from core.models import AttemptStatus, Target
from protocols.ssh import errors
from protocols.ssh.authenticator import SSHBackend
from protocols.ssh.fake import FakeSshConnector
from protocols.ssh.paramiko_connector import ParamikoConnector

TARGET = Target(host="10.0.0.5", protocol="ssh", username="root")


def _backend(connector):
    return SSHBackend(connector, connect_timeout=1, auth_timeout=1)


def test_success():
    backend = _backend(FakeSshConnector(valid_passwords=["toor"]))
    assert backend.authenticate(TARGET, "root", "toor") is AttemptStatus.SUCCESS


def test_failure():
    backend = _backend(FakeSshConnector(valid_passwords=["toor"]))
    assert backend.authenticate(TARGET, "root", "nope") is AttemptStatus.FAILURE


def test_connection_refused():
    backend = _backend(FakeSshConnector(refuse=True))
    assert (
        backend.authenticate(TARGET, "root", "x") is AttemptStatus.CONNECTION_ERROR
    )


def test_timeout():
    backend = _backend(FakeSshConnector(timeout=True))
    assert backend.authenticate(TARGET, "root", "x") is AttemptStatus.TIMEOUT


def test_unexpected_error_contained():
    backend = _backend(FakeSshConnector(raise_unexpected=True))
    assert (
        backend.authenticate(TARGET, "root", "x") is AttemptStatus.CONNECTION_ERROR
    )


def test_lifecycle_balanced_on_all_paths():
    conn = FakeSshConnector(valid_passwords=["good"])
    backend = _backend(conn)
    for pw in ["bad", "good", "bad2"]:
        backend.authenticate(TARGET, "root", pw)
    assert conn.attempts == 3
    assert conn.balanced


def test_classify_exception():
    assert errors.classify_exception(errors.SshTimeout()) is AttemptStatus.TIMEOUT
    assert errors.classify_exception(errors.SshAuthFailed()) is AttemptStatus.FAILURE
    assert (
        errors.classify_exception(errors.SshConnectError())
        is AttemptStatus.CONNECTION_ERROR
    )
    assert (
        errors.classify_exception(RuntimeError("boom"))
        is AttemptStatus.CONNECTION_ERROR
    )


def test_validate_target_rejects_bad_port():
    backend = SSHBackend(FakeSshConnector(), port=0)
    with pytest.raises(TargetError):
        backend.validate_target(TARGET)


def test_default_connector_is_paramiko():
    assert isinstance(SSHBackend()._connector, ParamikoConnector)


def test_validate_target_fails_fast_when_library_missing(monkeypatch):
    def boom():
        raise BackendError("paramiko is not installed")

    conn = ParamikoConnector()
    monkeypatch.setattr(conn, "_load", staticmethod(boom))
    backend = SSHBackend(conn)
    with pytest.raises(BackendError):
        backend.validate_target(TARGET)
