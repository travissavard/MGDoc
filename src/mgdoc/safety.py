from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .documents import LocalDocument

SYSTEM_PATH_PREFIXES = (
    Path("/dev"),
    Path("/proc"),
    Path("/run"),
    Path("/sys"),
)


@dataclass(frozen=True)
class SafetyCheck:
    allowed: bool
    errors: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()


def validate_local_document(document: LocalDocument, config: dict[str, dict[str, Any]]) -> SafetyCheck:
    errors: list[str] = []
    warnings: list[str] = []
    path = document.path

    if not path.exists():
        errors.append(f"file does not exist: {path}")
    elif not path.is_file():
        errors.append(f"path is not a regular file: {path}")

    safety = config.get("safety", {})
    if safety.get("block_hidden_paths", True) and os.environ.get("MGDOC_ALLOW_HIDDEN") != "1":
        if is_hidden_path(path):
            errors.append("hidden paths are blocked by default")

    if safety.get("block_system_paths", True) and is_system_path(path):
        errors.append("system paths are blocked by default")

    warn_over_mb = int(safety.get("warn_over_mb", 25) or 0)
    if warn_over_mb > 0 and document.size_bytes > warn_over_mb * 1024 * 1024:
        warnings.append(f"file exceeds configured warning threshold: {warn_over_mb} MB")

    if "macro_enabled" in document.risk_flags:
        warnings.append("macro-enabled document; macros are not executed locally, but upload requires consent")

    return SafetyCheck(allowed=not errors, errors=tuple(errors), warnings=tuple(warnings))


def is_hidden_path(path: Path) -> bool:
    try:
        relative = path.resolve().relative_to(Path.home().resolve())
        parts = relative.parts
    except ValueError:
        parts = path.parts
    return any(part.startswith(".") and part not in (".", "..") for part in parts)


def is_system_path(path: Path) -> bool:
    resolved = path.resolve(strict=False)
    return any(resolved == prefix or prefix in resolved.parents for prefix in SYSTEM_PATH_PREFIXES)
