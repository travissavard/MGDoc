from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from .documents import SUPPORTED_MIME_TYPES

DESKTOP_ID = "mgdoc.desktop"
DESKTOP_FILE_SOURCE = Path(__file__).resolve().parents[2] / "packaging" / DESKTOP_ID


@dataclass(frozen=True)
class MimeStatus:
    mime_type: str
    default: str | None
    is_mgdoc_default: bool


def install_user_defaults(
    mime_types: tuple[str, ...] = SUPPORTED_MIME_TYPES,
    runner=subprocess.run,
) -> list[str]:
    commands: list[str] = []
    for mime_type in mime_types:
        command = ["xdg-mime", "default", DESKTOP_ID, mime_type]
        runner(command, check=True)
        commands.append(" ".join(command))
    return commands


def query_status(
    mime_types: tuple[str, ...] = SUPPORTED_MIME_TYPES,
    runner=subprocess.run,
) -> list[MimeStatus]:
    statuses: list[MimeStatus] = []
    for mime_type in mime_types:
        command = ["xdg-mime", "query", "default", mime_type]
        try:
            result = runner(command, check=False, capture_output=True, text=True)
            default = result.stdout.strip() or None
        except FileNotFoundError:
            default = None
        statuses.append(MimeStatus(mime_type, default, default == DESKTOP_ID))
    return statuses


def desktop_file_exists() -> bool:
    installed = Path("/usr/share/applications") / DESKTOP_ID
    return installed.exists() or DESKTOP_FILE_SOURCE.exists()


def xdg_mime_available() -> bool:
    return shutil.which("xdg-mime") is not None
