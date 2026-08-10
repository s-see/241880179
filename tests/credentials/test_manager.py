import tempfile, os
import pytest
from unittest.mock import patch, MagicMock
from agentos.credentials.manager import CredentialManager
from agentos.config import KEYRING_SERVICE, KEYRING_USERNAME, ENV_KEY_NAME

def _make_mgr(tmpdir):
    env_path = os.path.join(tmpdir, ".env")
    mgr = CredentialManager(env_path=env_path, keyring_backend=MagicMock())
    return mgr, env_path

def test_setup_writes_to_keyring_and_env():
    tmpdir = tempfile.mkdtemp()
    mgr, env_path = _make_mgr(tmpdir)
    mgr.setup("sk-test123456789012345678")
    assert mgr.keyring_backend.set_password.called
    with open(env_path) as f:
        assert "OPENAI_API_KEY=sk-test123456789012345678" in f.read()

def test_status_configured():
    tmpdir = tempfile.mkdtemp()
    mgr, env_path = _make_mgr(tmpdir)
    mgr.keyring_backend.get_password.return_value = "sk-test123456789012345678"
    status = mgr.status()
    assert "configured" in status
    assert "sk-" in status
    assert "****" in status
    assert "12345678" not in status  # no plaintext beyond mask

def test_status_not_configured():
    tmpdir = tempfile.mkdtemp()
    mgr, env_path = _make_mgr(tmpdir)
    mgr.keyring_backend.get_password.return_value = None
    status = mgr.status()
    assert "not_configured" in status

def test_clear_removes_from_both():
    tmpdir = tempfile.mkdtemp()
    mgr, env_path = _make_mgr(tmpdir)
    mgr.setup("sk-test123456789012345678")
    mgr.clear()
    assert mgr.keyring_backend.delete_password.called
    with open(env_path) as f:
        assert "OPENAI_API_KEY" not in f.read()

def test_get_key_prefers_keyring():
    tmpdir = tempfile.mkdtemp()
    mgr, env_path = _make_mgr(tmpdir)
    mgr.keyring_backend.get_password.return_value = "sk-from-keyring12345678"
    key = mgr.get_key()
    assert key == "sk-from-keyring12345678"

def test_get_key_falls_back_to_env():
    tmpdir = tempfile.mkdtemp()
    mgr, env_path = _make_mgr(tmpdir)
    mgr.keyring_backend.get_password.return_value = None
    mgr.setup("sk-from-env12345678901234")
    mgr.keyring_backend.get_password.return_value = None  # simulate keyring empty
    key = mgr.get_key()
    assert key == "sk-from-env12345678901234"

def test_setup_rejects_invalid_key():
    tmpdir = tempfile.mkdtemp()
    mgr, env_path = _make_mgr(tmpdir)
    import pytest
    with pytest.raises(ValueError):
        mgr.setup("invalid-key")
    assert not mgr.keyring_backend.set_password.called

def test_update_success_updates_both_stores():
    tmpdir = tempfile.mkdtemp()
    mgr, env_path = _make_mgr(tmpdir)
    old_key = "sk-oldkey12345678901234"
    new_key = "sk-newkey12345678901234"
    mgr.keyring_backend.get_password.return_value = old_key
    mgr.update(old_key, new_key)
    mgr.keyring_backend.set_password.assert_called_with(KEYRING_SERVICE, KEYRING_USERNAME, new_key)
    with open(env_path) as f:
        assert f"{ENV_KEY_NAME}={new_key}" in f.read()

def test_update_raises_on_old_key_mismatch():
    tmpdir = tempfile.mkdtemp()
    mgr, env_path = _make_mgr(tmpdir)
    mgr.keyring_backend.get_password.return_value = "sk-actual12345678901234"
    with pytest.raises(ValueError, match="Old key does not match"):
        mgr.update("sk-wrong123456789012345", "sk-newkey12345678901234")
    assert not mgr.keyring_backend.set_password.called

def test_update_raises_on_invalid_new_key():
    tmpdir = tempfile.mkdtemp()
    mgr, env_path = _make_mgr(tmpdir)
    old_key = "sk-oldkey12345678901234"
    mgr.keyring_backend.get_password.return_value = old_key
    with pytest.raises(ValueError, match="Invalid new key format"):
        mgr.update(old_key, "invalid-new-key")
    assert not mgr.keyring_backend.set_password.called
