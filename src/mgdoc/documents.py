from __future__ import annotations

import mimetypes
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote, urlparse

DOCUMENT_FAMILY = "document"

EXTENSION_MIME_TYPES: dict[str, str] = {
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".doc": "application/msword",
    ".docm": "application/vnd.ms-word.document.macroEnabled.12",
    ".dotx": "application/vnd.openxmlformats-officedocument.wordprocessingml.template",
    ".dotm": "application/vnd.ms-word.template.macroEnabled.12",
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".markdown": "text/markdown",
    ".rtf": "text/rtf",
    ".odt": "application/vnd.oasis.opendocument.text",
}

SUPPORTED_MIME_TYPES: tuple[str, ...] = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/msword",
    "application/vnd.ms-word.document.macroEnabled.12",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.template",
    "application/vnd.ms-word.template.macroEnabled.12",
    "text/plain",
    "text/markdown",
    "text/x-markdown",
    "text/rtf",
    "application/rtf",
    "application/vnd.oasis.opendocument.text",
)

MACRO_ENABLED_EXTENSIONS = {".docm", ".dotm"}


@dataclass(frozen=True)
class LocalDocument:
    path: Path
    name: str
    extension: str
    mime_type: str
    family: str
    size_bytes: int
    risk_flags: tuple[str, ...] = ()


class UnsupportedDocumentError(ValueError):
    pass


def argument_to_path(value: str) -> Path:
    parsed = urlparse(value)
    if parsed.scheme == "file":
        if parsed.netloc and parsed.netloc not in {"localhost", "127.0.0.1"}:
            raise UnsupportedDocumentError(f"remote file URI is not supported: {value}")
        return Path(unquote(parsed.path)).expanduser()
    if parsed.scheme and parsed.scheme != "file":
        raise UnsupportedDocumentError(f"unsupported URI scheme: {parsed.scheme}")
    return Path(value).expanduser()


def classify_document(value: str | Path) -> LocalDocument:
    path = argument_to_path(str(value)) if not isinstance(value, Path) else value.expanduser()
    suffix = path.suffix.lower()
    guessed_mime = mimetypes.guess_type(str(path))[0]
    mime_type = _normalize_mime(EXTENSION_MIME_TYPES.get(suffix) or guessed_mime or "")
    if suffix == ".markdown":
        suffix = ".md"
    if suffix not in EXTENSION_MIME_TYPES and mime_type not in SUPPORTED_MIME_TYPES:
        raise UnsupportedDocumentError(f"unsupported document type: {path}")
    if mime_type not in SUPPORTED_MIME_TYPES:
        raise UnsupportedDocumentError(f"unsupported MIME type for {path}: {mime_type}")
    risk_flags: list[str] = []
    if suffix in MACRO_ENABLED_EXTENSIONS:
        risk_flags.append("macro_enabled")
    size_bytes = path.stat().st_size if path.exists() else 0
    return LocalDocument(
        path=path,
        name=path.name,
        extension=suffix,
        mime_type=mime_type,
        family=DOCUMENT_FAMILY,
        size_bytes=size_bytes,
        risk_flags=tuple(risk_flags),
    )


def _normalize_mime(value: str) -> str:
    if value == "application/rtf":
        return "text/rtf"
    if value == "text/x-markdown":
        return "text/markdown"
    return value
