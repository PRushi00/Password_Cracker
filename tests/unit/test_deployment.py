"""Deployment/portability layer (M3): root detection, identity, guard, media."""

import os

import pytest

from core.exceptions import DeploymentError
from deployment import guard, identity, media
from deployment.paths import find_project_root

_MINIMAL_PYPROJECT = """\
[project]
name = "auth-tester"
version = "0.0.0"
[tool.auth_tester]
project_id = "test-project-id"
"""


def _fake_root(tmp_path):
    (tmp_path / "pyproject.toml").write_text(_MINIMAL_PYPROJECT)
    return str(tmp_path)


def test_find_project_root_locates_marker():
    root = find_project_root()
    assert os.path.isfile(os.path.join(root, "pyproject.toml"))


def test_project_identity_is_stable(tmp_path):
    root = _fake_root(tmp_path)
    ident = identity.load_project_identity(root)
    assert ident["project_id"] == "test-project-id"
    assert ident["name"] == "auth-tester"


def test_activate_deactivate_roundtrip(tmp_path):
    root = _fake_root(tmp_path)
    assert identity.load_deployment(root) is None  # not activated

    rec = identity.activate(root, note="unit")
    assert rec["active"] is True
    assert rec["deployment_id"]
    assert rec["project_id"] == "test-project-id"

    loaded = identity.load_deployment(root)
    assert loaded["deployment_id"] == rec["deployment_id"]

    # Re-activating yields a fresh deployment_id (distinct per deployment).
    rec2 = identity.activate(root)
    assert rec2["deployment_id"] != rec["deployment_id"]

    identity.deactivate(root)
    assert identity.load_deployment(root) is None


def test_local_disk_is_not_removable(tmp_path):
    ok, _reason = media.is_removable(str(tmp_path))
    assert ok is False


def test_local_disk_preserves_perms(tmp_path):
    # ext4/tmpfs on the test host should enforce 0600.
    assert media.preserves_unix_perms(str(tmp_path)) is True


def test_guard_bypass(monkeypatch):
    monkeypatch.setenv(guard.BYPASS_ENV, "1")
    status = guard.verify_deployment()
    assert status.bypassed is True


def test_guard_refuses_unactivated_copy(tmp_path, monkeypatch):
    monkeypatch.delenv(guard.BYPASS_ENV, raising=False)
    root = _fake_root(tmp_path)
    monkeypatch.setattr(guard, "find_project_root", lambda: root)
    with pytest.raises(DeploymentError):
        guard.verify_deployment(require_removable=True)


def test_guard_refuses_non_removable_even_when_activated(tmp_path, monkeypatch):
    monkeypatch.delenv(guard.BYPASS_ENV, raising=False)
    root = _fake_root(tmp_path)
    monkeypatch.setattr(guard, "find_project_root", lambda: root)
    identity.activate(root)  # activated, but tmp_path is local disk
    with pytest.raises(DeploymentError):
        guard.verify_deployment(require_removable=True)


def test_guard_allows_activated_when_removable_not_required(tmp_path, monkeypatch):
    monkeypatch.delenv(guard.BYPASS_ENV, raising=False)
    root = _fake_root(tmp_path)
    monkeypatch.setattr(guard, "find_project_root", lambda: root)
    identity.activate(root)
    status = guard.verify_deployment(require_removable=False)
    assert status.bypassed is False
    assert status.deployment_id
