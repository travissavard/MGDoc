from __future__ import annotations

import logging
import stat

import pytest

from mgdoc.audit import log_event
from mgdoc.auth import TokenStore


def test_fallback_token_file_created_0600(isolated_env):
    store = TokenStore()
    store.set("google", {"access_token": "secret-token", "refresh_token": "refresh-token"})
    mode = stat.S_IMODE(store.fallback_path.stat().st_mode)
    assert mode == 0o600
    assert store.get("google")["access_token"] == "secret-token"


def test_permissive_fallback_token_file_is_rejected(isolated_env):
    store = TokenStore()
    store.fallback_path.parent.mkdir(parents=True)
    store.fallback_path.write_text("{}", encoding="utf-8")
    store.fallback_path.chmod(0o644)
    with pytest.raises(RuntimeError, match="too permissive"):
        store.get("google")


def test_logs_redact_tokens_and_do_not_log_file_contents(isolated_env):
    logger = logging.getLogger("mgdoc.audit")
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()

    access_value = "audit-test-access-value"
    refresh_value = "audit-test-refresh-value"
    log_event(
        "provider_response",
        **{
            "access_token": access_value,
            "refresh_token": refresh_value,
        },
        file_name="sample.docx",
        file_contents="not-secret-but-content",
    )
    log_text = (isolated_env / "logs" / "audit.log").read_text(encoding="utf-8")
    log_dir = isolated_env / "logs"
    log_path = log_dir / "audit.log"
    assert stat.S_IMODE(log_dir.stat().st_mode) == 0o700
    assert stat.S_IMODE(log_path.stat().st_mode) == 0o600
    assert access_value not in log_text
    assert refresh_value not in log_text
    assert "not-secret-but-content" not in log_text
    assert "<redacted>" in log_text
    assert "sample.docx" in log_text
