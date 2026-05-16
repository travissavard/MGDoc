from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from mgdoc.documents import UnsupportedDocumentError, classify_document
from mgdoc.models import Capability, RemoteDocument
from mgdoc.open_flow import open_documents
from mgdoc.providers.registry import ProviderRegistry
from mgdoc.safety import validate_local_document


def test_extension_mapping_docx_doc_docm_dotx_dotm_txt_md_rtf_odt(tmp_path):
    expected = {
        "a.docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "a.doc": "application/msword",
        "a.docm": "application/vnd.ms-word.document.macroEnabled.12",
        "a.dotx": "application/vnd.openxmlformats-officedocument.wordprocessingml.template",
        "a.dotm": "application/vnd.ms-word.template.macroEnabled.12",
        "a.txt": "text/plain",
        "a.md": "text/markdown",
        "a.rtf": "text/rtf",
        "a.odt": "application/vnd.oasis.opendocument.text",
    }
    for name, mime in expected.items():
        path = tmp_path / name
        path.write_text("sample", encoding="utf-8")
        assert classify_document(path).mime_type == mime


def test_local_path_and_file_uri_inputs_are_normalized(tmp_path):
    path = tmp_path / "with space.md"
    path.write_text("# Title", encoding="utf-8")
    uri = path.as_uri()
    assert classify_document(uri).path == path


def test_remote_file_uri_and_http_uri_rejected():
    with pytest.raises(UnsupportedDocumentError):
        classify_document("file://server/share/a.docx")
    with pytest.raises(UnsupportedDocumentError):
        classify_document("https://example.com/a.docx")


def test_hidden_paths_blocked_by_default(tmp_path, test_config):
    hidden_dir = tmp_path / ".hidden"
    hidden_dir.mkdir()
    path = hidden_dir / "a.docx"
    path.write_text("sample", encoding="utf-8")
    check = validate_local_document(classify_document(path), test_config)
    assert not check.allowed
    assert "hidden paths are blocked by default" in check.errors


def test_large_file_and_macro_warning_paths(tmp_path, test_config):
    path = tmp_path / "macro.docm"
    path.write_bytes(b"x" * 2048)
    test_config["safety"]["warn_over_mb"] = 0
    check = validate_local_document(classify_document(path), test_config)
    assert check.allowed
    assert any("macro-enabled" in warning for warning in check.warnings)


def test_original_file_hash_unchanged_after_open_flow(tmp_path, test_config, monkeypatch):
    path = tmp_path / "sample.docx"
    content = b"original bytes"
    path.write_bytes(content)
    before = hashlib.sha256(path.read_bytes()).hexdigest()
    opened = []
    monkeypatch.setattr("mgdoc.browser.open_url", lambda url: opened.append(url))

    results = open_documents(
        [str(path)],
        provider_choice="google",
        config=test_config,
        registry=ProviderRegistry([FakeProvider(test_config)]),
    )

    assert results[0].ok is True
    assert opened == ["https://docs.example.invalid/edit/1"]
    assert hashlib.sha256(path.read_bytes()).hexdigest() == before


class FakeProvider:
    id = "google"
    display_name = "Google Docs"
    supported_targets = {"document"}

    def __init__(self, config):
        self.config = config

    def authenticate(self):
        return {}

    def can_open(self, document):
        return Capability(True)

    def prepare(self, document):
        from mgdoc.converters.planner import plan_conversion
        from mgdoc.converters.runner import prepare_document

        return prepare_document(document, plan_conversion(self.id, document), self.config)

    def upload(self, prepared):
        assert prepared.path.read_bytes() == b"original bytes"
        return RemoteDocument(self.id, "1", prepared.upload_name, "https://docs.example.invalid/edit/1", "MGDoc")

    def editor_url(self, remote):
        return remote.web_url
