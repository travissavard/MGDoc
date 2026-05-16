from __future__ import annotations

import http.server
import json
import threading
import time
import urllib.parse
from pathlib import Path
from typing import Any

from .. import browser
from ..auth import TokenStore
from ..config import load_config
from ..converters.planner import plan_conversion
from ..converters.runner import prepare_document
from ..documents import LocalDocument
from ..models import Capability, PreparedDocument, RemoteDocument
from ..remote_names import sanitize_remote_name, suffix_remote_name
from .base import AuthResult, ProviderError, ProviderNotConfigured
from .http import require_requests

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
DRIVE_FILES_URL = "https://www.googleapis.com/drive/v3/files"
DRIVE_UPLOAD_URL = "https://www.googleapis.com/upload/drive/v3/files"
GOOGLE_DOC_MIME = "application/vnd.google-apps.document"


class GoogleDocsProvider:
    id = "google"
    display_name = "Google Docs"
    supported_targets = {"document"}

    def __init__(self, config: dict | None = None, token_store: TokenStore | None = None) -> None:
        self.config = config or load_config()
        self.token_store = token_store or TokenStore()

    def authenticate(self) -> AuthResult:
        google_config = self.config.get("google", {})
        client_id = str(google_config.get("client_id") or "")
        client_secret = str(google_config.get("client_secret") or "")
        scope = str(google_config.get("scope") or "https://www.googleapis.com/auth/drive.file")
        if not client_id or not client_secret:
            raise ProviderNotConfigured(
                "Google OAuth requires config keys google.client_id and google.client_secret"
            )
        requests = require_requests()
        code, redirect_uri = _receive_google_code(client_id, scope)
        response = requests.post(
            TOKEN_URL,
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "code": code,
                "grant_type": "authorization_code",
                "redirect_uri": redirect_uri,
            },
            timeout=30,
        )
        if response.status_code >= 400:
            raise ProviderError(f"Google token exchange failed: {response.status_code}")
        token = response.json()
        self.token_store.set(self.id, token)
        return AuthResult(provider=self.id, authenticated=True, fallback_token_file=self.token_store.used_fallback)

    def can_open(self, document: LocalDocument) -> Capability:
        if document.family not in self.supported_targets:
            return Capability(False, "Google Docs phase 1 supports document files only")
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
        folder_id = self._ensure_folder(requests, token, folder)
        upload_name, existing_id = self._resolve_upload_target(
            requests, token, folder_id, sanitize_remote_name(prepared.upload_name)
        )
        metadata: dict[str, Any] = {
            "name": upload_name,
            "parents": [folder_id],
            "mimeType": GOOGLE_DOC_MIME,
        }
        params = {"uploadType": "multipart", "fields": "id,name,webViewLink,mimeType"}
        files = {
            "metadata": ("metadata", json.dumps(metadata), "application/json; charset=UTF-8"),
            "file": (upload_name, prepared.path.read_bytes(), prepared.mime_type),
        }
        headers = {"Authorization": f"Bearer {token['access_token']}"}
        if existing_id:
            response = requests.patch(
                f"{DRIVE_UPLOAD_URL}/{existing_id}",
                headers=headers,
                params=params,
                files=files,
                timeout=120,
            )
        else:
            response = requests.post(
                DRIVE_UPLOAD_URL,
                headers=headers,
                params=params,
                files=files,
                timeout=120,
            )
        if response.status_code >= 400:
            raise ProviderError(f"Google upload failed: {response.status_code}")
        item = response.json()
        remote_id = item.get("id")
        if not remote_id:
            raise ProviderError("Google upload response did not include a file id")
        web_url = item.get("webViewLink") or f"https://docs.google.com/document/d/{remote_id}/edit"
        return RemoteDocument(self.id, remote_id, item.get("name", upload_name), web_url, folder)

    def editor_url(self, remote: RemoteDocument) -> str:
        return remote.web_url

    def account_label(self) -> str:
        token = self.token_store.get(self.id) or {}
        config_value = str(self.config.get("google", {}).get("account") or "")
        return token.get("email") or token.get("account") or config_value or "not authenticated"

    def _token(self) -> dict[str, Any]:
        token = self.token_store.get(self.id)
        if not token or not token.get("access_token"):
            raise ProviderNotConfigured("Google is not authenticated; run `mgdoc auth google`")
        return token

    def _ensure_folder(self, requests, token: dict[str, Any], folder: str) -> str:
        safe_folder = sanitize_remote_name(folder)
        headers = {"Authorization": f"Bearer {token['access_token']}"}
        query = "mimeType='application/vnd.google-apps.folder' and " + _drive_name_query(safe_folder)
        response = requests.get(
            DRIVE_FILES_URL,
            headers=headers,
            params={"q": query, "fields": "files(id,name)", "pageSize": 1},
            timeout=30,
        )
        if response.status_code >= 400:
            raise ProviderError(f"Google folder lookup failed: {response.status_code}")
        files = response.json().get("files", [])
        if files:
            return files[0]["id"]
        create = requests.post(
            DRIVE_FILES_URL,
            headers={**headers, "Content-Type": "application/json"},
            data=json.dumps({"name": safe_folder, "mimeType": "application/vnd.google-apps.folder"}),
            params={"fields": "id,name"},
            timeout=30,
        )
        if create.status_code >= 400:
            raise ProviderError(f"Google folder creation failed: {create.status_code}")
        return create.json()["id"]

    def _resolve_upload_target(self, requests, token: dict[str, Any], folder_id: str, upload_name: str) -> tuple[str, str | None]:
        policy = str(self.config.get("defaults", {}).get("collision_policy", "suffix"))
        headers = {"Authorization": f"Bearer {token['access_token']}"}
        for index in range(1, 101):
            candidate = suffix_remote_name(upload_name, index)
            existing = _find_drive_file(requests, headers, folder_id, candidate)
            if not existing:
                return candidate, None
            if policy == "revision":
                return candidate, existing["id"]
        raise ProviderError("could not resolve a collision-free Google Drive filename")


def _find_drive_file(requests, headers: dict[str, str], folder_id: str, name: str) -> dict[str, Any] | None:
    query = f"'{folder_id}' in parents and " + _drive_name_query(name)
    response = requests.get(
        DRIVE_FILES_URL,
        headers=headers,
        params={"q": query, "fields": "files(id,name)", "pageSize": 1},
        timeout=30,
    )
    if response.status_code >= 400:
        raise ProviderError(f"Google file lookup failed: {response.status_code}")
    files = response.json().get("files", [])
    return files[0] if files else None


def _drive_name_query(name: str) -> str:
    escaped = name.replace("\\", "\\\\").replace("'", "\\'")
    return f"name='{escaped}' and trashed=false"


def _receive_google_code(client_id: str, scope: str) -> tuple[str, str]:
    result: dict[str, str] = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if "code" in query:
                result["code"] = query["code"][0]
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"MGDoc authentication complete. You may close this window.")
            else:
                result["error"] = query.get("error", ["missing authorization code"])[0]
                self.send_response(400)
                self.end_headers()
                self.wfile.write(b"MGDoc authentication failed.")

        def log_message(self, format, *args):  # noqa: A002
            return

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    redirect_uri = f"http://127.0.0.1:{port}/callback"
    params = urllib.parse.urlencode(
        {
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": scope,
            "access_type": "offline",
            "prompt": "consent",
        }
    )
    thread = threading.Thread(target=server.handle_request, daemon=True)
    thread.start()
    browser.open_url(f"{AUTH_URL}?{params}")
    deadline = time.monotonic() + 180
    while thread.is_alive() and time.monotonic() < deadline:
        thread.join(timeout=0.2)
    server.server_close()
    if "error" in result:
        raise ProviderError(f"Google authorization failed: {result['error']}")
    if "code" not in result:
        raise ProviderError("timed out waiting for Google authorization")
    return result["code"], redirect_uri
