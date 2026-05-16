from __future__ import annotations

import shutil
import sys
from dataclasses import dataclass
from typing import Any

from . import mime
from .auth import TokenStore


@dataclass(frozen=True)
class DoctorCheck:
    name: str
    status: str
    detail: str


def run_doctor(config: dict[str, dict[str, Any]], token_store: TokenStore | None = None) -> list[DoctorCheck]:
    token_store = token_store or TokenStore()
    checks: list[DoctorCheck] = [
        DoctorCheck("python", "ok", sys.version.split()[0]),
        _tool_check("xdg-open", "xdg-utils"),
        _tool_check("xdg-mime", "xdg-utils"),
        _tool_check("desktop-file-validate", "desktop-file-utils"),
        _tool_check("update-desktop-database", "desktop-file-utils"),
        _tool_check("update-mime-database", "shared-mime-info"),
        _optional_tool_check("pandoc", "recommended for Markdown/text conversion"),
        _optional_tool_check("libreoffice", "recommended for RTF/DOC conversion"),
        DoctorCheck("desktop-entry", "ok" if mime.desktop_file_exists() else "warn", "mgdoc.desktop available" if mime.desktop_file_exists() else "mgdoc.desktop not installed"),
        DoctorCheck("keyring", "ok" if not token_store.used_fallback else "warn", "Secret Service/keyring available" if not token_store.used_fallback else "using 0600 fallback token file"),
    ]
    checks.extend(_provider_checks(config, token_store))
    return checks


def format_checks(checks: list[DoctorCheck]) -> str:
    return "\n".join(f"{check.status.upper():5} {check.name}: {check.detail}" for check in checks)


def doctor_exit_code(checks: list[DoctorCheck]) -> int:
    return 1 if any(check.status == "fail" for check in checks) else 0


def _tool_check(command: str, package: str) -> DoctorCheck:
    path = shutil.which(command)
    if path:
        return DoctorCheck(command, "ok", path)
    return DoctorCheck(command, "fail", f"missing; install {package}")


def _optional_tool_check(command: str, detail: str) -> DoctorCheck:
    path = shutil.which(command)
    if path:
        return DoctorCheck(command, "ok", path)
    return DoctorCheck(command, "warn", f"missing; {detail}")


def _provider_checks(config: dict[str, dict[str, Any]], token_store: TokenStore) -> list[DoctorCheck]:
    google_config = config.get("google", {})
    microsoft_config = config.get("microsoft", {})
    google_ready = bool(google_config.get("client_id") and google_config.get("client_secret"))
    microsoft_ready = bool(microsoft_config.get("client_id"))
    return [
        DoctorCheck("google-config", "ok" if google_ready else "warn", "OAuth client configured" if google_ready else "set google.client_id and google.client_secret"),
        DoctorCheck("google-token", "ok" if token_store.get("google") else "warn", "token present" if token_store.get("google") else "not authenticated"),
        DoctorCheck("microsoft-config", "ok" if microsoft_ready else "warn", "OAuth client configured" if microsoft_ready else "set microsoft.client_id"),
        DoctorCheck("microsoft-token", "ok" if token_store.get("microsoft") else "warn", "token present" if token_store.get("microsoft") else "not authenticated"),
    ]
