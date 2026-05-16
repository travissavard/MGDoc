from __future__ import annotations

import json
import os
import stat
from pathlib import Path
from typing import Any

from .. import paths

KEYRING_SERVICE = "mgdoc"


class TokenStoreError(RuntimeError):
    pass


class TokenStore:
    """Secret Service backed token storage with a 0600 file fallback."""

    def __init__(self, fallback_path: Path | None = None) -> None:
        self.fallback_path = fallback_path or paths.fallback_token_file()
        self._keyring = None if os.environ.get("MGDOC_DISABLE_KEYRING") == "1" else self._load_keyring()
        self.used_fallback = self._keyring is None

    def get(self, provider_id: str) -> dict[str, Any] | None:
        if self._keyring is not None:
            raw = self._keyring.get_password(KEYRING_SERVICE, provider_id)
            if raw:
                return json.loads(raw)
        return self._read_fallback().get(provider_id)

    def set(self, provider_id: str, token: dict[str, Any]) -> None:
        encoded = json.dumps(token, sort_keys=True)
        if self._keyring is not None:
            try:
                self._keyring.set_password(KEYRING_SERVICE, provider_id, encoded)
                return
            except Exception:
                self.used_fallback = True
        data = self._read_fallback()
        data[provider_id] = token
        self._write_fallback(data)

    def delete(self, provider_id: str) -> None:
        if self._keyring is not None:
            try:
                self._keyring.delete_password(KEYRING_SERVICE, provider_id)
            except Exception:
                pass
        data = self._read_fallback()
        if provider_id in data:
            del data[provider_id]
            self._write_fallback(data)

    def purge(self) -> None:
        for provider_id in ("google", "microsoft"):
            self.delete(provider_id)
        if self.fallback_path.exists():
            self.fallback_path.unlink()

    def _read_fallback(self) -> dict[str, dict[str, Any]]:
        if not self.fallback_path.exists():
            return {}
        mode = stat.S_IMODE(self.fallback_path.stat().st_mode)
        if mode & 0o077:
            raise TokenStoreError(f"fallback token file is too permissive: {self.fallback_path}")
        return json.loads(self.fallback_path.read_text(encoding="utf-8") or "{}")

    def _write_fallback(self, data: dict[str, dict[str, Any]]) -> None:
        self.fallback_path.parent.mkdir(parents=True, exist_ok=True)
        os.chmod(self.fallback_path.parent, 0o700)
        if not self.fallback_path.exists():
            self.fallback_path.touch(mode=0o600)
        self.fallback_path.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")
        os.chmod(self.fallback_path, 0o600)

    @staticmethod
    def _load_keyring():
        try:
            import keyring  # type: ignore

            return keyring
        except Exception:
            return None
