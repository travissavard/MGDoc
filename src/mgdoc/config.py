from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

from . import paths

DEFAULT_CONFIG: dict[str, dict[str, Any]] = {
    "defaults": {
        "provider": "ask",
        "upload_folder": "MGDoc",
        "open_after_upload": True,
        "preserve_original": True,
        "consent_given": False,
        "collision_policy": "suffix",
    },
    "mime": {
        "claim_defaults": False,
    },
    "conversion": {
        "prefer_pandoc": True,
        "prefer_libreoffice": False,
        "keep_staging": False,
    },
    "safety": {
        "warn_over_mb": 25,
        "block_hidden_paths": True,
        "block_system_paths": True,
    },
    "google": {
        "client_id": "",
        "client_secret": "",
        "scope": "https://www.googleapis.com/auth/drive.file",
        "account": "",
    },
    "microsoft": {
        "client_id": "",
        "scope": "Files.ReadWrite offline_access",
        "tenant": "common",
        "account": "",
    },
}


class ConfigError(ValueError):
    pass


def load_config(path: Path | None = None) -> dict[str, dict[str, Any]]:
    path = path or paths.config_file()
    config = deepcopy(DEFAULT_CONFIG)
    if not path.exists():
        return config

    section: str | None = None
    for line_no, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = _strip_comment(raw_line).strip()
        if not line:
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip()
            if not section:
                raise ConfigError(f"empty section at {path}:{line_no}")
            config.setdefault(section, {})
            continue
        if "=" not in line or not section:
            raise ConfigError(f"invalid config line at {path}:{line_no}")
        key, value = line.split("=", 1)
        config.setdefault(section, {})[key.strip()] = parse_value(value.strip())
    return config


def save_config(config: dict[str, dict[str, Any]], path: Path | None = None) -> None:
    path = path or paths.config_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    ordered_sections = list(DEFAULT_CONFIG.keys()) + [
        key for key in sorted(config) if key not in DEFAULT_CONFIG
    ]
    for section in ordered_sections:
        values = config.get(section, {})
        if not values:
            continue
        lines.append(f"[{section}]")
        ordered_keys = list(DEFAULT_CONFIG.get(section, {}).keys()) + [
            key for key in sorted(values) if key not in DEFAULT_CONFIG.get(section, {})
        ]
        for key in ordered_keys:
            if key in values:
                lines.append(f"{key} = {format_value(values[key])}")
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def ensure_config(path: Path | None = None) -> Path:
    path = path or paths.config_file()
    if not path.exists():
        save_config(load_config(path), path)
    return path


def get_config_value(config: dict[str, dict[str, Any]], dotted_key: str) -> Any:
    section, key = split_dotted_key(dotted_key)
    try:
        return config[section][key]
    except KeyError as exc:
        raise ConfigError(f"unknown config key: {dotted_key}") from exc


def set_config_value(config: dict[str, dict[str, Any]], dotted_key: str, value: str) -> None:
    section, key = split_dotted_key(dotted_key)
    if section not in DEFAULT_CONFIG or key not in DEFAULT_CONFIG[section]:
        raise ConfigError(f"unknown config key: {dotted_key}")
    parsed = parse_value(value)
    _validate_value(dotted_key, parsed)
    if section not in config:
        config[section] = {}
    config[section][key] = parsed


def split_dotted_key(dotted_key: str) -> tuple[str, str]:
    if "." not in dotted_key:
        raise ConfigError("config keys must use SECTION.KEY format")
    section, key = dotted_key.split(".", 1)
    if not section or not key:
        raise ConfigError("config keys must use SECTION.KEY format")
    return section, key


def parse_value(value: str) -> Any:
    value = value.strip()
    if value.lower() == "true":
        return True
    if value.lower() == "false":
        return False
    if value.startswith('"') and value.endswith('"'):
        return value[1:-1].replace('\\"', '"')
    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1].strip()
        if not inner:
            return []
        return [parse_value(part.strip()) for part in inner.split(",")]
    try:
        return int(value)
    except ValueError:
        return value


def format_value(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, list):
        return "[" + ", ".join(format_value(item) for item in value) + "]"
    escaped = str(value).replace('"', '\\"')
    return f'"{escaped}"'


def _strip_comment(line: str) -> str:
    in_quote = False
    escaped = False
    for index, char in enumerate(line):
        if escaped:
            escaped = False
            continue
        if char == "\\":
            escaped = True
            continue
        if char == '"':
            in_quote = not in_quote
            continue
        if char == "#" and not in_quote:
            return line[:index]
    return line


def _validate_value(dotted_key: str, value: Any) -> None:
    if dotted_key == "defaults.provider" and value not in {"google", "microsoft", "ask", "auto"}:
        raise ConfigError("defaults.provider must be google, microsoft, ask, or auto")
    if dotted_key == "defaults.collision_policy" and value not in {"suffix", "revision"}:
        raise ConfigError("defaults.collision_policy must be suffix or revision")
    if dotted_key == "safety.warn_over_mb" and (not isinstance(value, int) or value < 0):
        raise ConfigError("safety.warn_over_mb must be a non-negative integer")
    if dotted_key.endswith(".client_id") or dotted_key.endswith(".client_secret"):
        if not isinstance(value, str):
            raise ConfigError(f"{dotted_key} must be a string")
