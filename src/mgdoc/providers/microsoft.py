from __future__ import annotations

import json
import time
from typing import Any
from urllib.parse import quote

from ..auth import TokenStore
from ..config import load_config
from ..converters.planner import plan_conversion
from ..converters.runner import prepare_document
from ..documents import LocalDocument
from ..models import Capability, PreparedDocument, RemoteDocument
from ..remote_names import sanitize_remote_name, suffix_remote_name
from .base import AuthResult, ProviderError, ProviderNotConfigured
from .http import require_requests

GRAPH_ROOT = "https://graph.microsoft.com/v1.0"


class MicrosoftWordProvider:
    id = "microsoft"
    display_name = "Microsoft Word Online"
    supported_targets = {"document"}

    def __init__(self, config: dict | None = None, token_store: TokenStore | None = None) -> None:
        self.config = config or load_config()
        self.token_store = token_store or TokenStore()

    def authenticate(self) -> AuthResult:
        microsoft_config = self.config.get("microsoft", {})
        client_id = str(microsoft_config.get("client_id") or "")
        tenant = str(microsoft_config.get("tenant") or "common")
        scope = str(microsoft_config.get("scope") or "Files.ReadWrite offline_access")
        if not client_id:
            raise ProviderNotConfigured("Microsoft OAuth requires config key microsoft.client_id")
        requests = require_requests()
        device = requests.post(
            f"https://login.microsoftonline.com/{tenant}/oauth2/v2.0/devicecode",
            data={"client_id": client_id, "scope": scope},
            timeout=30,
        )
        if device.status_code >= 400:
            raise ProviderError(f"Microsoft device-code request failed: {device.status_code}")
        payload = device.json()
        print(payload.get("message", "Follow the Microsoft sign-in instructions in your browser."))
        token = self._poll_for_token(requests, tenant, client_id, payload)
        self.token_store.set(self.id, token)
        return AuthResult(provider=self.id, authenticated=True, fallback_token_file=self.token_store.used_fallback)

    def can_open(self, document: LocalDocument) -> Capability:
        if document.family not in self.supported_targets:
            return Capability(False, "Microsoft Word Online phase 1 supports document files only")
        warnings = ()
        if "macro_enabled" in document.risk_flags:
            warnings = ("macro-enabled documents require explicit upload consent",)
        return Capability(True, warnings=warnings)

    def prepare(self, document: LocalDocument) -> PreparedDocument:
        return prepare_document(document, plan_conversion(self.id, document), self.config)

    def upload(self, prepared: PreparedDocument) -> RemoteDocument:
        token = self._token()
        requests = require_requests()
        folder = str(self.config.get("defaults", {}).get("upload_folder", "MGDoc"))
        folder_name = sanitize_remote_name(folder)
        self._ensure_folder(requests, token, folder_name)
        upload_name = self._resolve_upload_name(requests, token, folder_name, sanitize_remote_name(prepared.upload_name))
        path = f"/me/drive/root:/{_graph_segment(folder_name)}/{_graph_segment(upload_name)}:/content"
        response = requests.put(
            f"{GRAPH_ROOT}{path}",
            headers={
                "Authorization": f"Bearer {token['access_token']}",
                "Content-Type": prepared.mime_type,
            },
            data=prepared.path.read_bytes(),
            timeout=120,
        )
        if response.status_code >= 400:
            raise ProviderError(f"Microsoft upload failed: {response.status_code}")
        item = response.json()
        remote_id = item.get("id")
        web_url = item.get("webUrl")
        if not remote_id or not web_url:
            raise ProviderError("Microsoft upload response did not include id and webUrl")
        return RemoteDocument(self.id, remote_id, item.get("name", upload_name), web_url, folder_name)

    def editor_url(self, remote: RemoteDocument) -> str:
        return remote.web_url

    def account_label(self) -> str:
        token = self.token_store.get(self.id) or {}
        config_value = str(self.config.get("microsoft", {}).get("account") or "")
        return (
            token.get("preferred_username")
            or token.get("userPrincipalName")
            or token.get("email")
            or token.get("account")
            or config_value
            or "not authenticated"
        )

    def _token(self) -> dict[str, Any]:
        token = self.token_store.get(self.id)
        if not token or not token.get("access_token"):
            raise ProviderNotConfigured("Microsoft is not authenticated; run `mgdoc auth microsoft`")
        return token

    def _poll_for_token(self, requests, tenant: str, client_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        interval = int(payload.get("interval", 5))
        expires_at = time.monotonic() + int(payload.get("expires_in", 900))
        token_url = f"https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token"
        while time.monotonic() < expires_at:
            time.sleep(interval)
            response = requests.post(
                token_url,
                data={
                    "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                    "client_id": client_id,
                    "device_code": payload["device_code"],
                },
                timeout=30,
            )
            data = response.json()
            if response.status_code == 200:
                return data
            if data.get("error") in {"authorization_pending", "slow_down"}:
                if data.get("error") == "slow_down":
                    interval += 5
                continue
            raise ProviderError(f"Microsoft token request failed: {data.get('error', response.status_code)}")
        raise ProviderError("timed out waiting for Microsoft authorization")

    def _ensure_folder(self, requests, token: dict[str, Any], folder_name: str) -> None:
        headers = {"Authorization": f"Bearer {token['access_token']}"}
        response = requests.get(f"{GRAPH_ROOT}/me/drive/root:/{_graph_segment(folder_name)}", headers=headers, timeout=30)
        if response.status_code == 200:
            return
        create = requests.post(
            f"{GRAPH_ROOT}/me/drive/root/children",
            headers={**headers, "Content-Type": "application/json"},
            data=json.dumps(
                {
                    "name": folder_name,
                    "folder": {},
                    "@microsoft.graph.conflictBehavior": "fail",
                }
            ),
            timeout=30,
        )
        if create.status_code not in {200, 201, 409}:
            raise ProviderError(f"Microsoft folder creation failed: {create.status_code}")

    def _resolve_upload_name(self, requests, token: dict[str, Any], folder_name: str, upload_name: str) -> str:
        policy = str(self.config.get("defaults", {}).get("collision_policy", "suffix"))
        if policy == "revision":
            return upload_name
        headers = {"Authorization": f"Bearer {token['access_token']}"}
        for index in range(1, 101):
            candidate = suffix_remote_name(upload_name, index)
            url = f"{GRAPH_ROOT}/me/drive/root:/{_graph_segment(folder_name)}/{_graph_segment(candidate)}"
            response = requests.get(url, headers=headers, timeout=30)
            if response.status_code == 404:
                return candidate
            if response.status_code >= 400:
                raise ProviderError(f"Microsoft collision lookup failed: {response.status_code}")
        raise ProviderError("could not resolve a collision-free OneDrive filename")


def _graph_segment(value: str) -> str:
    return quote(value, safe="")
