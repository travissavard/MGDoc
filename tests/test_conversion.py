from __future__ import annotations

from pathlib import Path

import pytest

from mgdoc.converters.planner import plan_conversion
from mgdoc.converters.runner import ConversionError, prepare_document
from mgdoc.converters.staging import staging_dir_for
from mgdoc.documents import classify_document


def test_google_and_microsoft_conversion_plans(tmp_path):
    md = tmp_path / "note.md"
    md.write_text("# Hello", encoding="utf-8")
    txt = tmp_path / "note.txt"
    txt.write_text("Hello", encoding="utf-8")
    docx = tmp_path / "note.docx"
    docx.write_bytes(b"docx")
    rtf = tmp_path / "note.rtf"
    rtf.write_text("{\\rtf1 hello}", encoding="utf-8")
    docm = tmp_path / "macro.docm"
    docm.write_bytes(b"macro")

    assert plan_conversion("google", classify_document(docx)).action == "copy"
    assert plan_conversion("google", classify_document(md)).tool == "pandoc"
    assert plan_conversion("microsoft", classify_document(txt)).tool == "pandoc"
    assert plan_conversion("microsoft", classify_document(rtf)).tool == "libreoffice"
    assert plan_conversion("microsoft", classify_document(docm)).action == "copy"


def test_staging_path_uses_sha256_cache_directory(tmp_path, isolated_env):
    path = tmp_path / "a.docx"
    path.write_bytes(b"abc")
    staging = staging_dir_for(classify_document(path))
    assert staging.parent.name == "staging"
    assert len(staging.name) == 64


def test_copy_conversion_preserves_source_and_uses_staging(tmp_path, test_config):
    path = tmp_path / "a.docx"
    path.write_bytes(b"abc")
    prepared = prepare_document(classify_document(path), plan_conversion("google", classify_document(path)), test_config)
    assert prepared.path != path
    assert prepared.path.read_bytes() == b"abc"
    assert path.read_bytes() == b"abc"


def test_pandoc_subprocess_uses_argv_array_and_shell_false(tmp_path, test_config, monkeypatch):
    path = tmp_path / "a.md"
    path.write_text("# title", encoding="utf-8")
    commands = []
    monkeypatch.setattr("mgdoc.converters.runner.shutil.which", lambda name: "/usr/bin/pandoc" if name == "pandoc" else None)

    def runner(command, check=True, shell=False, timeout=None, **kwargs):
        commands.append((command, shell, timeout))
        output = Path(command[command.index("-o") + 1])
        output.write_bytes(b"converted")

    prepared = prepare_document(classify_document(path), plan_conversion("microsoft", classify_document(path)), test_config, runner=runner)
    assert prepared.path.read_bytes() == b"converted"
    assert isinstance(commands[0][0], list)
    assert commands[0][1] is False
    assert commands[0][2] == 120


def test_missing_pandoc_reports_actionable_error(tmp_path, test_config, monkeypatch):
    path = tmp_path / "a.md"
    path.write_text("# title", encoding="utf-8")
    monkeypatch.setattr("mgdoc.converters.runner.shutil.which", lambda name: None)
    with pytest.raises(ConversionError, match="pandoc is required"):
        prepare_document(classify_document(path), plan_conversion("microsoft", classify_document(path)), test_config)
    assert not any((isolated := __import__("mgdoc.paths").paths.staging_root()).glob("*"))


def test_staging_permissions_are_private(tmp_path, test_config):
    import stat

    path = tmp_path / "a.docx"
    path.write_bytes(b"abc")
    prepared = prepare_document(classify_document(path), plan_conversion("google", classify_document(path)), test_config)
    assert stat.S_IMODE(prepared.staging_dir.stat().st_mode) == 0o700
    assert stat.S_IMODE(prepared.path.stat().st_mode) == 0o600
