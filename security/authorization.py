"""Authorization gate.

Before any attempts run, the operator must affirm they are authorized to test
the target. This is a deliberate, non-bypassable checkpoint: the controller
refuses to proceed unless authorization is confirmed. It is a safeguard, not a
substitute for actually having permission.
"""

from __future__ import annotations

from typing import Callable

from core.exceptions import AuthorizationError

CONFIRM_PROMPT = (
    "Confirm you are authorized to test this target. Type 'yes' to proceed: "
)

BANNER = (
    "This tool performs authentication attempts against a target you specify.\n"
    "Only use it against systems you own or have explicit, written permission\n"
    "to test. Unauthorized access attempts may be illegal."
)


def confirm_authorization(
    *,
    required: bool,
    preconfirmed: bool = False,
    prompt: Callable[[str], str] | None = None,
) -> None:
    """Ensure authorization has been affirmed, or raise.

    Args:
        required: If the config requires confirmation. When ``False``, the gate
            is a no-op (the operator turned it off deliberately).
        preconfirmed: Set when a non-interactive caller has already asserted
            authorization (e.g. an explicit CLI flag). Skips the prompt.
        prompt: Interactive prompt function (defaults to ``input``). Called only
            when confirmation is required and not pre-confirmed.

    Raises:
        AuthorizationError: if confirmation is required and not obtained.
    """
    if not required:
        return
    if preconfirmed:
        return

    ask = prompt or input
    try:
        answer = ask(CONFIRM_PROMPT)
    except (EOFError, KeyboardInterrupt) as exc:
        raise AuthorizationError("authorization not confirmed") from exc

    if answer.strip().lower() not in {"y", "yes"}:
        raise AuthorizationError("authorization not confirmed")
