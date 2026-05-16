from __future__ import annotations

import os
from pathlib import Path

APP_NAME = "mgdoc"


def _xdg_dir(env_name: str, default_suffix: str) -> Path:
    value = os.environ.get(env_name)
    if value:
        return Path(value).expanduser()
    return Path.home() / default_suffix


def config_dir() -> Path:
    override = os.environ.get("MGDOC_CONFIG_DIR")
    if override:
        return Path(override).expanduser()
    return _xdg_dir("XDG_CONFIG_HOME", ".config") / APP_NAME


def config_file() -> Path:
    override = os.environ.get("MGDOC_CONFIG")
    if override:
        return Path(override).expanduser()
    return config_dir() / "config.toml"


def cache_dir() -> Path:
    override = os.environ.get("MGDOC_CACHE_DIR")
    if override:
        return Path(override).expanduser()
    return _xdg_dir("XDG_CACHE_HOME", ".cache") / APP_NAME


def data_dir() -> Path:
    override = os.environ.get("MGDOC_DATA_DIR")
    if override:
        return Path(override).expanduser()
    return _xdg_dir("XDG_DATA_HOME", ".local/share") / APP_NAME


def log_dir() -> Path:
    override = os.environ.get("MGDOC_LOG_DIR")
    if override:
        return Path(override).expanduser()
    return data_dir() / "logs"


def staging_root() -> Path:
    return cache_dir() / "staging"


def fallback_token_file() -> Path:
    return data_dir() / "tokens.json"
