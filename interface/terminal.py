"""Low-level terminal I/O primitives shared by the interface layer."""

from __future__ import annotations

import sys
from typing import TextIO


def println(text: str = "", *, stream: TextIO = sys.stdout) -> None:
    stream.write(text + "\n")


def prompt(label: str, default: str | None = None) -> str:
    """Prompt for a value, returning ``default`` on empty input."""
    suffix = f" [{default}]" if default is not None else ""
    value = input(f"{label}{suffix}: ").strip()
    if not value and default is not None:
        return default
    return value


def prompt_int(label: str, default: int) -> int:
    while True:
        raw = prompt(label, str(default))
        try:
            return int(raw)
        except ValueError:
            println(f"  '{raw}' is not a valid integer, try again.")
