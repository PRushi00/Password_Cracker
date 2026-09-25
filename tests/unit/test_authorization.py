import pytest

from core.exceptions import AuthorizationError
from security import authorization


def test_gate_noop_when_not_required():
    # Should not raise, should not prompt.
    authorization.confirm_authorization(required=False, prompt=_boom)


def test_gate_passes_when_preconfirmed():
    authorization.confirm_authorization(
        required=True, preconfirmed=True, prompt=_boom
    )


def test_gate_accepts_yes():
    authorization.confirm_authorization(required=True, prompt=lambda _: "yes")
    authorization.confirm_authorization(required=True, prompt=lambda _: "Y")


def test_gate_rejects_anything_else():
    for answer in ["", "n", "no", "sure", "maybe"]:
        with pytest.raises(AuthorizationError):
            authorization.confirm_authorization(
                required=True, prompt=lambda _a, ans=answer: ans
            )


def test_gate_rejects_eof():
    def eof(_):
        raise EOFError

    with pytest.raises(AuthorizationError):
        authorization.confirm_authorization(required=True, prompt=eof)


def _boom(_):
    raise AssertionError("prompt should not have been called")
