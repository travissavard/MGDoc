from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from typing import Any

from . import paths

SENSITIVE_KEY_PARTS = ("token", "secret", "authorization", "password", "refresh", "access", "content")


def log_event(event: str, **data: Any) -> None:
    logger = logging.getLogger("mgdoc.audit")
    if not logger.handlers:
        _configure_logger(logger)
    logger.info(json.dumps({"event": event, "data": redact(data)}, sort_keys=True))


def redact(value: Any) -> Any:
    if isinstance(value, dict):
        clean: dict[str, Any] = {}
        for key, item in value.items():
            if any(part in key.lower() for part in SENSITIVE_KEY_PARTS):
                clean[key] = "<redacted>"
            else:
                clean[key] = redact(item)
        return clean
    if isinstance(value, list):
        return [redact(item) for item in value]
    if isinstance(value, tuple):
        return tuple(redact(item) for item in value)
    return value


def _configure_logger(logger: logging.Logger) -> None:
    paths.log_dir().mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(paths.log_dir(), 0o700)
    log_path = paths.log_dir() / "audit.log"
    if not log_path.exists():
        fd = os.open(log_path, os.O_CREAT | os.O_WRONLY | os.O_APPEND, 0o600)
        os.close(fd)
    else:
        os.chmod(log_path, 0o600)
    handler = logging.FileHandler(log_path, encoding="utf-8")
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    timestamp = datetime.now(timezone.utc).isoformat()
    logger.info(json.dumps({"event": "audit_logger_ready", "timestamp": timestamp}))
