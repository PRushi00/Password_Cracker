import pytest

from core.exceptions import ConfigError
from core.models import AttemptStatus, Target
from protocols import (
    available_protocols,
    create_backend,
    register_backend,
)
from protocols.base import AuthenticationBackend


class _DummyBackend(AuthenticationBackend):
    name = "dummy"

    def authenticate(self, target, username, password):
        return AttemptStatus.FAILURE


def test_builtin_protocols_present():
    assert set(available_protocols()) >= {"smb", "ssh", "mock"}


def test_register_new_protocol_without_touching_core():
    register_backend("dummy_proto", _DummyBackend)
    assert "dummy_proto" in available_protocols()
    backend = create_backend("dummy_proto")
    assert backend.authenticate(
        Target("h", "dummy_proto", "u"), "u", "p"
    ) is AttemptStatus.FAILURE


def test_register_duplicate_rejected():
    with pytest.raises(ConfigError):
        register_backend("smb", _DummyBackend)


def test_unknown_protocol_rejected():
    with pytest.raises(ConfigError):
        create_backend("nope-not-real")
