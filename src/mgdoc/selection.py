from __future__ import annotations

import sys
from typing import Any

VALID_PROVIDER_CHOICES = {"google", "microsoft", "auto", "ask"}


class ProviderSelectionError(ValueError):
    pass


def configured_provider(config: dict[str, dict[str, Any]]) -> str:
    value = str(config.get("defaults", {}).get("provider", "ask")).lower()
    if value not in VALID_PROVIDER_CHOICES:
        raise ProviderSelectionError(f"invalid configured provider: {value}")
    return value


def resolve_provider_id(
    requested: str | None,
    config: dict[str, dict[str, Any]],
    available_provider_ids: tuple[str, ...] = ("google", "microsoft"),
    interactive: bool | None = None,
    input_fn=input,
) -> str:
    choice = (requested or configured_provider(config)).lower()
    if choice not in VALID_PROVIDER_CHOICES:
        raise ProviderSelectionError(f"invalid provider: {choice}")
    if choice in available_provider_ids:
        return choice
    if choice == "auto":
        return available_provider_ids[0]
    if choice == "ask":
        if interactive is None:
            interactive = sys.stdin.isatty()
        if not interactive:
            raise ProviderSelectionError("provider is set to ask; pass --provider google or --provider microsoft")
        answer = input_fn("Provider [google/microsoft]: ").strip().lower()
        if answer not in available_provider_ids:
            raise ProviderSelectionError(f"invalid provider: {answer}")
        return answer
    raise ProviderSelectionError(f"provider is unavailable: {choice}")
