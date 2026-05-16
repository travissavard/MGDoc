from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .documents import LocalDocument


@dataclass(frozen=True)
class Capability:
    supported: bool
    reason: str = ""
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class ConversionPlan:
    action: str
    tool: str
    output_extension: str
    output_mime_type: str
    reason: str
    required: bool = False


@dataclass(frozen=True)
class PreparedDocument:
    source: LocalDocument
    path: Path
    upload_name: str
    mime_type: str
    staging_dir: Path
    plan: ConversionPlan


@dataclass(frozen=True)
class RemoteDocument:
    provider_id: str
    id: str
    name: str
    web_url: str
    folder: str
