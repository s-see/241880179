"""Credential manager with dual storage: keyring + .env."""
import os
from pathlib import Path
from typing import Optional

import keyring
from dotenv import load_dotenv

from agentos.config import KEYRING_SERVICE, KEYRING_USERNAME, ENV_KEY_NAME


def _mask(key: str) -> str:
    if len(key) <= 8:
        return "****"
    return key[:3] + "****" + key[-4:]


class CredentialManager:
    def __init__(self, env_path: str = ".env", keyring_backend=None):
        self.env_path = Path(env_path)
        self.keyring_backend = keyring_backend or keyring

    def _validate(self, key: str) -> bool:
        return key.startswith("sk-") and len(key) >= 20

    def setup(self, key: str):
        if not self._validate(key):
            raise ValueError("Invalid API key format: must start with 'sk-' and be at least 20 chars")
        self.keyring_backend.set_password(KEYRING_SERVICE, KEYRING_USERNAME, key)
        self._write_env(key)

    def _write_env(self, key: str):
        self.env_path.parent.mkdir(parents=True, exist_ok=True)
        lines = []
        if self.env_path.exists():
            with open(self.env_path) as f:
                lines = [l for l in f.readlines() if not l.startswith(f"{ENV_KEY_NAME}=")]
        lines.append(f"{ENV_KEY_NAME}={key}\n")
        with open(self.env_path, "w") as f:
            f.writelines(lines)
        try:
            os.chmod(self.env_path, 0o600)
        except OSError:
            pass  # Windows may not support chmod

    def status(self) -> str:
        key = self.keyring_backend.get_password(KEYRING_SERVICE, KEYRING_USERNAME)
        if key:
            return f"OpenAI API Key: configured ({_mask(key)})"
        if self.env_path.exists():
            load_dotenv(self.env_path, override=True)
            key = os.environ.get(ENV_KEY_NAME)
            if key:
                return f"OpenAI API Key: configured ({_mask(key)}) [env-only, recommend migrate to keyring]"
        return "OpenAI API Key: not_configured"

    def update(self, old_key: str, new_key: str):
        current = self.get_key()
        if current != old_key:
            raise ValueError("Old key does not match current key")
        if not self._validate(new_key):
            raise ValueError("Invalid new key format")
        self.setup(new_key)

    def clear(self):
        try:
            self.keyring_backend.delete_password(KEYRING_SERVICE, KEYRING_USERNAME)
        except Exception:
            pass
        if self.env_path.exists():
            with open(self.env_path) as f:
                lines = [l for l in f.readlines() if not l.startswith(f"{ENV_KEY_NAME}=")]
            with open(self.env_path, "w") as f:
                f.writelines(lines)

    def get_key(self) -> Optional[str]:
        key = self.keyring_backend.get_password(KEYRING_SERVICE, KEYRING_USERNAME)
        if key:
            return key
        if self.env_path.exists():
            load_dotenv(self.env_path, override=True)
            return os.environ.get(ENV_KEY_NAME)
        return None
