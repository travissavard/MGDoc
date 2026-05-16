from __future__ import annotations

import re

REMOTE_UNSAFE_CHARS = re.compile(r"[\x00-\x1f/\\:*?\"<>|]+")


def sanitize_remote_name(name: str) -> str:
    clean = REMOTE_UNSAFE_CHARS.sub("_", name).strip().strip(".")
    return clean or "untitled"


def suffix_remote_name(name: str, number: int) -> str:
    if number <= 1:
        return name
    if "." not in name or name.startswith("."):
        return f"{name} ({number})"
    stem, extension = name.rsplit(".", 1)
    return f"{stem} ({number}).{extension}"
