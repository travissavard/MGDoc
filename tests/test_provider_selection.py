from __future__ import annotations

import pytest

from mgdoc.selection import ProviderSelectionError, resolve_provider_id


def test_cli_provider_override_beats_config_default(test_config):
    test_config["defaults"]["provider"] = "microsoft"
    assert resolve_provider_id("google", test_config, ("google", "microsoft"), interactive=False) == "google"


def test_google_microsoft_auto_and_ask_resolve_deterministically(test_config):
    assert resolve_provider_id("google", test_config, ("google", "microsoft"), interactive=False) == "google"
    assert resolve_provider_id("microsoft", test_config, ("google", "microsoft"), interactive=False) == "microsoft"
    assert resolve_provider_id("auto", test_config, ("google", "microsoft"), interactive=False) == "google"
    assert (
        resolve_provider_id("ask", test_config, ("google", "microsoft"), interactive=True, input_fn=lambda prompt: "microsoft")
        == "microsoft"
    )


def test_ask_noninteractive_returns_clear_error(test_config):
    with pytest.raises(ProviderSelectionError, match="provider is set to ask"):
        resolve_provider_id("ask", test_config, ("google", "microsoft"), interactive=False)
