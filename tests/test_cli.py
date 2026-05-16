from __future__ import annotations

from pathlib import Path

import pytest

from mgdoc.cli import main


def test_config_get_set_roundtrip_valid_key(isolated_env, capsys):
    assert main(["config", "set", "defaults.provider", "microsoft"]) == 0
    assert main(["config", "get", "defaults.provider"]) == 0
    assert "microsoft" in capsys.readouterr().out


def test_config_set_rejects_unknown_key(isolated_env):
    assert main(["config", "set", "unknown.secret", "value"]) == 1


def test_setup_does_not_claim_defaults_without_flag(isolated_env, monkeypatch, capsys):
    calls = []
    monkeypatch.setattr("mgdoc.cli.install_user_defaults", lambda: calls.append("called"))
    assert main(["setup", "--allow-uploads", "--provider", "google"]) == 0
    assert calls == []
    output = capsys.readouterr().out
    assert "MIME defaults unchanged" in output
    config_text = (isolated_env / "config" / "config.toml").read_text(encoding="utf-8")
    assert 'provider = "google"' in config_text
    assert "consent_given = true" in config_text


def test_setup_can_authenticate_selected_provider(isolated_env, monkeypatch, capsys):
    calls = []

    class Provider:
        def authenticate(self):
            calls.append("google")
            return {"authenticated": True}

    class Registry:
        def get(self, provider_id):
            assert provider_id == "google"
            return Provider()

    monkeypatch.setattr("mgdoc.cli.default_registry", lambda config: Registry())
    assert main(["setup", "--allow-uploads", "--provider", "google", "--auth", "google"]) == 0
    assert calls == ["google"]
    assert "Authenticated google." in capsys.readouterr().out


def test_open_requires_file_argument():
    with pytest.raises(SystemExit) as exc:
        main(["open"])
    assert exc.value.code == 2
