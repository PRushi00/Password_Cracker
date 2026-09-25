"""Exception hierarchy for the auth-tester tool.

All application-specific errors derive from ``AuthTesterError`` so callers can
catch the whole family with a single ``except`` while still being able to
distinguish specific failure classes.
"""

from __future__ import annotations


class AuthTesterError(Exception):
    """Base class for every error raised by this application."""


class ConfigError(AuthTesterError):
    """Raised when configuration is missing, malformed, or invalid."""


class AuthorizationError(AuthTesterError):
    """Raised when the operator has not confirmed authorized testing."""


class TargetError(AuthTesterError):
    """Raised when a target (IP/host) is malformed or unusable."""


class WordlistError(AuthTesterError):
    """Raised when a wordlist is missing or cannot be read."""


class BackendError(AuthTesterError):
    """Raised when a protocol backend fails in an unexpected way.

    This is distinct from an *authentication* failure: a backend error means
    the attempt could not be completed (misconfiguration, unsupported feature,
    library fault), whereas an authentication failure is a valid negative
    result.
    """


class DeploymentError(AuthTesterError):
    """Raised when the runtime deployment is not authorized.

    Examples: the copy is not an activated deployment, or it is not running
    from removable media. This is an operational-safety guardrail, not a
    tamper-proof security control.
    """
