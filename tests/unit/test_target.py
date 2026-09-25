import pytest

from core.controller import validate_host
from core.exceptions import TargetError


@pytest.mark.parametrize(
    "host",
    ["192.168.1.10", "10.0.0.1", "::1", "host.local", "server1"],
)
def test_accepts_valid_hosts(host):
    assert validate_host(host) == host


@pytest.mark.parametrize(
    "host",
    ["", "   ", "not a host", "300.300.300.300 evil", "-bad-.com"],
)
def test_rejects_malformed_hosts(host):
    with pytest.raises(TargetError):
        validate_host(host)


def test_strips_surrounding_whitespace():
    assert validate_host("  192.168.1.5  ") == "192.168.1.5"
