"""Interactive mode: collect run parameters via prompts."""

from __future__ import annotations

from core.config import Config, with_overrides
from core.controller import RunRequest
from interface import terminal


def collect(config: Config) -> tuple[RunRequest, Config]:
    """Prompt for target/username/wordlist and operational parameters.

    Returns the run request and a config updated with any overrides. Does NOT
    perform the authorization confirmation — that is handled by the shared
    authorization gate after collection.
    """
    terminal.println("=== AUTHENTICATION TESTER ===")
    terminal.println("")
    terminal.println(f"Protocol: {config.protocol.upper()}")
    terminal.println("")

    host = terminal.prompt("Target IP")
    username = terminal.prompt("Username")
    wordlist = terminal.prompt("Wordlist")

    terminal.println("")
    concurrency = terminal.prompt_int("Concurrency", config.concurrency)
    conn_timeout = terminal.prompt_int(
        "Connection timeout", int(config.timeouts.connection)
    )
    auth_timeout = terminal.prompt_int(
        "Authentication timeout", int(config.timeouts.authentication)
    )
    terminal.println("")

    updated = with_overrides(config, concurrency=concurrency)
    updated.timeouts.connection = conn_timeout
    updated.timeouts.authentication = auth_timeout

    return RunRequest(host=host, username=username, wordlist=wordlist), updated
