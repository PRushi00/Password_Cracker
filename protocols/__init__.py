"""Protocol backend registry.

Maps a protocol name to a factory. ``mock`` drives the pipeline with no network
(dry-runs/tests); ``smb`` (impacket) and ``ssh`` (paramiko) are the live
backends. Adding a protocol is one registry entry plus a ``protocols/<name>/``
package implementing the same connector-seam shape.
"""

from __future__ import annotations

from typing import Callable, Dict

from core.exceptions import ConfigError
from protocols.base import AuthenticationBackend
from protocols.mock import MockBackend
from protocols.smb import SMBBackend
from protocols.ssh import SSHBackend

_REGISTRY: Dict[str, Callable[..., AuthenticationBackend]] = {
    "smb": SMBBackend,
    "ssh": SSHBackend,
    "mock": MockBackend,
}


def register_backend(
    name: str, factory: Callable[..., AuthenticationBackend]
) -> None:
    """Register a new protocol backend factory.

    This is the public extension point: third-party code can add a protocol by
    implementing :class:`~protocols.base.AuthenticationBackend` and calling
    this, without editing core. See ``docs/protocol-development.md``.
    """
    key = name.lower()
    if key in _REGISTRY:
        raise ConfigError(f"protocol '{key}' is already registered")
    _REGISTRY[key] = factory


def available_protocols() -> list[str]:
    return sorted(_REGISTRY)


def create_backend(name: str, **kwargs) -> AuthenticationBackend:
    try:
        factory = _REGISTRY[name.lower()]
    except KeyError:
        raise ConfigError(
            f"unknown protocol '{name}'. Available: {available_protocols()}"
        ) from None
    return factory(**kwargs)
