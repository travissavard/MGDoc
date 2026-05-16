from __future__ import annotations

from typing import Protocol

from ..documents import LocalDocument
from ..models import Capability, PreparedDocument, RemoteDocument


class ProviderError(RuntimeError):
    pass


class ProviderNotConfigured(ProviderError):
    pass


class AuthResult(dict):
    pass


class ProviderAdapter(Protocol):
    id: str
    display_name: str
    supported_targets: set[str]

    def authenticate(self) -> AuthResult: ...

    def can_open(self, document: LocalDocument) -> Capability: ...

    def prepare(self, document: LocalDocument) -> PreparedDocument: ...

    def upload(self, prepared: PreparedDocument) -> RemoteDocument: ...

    def editor_url(self, remote: RemoteDocument) -> str: ...

    def account_label(self) -> str: ...
