from __future__ import annotations

from dataclasses import dataclass

import pytest

from mgdoc.auth import TokenStore
from mgdoc.documents import classify_document
from mgdoc.models import PreparedDocument
from mgdoc.providers.base import ProviderNotConfigured
from mgdoc.providers.google import DRIVE_FILES_URL, DRIVE_UPLOAD_URL, GOOGLE_DOC_MIME, GoogleDocsProvider
from mgdoc.providers.microsoft import GRAPH_ROOT, MicrosoftWordProvider
from mgdoc.converters.planner import plan_conversion
from mgdoc.converters.runner import prepare_document


def test_google_upload_uses_mgdoc_folder_import_mime_and_editor_url(tmp_path, test_config, isolated_env, monkeypatch):
    path = tmp_path / "sample.docx"
    path.write_bytes(b"docx")
    token_value = "google-test-value"
    token_store = TokenStore()
    token_store.set("google", {"access_token": token_value})
    prepared = prepare_document(classify_document(path), plan_conversion("google", classify_document(path)), test_config)
    fake = FakeGoogleRequests()
    monkeypatch.setattr("mgdoc.providers.google.require_requests", lambda: fake)

    remote = GoogleDocsProvider(test_config, token_store).upload(prepared)

    assert remote.provider_id == "google"
    assert remote.id == "doc-1"
    assert remote.web_url == "https://docs.google.com/document/d/doc-1/edit"
    assert fake.get_calls[0]["url"] == DRIVE_FILES_URL
    assert "MGDoc" in fake.get_calls[0]["params"]["q"]
    assert fake.post_calls[0]["url"] == DRIVE_FILES_URL
    assert fake.post_calls[0]["json_data"]["mimeType"] == "application/vnd.google-apps.folder"
    upload = fake.post_calls[1]
    assert upload["url"] == DRIVE_UPLOAD_URL
    assert upload["headers"]["Authorization"] == f"Bearer {token_value}"
    metadata = upload["metadata"]
    assert metadata["parents"] == ["folder-1"]
    assert metadata["mimeType"] == GOOGLE_DOC_MIME
    assert upload["file_tuple"][0] == "sample.docx"
    assert upload["file_tuple"][1] == b"docx"


def test_google_suffixes_colliding_upload_names(tmp_path, test_config, isolated_env, monkeypatch):
    path = tmp_path / "sample.docx"
    path.write_bytes(b"docx")
    token_store = TokenStore()
    token_store.set("google", {"access_token": "google-token"})
    prepared = prepare_document(classify_document(path), plan_conversion("google", classify_document(path)), test_config)
    fake = FakeGoogleRequests(existing_names={"sample.docx"})
    monkeypatch.setattr("mgdoc.providers.google.require_requests", lambda: fake)

    remote = GoogleDocsProvider(test_config, token_store).upload(prepared)

    assert remote.name == "sample (2).docx"
    assert fake.post_calls[-1]["metadata"]["name"] == "sample (2).docx"


def test_google_upload_missing_token_is_clear_blocker(test_config, isolated_env, tmp_path):
    path = tmp_path / "sample.docx"
    path.write_bytes(b"docx")
    prepared = prepare_document(classify_document(path), plan_conversion("google", classify_document(path)), test_config)
    with pytest.raises(ProviderNotConfigured, match="Google is not authenticated"):
        GoogleDocsProvider(test_config, TokenStore()).upload(prepared)


def test_microsoft_upload_uses_onedrive_folder_sanitized_name_and_web_url(
    tmp_path, test_config, isolated_env, monkeypatch
):
    path = tmp_path / "sample.docx"
    path.write_bytes(b"docx")
    token_value = "microsoft-test-value"
    token_store = TokenStore()
    token_store.set("microsoft", {"access_token": token_value})
    prepared = prepare_document(classify_document(path), plan_conversion("microsoft", classify_document(path)), test_config)
    prepared = PreparedDocument(
        prepared.source,
        prepared.path,
        "unsafe/name.docx",
        prepared.mime_type,
        prepared.staging_dir,
        prepared.plan,
    )
    fake = FakeMicrosoftRequests()
    monkeypatch.setattr("mgdoc.providers.microsoft.require_requests", lambda: fake)

    remote = MicrosoftWordProvider(test_config, token_store).upload(prepared)

    assert remote.provider_id == "microsoft"
    assert remote.id == "item-1"
    assert remote.web_url == "https://onedrive.example.invalid/edit"
    assert fake.get_calls[0]["url"] == f"{GRAPH_ROOT}/me/drive/root:/MGDoc"
    assert fake.post_calls[0]["url"] == f"{GRAPH_ROOT}/me/drive/root/children"
    assert fake.post_calls[0]["json_data"]["name"] == "MGDoc"
    assert fake.put_calls[0]["url"] == f"{GRAPH_ROOT}/me/drive/root:/MGDoc/unsafe_name.docx:/content"
    assert fake.put_calls[0]["headers"]["Authorization"] == f"Bearer {token_value}"
    assert fake.put_calls[0]["data"] == b"docx"


def test_microsoft_suffixes_colliding_upload_names(tmp_path, test_config, isolated_env, monkeypatch):
    path = tmp_path / "sample.docx"
    path.write_bytes(b"docx")
    token_store = TokenStore()
    token_store.set("microsoft", {"access_token": "ms-token"})
    prepared = prepare_document(classify_document(path), plan_conversion("microsoft", classify_document(path)), test_config)
    fake = FakeMicrosoftRequests(existing_names={"sample.docx"})
    monkeypatch.setattr("mgdoc.providers.microsoft.require_requests", lambda: fake)

    remote = MicrosoftWordProvider(test_config, token_store).upload(prepared)

    assert remote.name == "sample (2).docx"
    assert fake.put_calls[0]["url"].endswith("/sample%20%282%29.docx:/content")


def test_microsoft_upload_missing_token_is_clear_blocker(test_config, isolated_env, tmp_path):
    path = tmp_path / "sample.docx"
    path.write_bytes(b"docx")
    prepared = prepare_document(classify_document(path), plan_conversion("microsoft", classify_document(path)), test_config)
    with pytest.raises(ProviderNotConfigured, match="Microsoft is not authenticated"):
        MicrosoftWordProvider(test_config, TokenStore()).upload(prepared)


@dataclass
class FakeResponse:
    status_code: int
    payload: dict

    def json(self):
        return self.payload


class FakeGoogleRequests:
    def __init__(self, existing_names=None):
        self.existing_names = set(existing_names or ())
        self.get_calls = []
        self.post_calls = []
        self.patch_calls = []

    def get(self, url, **kwargs):
        self.get_calls.append({"url": url, **kwargs})
        query = kwargs.get("params", {}).get("q", "")
        if "application/vnd.google-apps.folder" not in query:
            for name in self.existing_names:
                if f"name='{name}'" in query:
                    return FakeResponse(200, {"files": [{"id": f"id-{name}", "name": name}]})
        return FakeResponse(200, {"files": []})

    def post(self, url, **kwargs):
        call = {"url": url, **kwargs}
        files = kwargs.get("files")
        if files:
            call["metadata"] = __import__("json").loads(files["metadata"][1])
            call["file_tuple"] = files["file"]
        if kwargs.get("data") and kwargs.get("headers", {}).get("Content-Type") == "application/json":
            call["json_data"] = __import__("json").loads(kwargs["data"])
        self.post_calls.append(call)
        if url == DRIVE_FILES_URL:
            return FakeResponse(200, {"id": "folder-1", "name": "MGDoc"})
        return FakeResponse(200, {"id": "doc-1", "name": call.get("metadata", {}).get("name", "sample.docx")})

    def patch(self, url, **kwargs):
        self.patch_calls.append({"url": url, **kwargs})
        return FakeResponse(200, {"id": "doc-1", "name": "sample.docx"})


class FakeMicrosoftRequests:
    def __init__(self, existing_names=None):
        self.existing_names = set(existing_names or ())
        self.get_calls = []
        self.post_calls = []
        self.put_calls = []

    def get(self, url, **kwargs):
        self.get_calls.append({"url": url, **kwargs})
        for name in self.existing_names:
            if url.endswith(f"/{name}") or url.endswith(f"/{name.replace(' ', '%20').replace('(', '%28').replace(')', '%29')}"):
                return FakeResponse(200, {"id": f"id-{name}", "name": name})
        return FakeResponse(404, {})

    def post(self, url, **kwargs):
        call = {"url": url, **kwargs}
        if kwargs.get("data"):
            call["json_data"] = __import__("json").loads(kwargs["data"])
        self.post_calls.append(call)
        return FakeResponse(201, {"id": "folder-1"})

    def put(self, url, **kwargs):
        self.put_calls.append({"url": url, **kwargs})
        name = "sample (2).docx" if "sample%20%282%29.docx" in url else "unsafe_name.docx"
        return FakeResponse(200, {"id": "item-1", "name": name, "webUrl": "https://onedrive.example.invalid/edit"})
