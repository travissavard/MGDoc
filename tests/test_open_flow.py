from __future__ import annotations

from mgdoc.models import Capability, RemoteDocument
from mgdoc.open_flow import open_documents
from mgdoc.providers.registry import ProviderRegistry


def test_noninteractive_missing_consent_blocks_before_prepare_or_upload(tmp_path, test_config):
    path = tmp_path / "sample.docx"
    path.write_bytes(b"docx")
    test_config["defaults"]["consent_given"] = False
    provider = RecordingProvider(test_config)

    results = open_documents(
        [str(path)],
        provider_choice="google",
        config=test_config,
        registry=ProviderRegistry([provider]),
        interactive=False,
    )

    assert results[0].ok is False
    assert "upload requires consent" in results[0].message
    assert provider.prepared == 0
    assert provider.uploaded == 0


def test_interactive_decline_blocks_before_prepare_or_upload(tmp_path, test_config):
    path = tmp_path / "sample.docx"
    path.write_bytes(b"docx")
    test_config["defaults"]["consent_given"] = False
    provider = RecordingProvider(test_config)

    results = open_documents(
        [str(path)],
        provider_choice="google",
        config=test_config,
        registry=ProviderRegistry([provider]),
        interactive=True,
        confirm=lambda prompt: False,
    )

    assert results[0].ok is False
    assert "upload cancelled" in results[0].message
    assert provider.prepared == 0
    assert provider.uploaded == 0


def test_prompt_includes_target_account_and_folder(tmp_path, test_config):
    path = tmp_path / "sample.docx"
    path.write_bytes(b"docx")
    test_config["defaults"]["consent_given"] = False
    provider = RecordingProvider(test_config)
    prompts = []

    results = open_documents(
        [str(path)],
        provider_choice="google",
        config=test_config,
        registry=ProviderRegistry([provider]),
        interactive=True,
        open_browser=False,
        confirm=lambda prompt: prompts.append(prompt) or True,
    )

    assert results[0].ok is True
    assert "account qa@example.invalid" in prompts[0]
    assert "folder MGDoc" in prompts[0]


def test_macro_enabled_requires_per_file_confirmation_even_with_global_consent(tmp_path, test_config):
    path = tmp_path / "macro.docm"
    path.write_bytes(b"macro")
    test_config["defaults"]["consent_given"] = True
    provider = RecordingProvider(test_config)

    results = open_documents(
        [str(path)],
        provider_choice="google",
        config=test_config,
        registry=ProviderRegistry([provider]),
        interactive=False,
        open_browser=False,
    )

    assert results[0].ok is False
    assert "macro-enabled document requires per-file interactive confirmation" in results[0].message
    assert provider.prepared == 0
    assert provider.uploaded == 0


def test_staging_is_cleaned_after_upload_failure(tmp_path, test_config):
    from mgdoc.converters.staging import staging_dir_for
    from mgdoc.documents import classify_document

    path = tmp_path / "sample.docx"
    path.write_bytes(b"docx")
    provider = RecordingProvider(test_config, fail_upload=True)
    staging_dir = staging_dir_for(classify_document(path))

    results = open_documents(
        [str(path)],
        provider_choice="google",
        config=test_config,
        registry=ProviderRegistry([provider]),
        open_browser=False,
    )

    assert results[0].ok is False
    assert not staging_dir.exists()


class RecordingProvider:
    id = "google"
    display_name = "Google Docs"
    supported_targets = {"document"}

    def __init__(self, config, fail_upload=False):
        self.config = config
        self.prepared = 0
        self.uploaded = 0
        self.fail_upload = fail_upload

    def authenticate(self):
        return {}

    def can_open(self, document):
        return Capability(True)

    def prepare(self, document):
        self.prepared += 1
        from mgdoc.converters.planner import plan_conversion
        from mgdoc.converters.runner import prepare_document

        return prepare_document(document, plan_conversion(self.id, document), self.config)

    def upload(self, prepared):
        self.uploaded += 1
        if self.fail_upload:
            raise RuntimeError("upload failed")
        return RemoteDocument(self.id, "1", prepared.upload_name, "https://docs.example.invalid/edit/1", "MGDoc")

    def editor_url(self, remote):
        return remote.web_url

    def account_label(self):
        return "qa@example.invalid"
