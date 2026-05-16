from __future__ import annotations

from ..documents import LocalDocument
from ..models import ConversionPlan

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
HTML_MIME = "text/html"
RTF_MIME = "text/rtf"


def plan_conversion(provider_id: str, document: LocalDocument) -> ConversionPlan:
    ext = document.extension
    if provider_id == "google":
        return _google_plan(ext)
    if provider_id == "microsoft":
        return _microsoft_plan(ext)
    raise ValueError(f"unknown provider: {provider_id}")


def _google_plan(ext: str) -> ConversionPlan:
    if ext == ".docx":
        return ConversionPlan("copy", "none", ".docx", DOCX_MIME, "Google imports DOCX directly")
    if ext in {".doc", ".docm", ".dotx", ".dotm", ".rtf", ".odt", ".txt"}:
        output_mime = {
            ".doc": "application/msword",
            ".docm": "application/vnd.ms-word.document.macroEnabled.12",
            ".dotx": "application/vnd.openxmlformats-officedocument.wordprocessingml.template",
            ".dotm": "application/vnd.ms-word.template.macroEnabled.12",
            ".rtf": RTF_MIME,
            ".odt": "application/vnd.oasis.opendocument.text",
            ".txt": "text/plain",
        }[ext]
        return ConversionPlan("copy", "none", ext, output_mime, "Google Drive import handles this document type")
    if ext == ".md":
        return ConversionPlan("convert", "pandoc", ".docx", DOCX_MIME, "Markdown is converted for word-processor editing", True)
    raise ValueError(f"unsupported Google conversion source: {ext}")


def _microsoft_plan(ext: str) -> ConversionPlan:
    if ext == ".docx":
        return ConversionPlan("copy", "none", ".docx", DOCX_MIME, "Word Online edits DOCX directly")
    if ext in {".docm", ".dotm"}:
        output_mime = {
            ".docm": "application/vnd.ms-word.document.macroEnabled.12",
            ".dotm": "application/vnd.ms-word.template.macroEnabled.12",
        }[ext]
        return ConversionPlan("copy", "none", ext, output_mime, "Macro-enabled documents are uploaded without local conversion so macros are not executed locally")
    if ext in {".md", ".txt"}:
        return ConversionPlan("convert", "pandoc", ".docx", DOCX_MIME, "Word Online requires DOCX for text-like inputs", True)
    if ext in {".rtf", ".doc", ".dotx", ".odt"}:
        return ConversionPlan("convert", "libreoffice", ".docx", DOCX_MIME, "Word Online requires DOCX for this input", True)
    raise ValueError(f"unsupported Microsoft conversion source: {ext}")
