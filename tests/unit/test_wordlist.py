import os

import pytest

from core.exceptions import WordlistError
from core.wordlist import stream_candidates

FIXTURE = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), "fixtures", "wordlist.txt"
)


def test_skips_blank_and_whitespace_lines():
    got = list(stream_candidates(FIXTURE))
    # blank line and whitespace-only line are discarded; whitespace stripped
    assert "" not in got
    assert all(c == c.strip() for c in got)
    assert got == ["password", "letmein", "admin123", "letmein"]


def test_dedupe_off_by_default_keeps_duplicates():
    got = list(stream_candidates(FIXTURE))
    assert got.count("letmein") == 2


def test_dedupe_removes_duplicates():
    got = list(stream_candidates(FIXTURE, dedupe=True))
    assert got.count("letmein") == 1
    assert got == ["password", "letmein", "admin123"]


def test_missing_wordlist_raises():
    with pytest.raises(WordlistError):
        list(stream_candidates("/no/such/file.txt"))


def test_is_lazy(tmp_path):
    # A generator should not read the whole file eagerly.
    p = tmp_path / "wl.txt"
    p.write_text("a\nb\nc\n")
    gen = stream_candidates(str(p))
    assert next(gen) == "a"  # only first line consumed
