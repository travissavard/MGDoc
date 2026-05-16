from __future__ import annotations

import sys
from copy import deepcopy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))


@pytest.fixture
def isolated_env(tmp_path, monkeypatch):
    monkeypatch.setenv("MGDOC_CONFIG_DIR", str(tmp_path / "config"))
    monkeypatch.setenv("MGDOC_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.setenv("MGDOC_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("MGDOC_LOG_DIR", str(tmp_path / "logs"))
    monkeypatch.setenv("MGDOC_DISABLE_KEYRING", "1")
    return tmp_path


@pytest.fixture
def test_config(isolated_env):
    from mgdoc.config import DEFAULT_CONFIG

    config = deepcopy(DEFAULT_CONFIG)
    config["defaults"]["provider"] = "google"
    config["defaults"]["consent_given"] = True
    return config
