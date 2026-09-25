"""Helpers for handling secret values safely."""

from __future__ import annotations

from core.models import MASK


def mask(value: str | None) -> str:
    """Return a fixed-width mask for any non-empty secret.

    The mask is a constant width so its length never leaks the real one.
    """
    if not value:
        return ""
    return MASK
