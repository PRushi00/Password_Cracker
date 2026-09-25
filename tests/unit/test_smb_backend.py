import pytest

from core.exceptions import BackendError, TargetError
from core.models import AttemptStatus, Target
from protocols.smb import errors
from protocols.smb.authenticator import SMBBackend
from protocols.smb.fake import FakeSmbConnector
from protocols.smb.impacket_connector import ImpacketConnector

TARGET = Target(host="10.0.0.5", protocol="smb", username="admin")


def _backend(connector):
    return SMBBackend(connector, connect_timeout=1, auth_timeout=1)


def test_success():
    conn = FakeSmbConnector(valid_passwords=["letmein"])
    backend = _backend(conn)
    assert backend.authenticate(TARGET, "admin", "letmein") is AttemptStatus.SUCCESS


def test_failure():
    conn = FakeSmbConnector(valid_passwords=["letmein"])
    backend = _backend(conn)
    assert backend.authenticate(TARGET, "admin", "nope") is AttemptStatus.FAILURE


def test_lockout():
    conn = FakeSmbConnector(locked_passwords=["x"])
    backend = _backend(conn)
    assert backend.authenticate(TARGET, "admin", "x") is AttemptStatus.LOCKED_OUT


def test_valid_but_blocked_maps_to_auth_error():
    conn = FakeSmbConnector(blocked={"pw": errors.STATUS_PASSWORD_MUST_CHANGE})
    backend = _backend(conn)
    assert (
        backend.authenticate(TARGET, "admin", "pw")
        is AttemptStatus.AUTHENTICATION_ERROR
    )


def test_connection_refused():
    conn = FakeSmbConnector(refuse=True)
    backend = _backend(conn)
    assert (
        backend.authenticate(TARGET, "admin", "x")
        is AttemptStatus.CONNECTION_ERROR
    )


def test_timeout():
    conn = FakeSmbConnector(timeout_after=0.0)
    backend = _backend(conn)
    assert backend.authenticate(TARGET, "admin", "x") is AttemptStatus.TIMEOUT


def test_unexpected_library_error_is_contained():
    conn = FakeSmbConnector(raise_unexpected=True)
    backend = _backend(conn)
    assert (
        backend.authenticate(TARGET, "admin", "x")
        is AttemptStatus.CONNECTION_ERROR
    )


def test_connection_lifecycle_is_balanced_on_all_paths():
    # A mix of success, failure, lockout, blocked -> every opened session closed.
    conn = FakeSmbConnector(
        valid_passwords=["good"],
        locked_passwords=["locked"],
        blocked={"expired": errors.STATUS_PASSWORD_EXPIRED},
    )
    backend = _backend(conn)
    for pw in ["bad", "good", "locked", "expired", "bad2"]:
        backend.authenticate(TARGET, "admin", pw)
    assert conn.attempts == 5
    assert conn.balanced  # opened == closed, no leaked sessions


def test_validate_target_rejects_bad_port():
    conn = FakeSmbConnector()
    backend = SMBBackend(conn, port=70000)
    with pytest.raises(TargetError):
        backend.validate_target(TARGET)


def test_default_connector_is_impacket():
    # Constructing with no connector wires the live impacket adapter.
    backend = SMBBackend()
    assert isinstance(backend._connector, ImpacketConnector)


def test_validate_target_fails_fast_when_library_missing(monkeypatch):
    # If impacket cannot be loaded, validate_target must fail fast, not emit a
    # stream of misleading per-candidate errors.
    def boom():
        raise BackendError("impacket is not installed")

    conn = ImpacketConnector()
    monkeypatch.setattr(conn, "_load", staticmethod(boom))
    backend = SMBBackend(conn)
    with pytest.raises(BackendError):
        backend.validate_target(TARGET)
