from __future__ import annotations

from collections.abc import Iterable

from .base import ProviderAdapter, ProviderError
from .google import GoogleDocsProvider
from .microsoft import MicrosoftWordProvider


class ProviderRegistry:
    def __init__(self, providers: Iterable[ProviderAdapter]) -> None:
        self._providers = {provider.id: provider for provider in providers}

    def get(self, provider_id: str) -> ProviderAdapter:
        try:
            return self._providers[provider_id]
        except KeyError as exc:
            raise ProviderError(f"unknown provider: {provider_id}") from exc

    def ids(self) -> tuple[str, ...]:
        return tuple(self._providers)

    def providers(self) -> tuple[ProviderAdapter, ...]:
        return tuple(self._providers.values())


def default_registry(config: dict | None = None, token_store=None) -> ProviderRegistry:
    return ProviderRegistry(
        (
            GoogleDocsProvider(config=config, token_store=token_store),
            MicrosoftWordProvider(config=config, token_store=token_store),
        )
    )
