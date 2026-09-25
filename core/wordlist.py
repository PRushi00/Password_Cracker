"""Streaming wordlist reader.

Very large wordlists are common, so candidates are yielded lazily line by line
rather than loaded into memory. Blank / whitespace-only lines are discarded
(matching the prototype). Optional de-duplication is available but off by
default because tracking seen candidates reintroduces memory growth.
"""

from __future__ import annotations

import os
from typing import Iterator

from core.exceptions import WordlistError


def stream_candidates(
    path: str,
    *,
    strip: bool = True,
    dedupe: bool = False,
    encoding: str = "utf-8",
) -> Iterator[str]:
    """Yield non-empty candidates from ``path`` one at a time.

    Args:
        path: Path to the wordlist file.
        strip: Strip surrounding whitespace (incl. the trailing newline).
        dedupe: Skip candidates already yielded. Uses memory proportional to
            the number of *unique* candidates; leave off for huge lists.
        encoding: File text encoding.

    Raises:
        WordlistError: if the file is missing or cannot be read.
    """
    if not os.path.isfile(path):
        raise WordlistError(f"wordlist not found: {path}")

    seen: set[str] = set()
    try:
        with open(path, "r", encoding=encoding, errors="replace") as fh:
            for raw in fh:
                candidate = raw.strip() if strip else raw.rstrip("\n")
                if not candidate:
                    continue  # discard blank / whitespace-only lines
                if dedupe:
                    if candidate in seen:
                        continue
                    seen.add(candidate)
                yield candidate
    except OSError as exc:  # pragma: no cover - depends on FS state
        raise WordlistError(f"could not read wordlist {path}: {exc}") from exc
