"""Configuration model and loader.

Loads ``config/default.yaml`` (or a supplied path), then lets the CLI overlay
individual values. The typed :class:`Config` object is what the controller
consumes, so the rest of the app never pokes at raw dicts.

PyYAML is used when available; if it is not installed the built-in defaults
below still apply, so the tool runs without the optional dependency.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field, replace
from typing import Any

from core.exceptions import ConfigError

DEFAULT_PATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), "config", "default.yaml"
)


@dataclass
class Timeouts:
    connection: float = 5.0
    authentication: float = 5.0


@dataclass
class Behavior:
    stop_on_success: bool = True
    show_attempts: bool = True


@dataclass
class Security:
    require_authorization_confirmation: bool = True
    mask_password_terminal: bool = True
    # Operational-safety guardrail: only run from an activated removable-media
    # deployment. A soft control (editable source), not a security boundary.
    require_removable_media: bool = True
    # Refuse to persist a confirmed credential to a filesystem that cannot
    # enforce 0600 (e.g. exFAT/FAT/NTFS on a USB). Use an encrypted volume.
    allow_credential_store_on_unsafe_fs: bool = False


@dataclass
class Output:
    json: bool = False
    csv: bool = False
    store_successful_password: bool = False
    json_path: str = "results.json"
    csv_path: str = "results.csv"


@dataclass
class Config:
    protocol: str = "smb"
    concurrency: int = 1
    timeouts: Timeouts = field(default_factory=Timeouts)
    behavior: Behavior = field(default_factory=Behavior)
    security: Security = field(default_factory=Security)
    output: Output = field(default_factory=Output)

    def validate(self) -> None:
        if self.concurrency < 1:
            raise ConfigError("concurrency must be >= 1")
        if self.timeouts.connection <= 0 or self.timeouts.authentication <= 0:
            raise ConfigError("timeouts must be positive")


def _as_bool(value: Any, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def load_config(path: str | None = None) -> Config:
    """Load configuration from YAML, falling back to built-in defaults."""
    cfg = Config()
    path = path or DEFAULT_PATH

    raw: dict[str, Any] = {}
    if os.path.isfile(path):
        try:
            import yaml  # type: ignore
        except ImportError:
            yaml = None  # optional dependency
        if yaml is not None:
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    raw = yaml.safe_load(fh) or {}
            except Exception as exc:  # pragma: no cover
                raise ConfigError(
                    f"could not parse config {path}: {exc}"
                ) from exc

    if not isinstance(raw, dict):
        raise ConfigError("config root must be a mapping")

    cfg.protocol = raw.get("protocol", cfg.protocol)
    cfg.concurrency = int(raw.get("concurrency", cfg.concurrency))

    t = raw.get("timeouts", {}) or {}
    cfg.timeouts = Timeouts(
        connection=float(t.get("connection", cfg.timeouts.connection)),
        authentication=float(
            t.get("authentication", cfg.timeouts.authentication)
        ),
    )

    b = raw.get("behavior", {}) or {}
    cfg.behavior = Behavior(
        stop_on_success=_as_bool(
            b.get("stop_on_success"), cfg.behavior.stop_on_success
        ),
        show_attempts=_as_bool(
            b.get("show_attempts"), cfg.behavior.show_attempts
        ),
    )

    s = raw.get("security", {}) or {}
    cfg.security = Security(
        require_authorization_confirmation=_as_bool(
            s.get("require_authorization_confirmation"),
            cfg.security.require_authorization_confirmation,
        ),
        mask_password_terminal=_as_bool(
            s.get("mask_password_terminal"),
            cfg.security.mask_password_terminal,
        ),
        require_removable_media=_as_bool(
            s.get("require_removable_media"),
            cfg.security.require_removable_media,
        ),
        allow_credential_store_on_unsafe_fs=_as_bool(
            s.get("allow_credential_store_on_unsafe_fs"),
            cfg.security.allow_credential_store_on_unsafe_fs,
        ),
    )

    o = raw.get("output", {}) or {}
    cfg.output = Output(
        json=_as_bool(o.get("json"), cfg.output.json),
        csv=_as_bool(o.get("csv"), cfg.output.csv),
        store_successful_password=_as_bool(
            o.get("store_successful_password"),
            cfg.output.store_successful_password,
        ),
        json_path=o.get("json_path", cfg.output.json_path),
        csv_path=o.get("csv_path", cfg.output.csv_path),
    )

    cfg.validate()
    return cfg


def with_overrides(cfg: Config, **overrides: Any) -> Config:
    """Return a copy of ``cfg`` with top-level fields replaced (ignores None)."""
    clean = {k: v for k, v in overrides.items() if v is not None}
    new = replace(cfg, **clean)
    new.validate()
    return new
