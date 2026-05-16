from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

from ..documents import LocalDocument
from ..models import ConversionPlan, PreparedDocument
from .staging import staging_dir_for


class ConversionError(RuntimeError):
    pass


def prepare_document(
    document: LocalDocument,
    plan: ConversionPlan,
    config: dict[str, dict[str, Any]],
    runner=subprocess.run,
) -> PreparedDocument:
    staging_dir = staging_dir_for(document)
    staging_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(staging_dir, 0o700)
    output_name = _output_name(document.path, plan)
    output_path = staging_dir / output_name
    try:
        if plan.action == "copy":
            shutil.copy2(document.path, output_path)
        elif plan.tool == "pandoc":
            _run_pandoc(document.path, output_path, runner)
        elif plan.tool == "libreoffice":
            _run_libreoffice(document.path, staging_dir, runner)
            produced = staging_dir / (document.path.stem + ".docx")
            if produced != output_path and produced.exists():
                produced.replace(output_path)
        else:
            raise ConversionError(f"unsupported conversion tool: {plan.tool}")
        if not output_path.exists():
            raise ConversionError(f"conversion did not produce expected output: {output_path}")
        os.chmod(output_path, 0o600)
        return PreparedDocument(document, output_path, output_name, plan.output_mime_type, staging_dir, plan)
    except Exception:
        if not _keep_staging(config):
            shutil.rmtree(staging_dir, ignore_errors=True)
        raise


def cleanup_prepared(prepared: PreparedDocument, config: dict[str, dict[str, Any]]) -> None:
    if _keep_staging(config):
        return
    shutil.rmtree(prepared.staging_dir, ignore_errors=True)


def _keep_staging(config: dict[str, dict[str, Any]]) -> bool:
    return bool(config.get("conversion", {}).get("keep_staging", False)) or os.environ.get("MGDOC_KEEP_STAGING") == "1"


def _output_name(path: Path, plan: ConversionPlan) -> str:
    stem = path.stem or "document"
    if plan.action == "copy":
        return path.name
    return f"{stem}{plan.output_extension}"


def _run_pandoc(source: Path, output: Path, runner) -> None:
    if shutil.which("pandoc") is None:
        raise ConversionError("pandoc is required for this conversion")
    command = ["pandoc", str(source), "-o", str(output)]
    runner(command, check=True, shell=False, timeout=120)


def _run_libreoffice(source: Path, staging_dir: Path, runner) -> None:
    executable = shutil.which("libreoffice") or shutil.which("soffice")
    if executable is None:
        raise ConversionError("libreoffice-writer is required for this conversion")
    profile_dir = staging_dir / "lo-profile"
    profile_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(profile_dir, 0o700)
    command = [
        executable,
        "--headless",
        f"-env:UserInstallation=file://{profile_dir}",
        "--convert-to",
        "docx",
        "--outdir",
        str(staging_dir),
        str(source),
    ]
    runner(command, check=True, shell=False, timeout=180, cwd=str(staging_dir))
