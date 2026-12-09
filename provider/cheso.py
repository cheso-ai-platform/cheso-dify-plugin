"""Cheso tool provider: API-key auth + OAuth 2.1 (authorization code + PKCE).

Cheso's authorization server (https://cheso.ai) supports dynamic client
registration and PKCE public clients, so no client secret is required.
"""

import hashlib
import time
from typing import Any, Mapping
from urllib.parse import urlencode

import requests
from dify_plugin import ToolProvider
from dify_plugin.entities.oauth import OAuthCredentials
from dify_plugin.errors.tool import ToolProviderCredentialValidationError
from werkzeug import Request

from tools.cheso_mcp import ChesoMCPClient, ChesoMCPError

AUTHORIZE_URL = "https://cheso.ai/oauth/authorize"
TOKEN_URL = "https://cheso.ai/oauth/token"
SCOPE = "cheso"
# RFC 8707 resource indicator: cheso requires tokens to be audience-bound
# to the MCP endpoint, otherwise the gateway rejects them with
# "missing OAuth authorization for this resource".
RESOURCE = "https://mcp.cheso.ai/mcp"


def _pkce_pair(client_id: str, redirect_uri: str) -> tuple[str, str]:
    """Deterministic PKCE pair.

    Dify's OAuth callbacks are stateless between the authorization redirect
    and the code exchange, so the verifier is derived deterministically from
    the client id and redirect URI instead of being stored.
    """
    verifier = hashlib.sha256(f"{client_id}:{redirect_uri}".encode()).hexdigest()
    challenge = hashlib.sha256(verifier.encode()).hexdigest()
    return verifier, challenge


class ChesoProvider(ToolProvider):
    # ---------------------------------------------------------- validation

    def _validate_credentials(self, credentials: dict[str, Any]) -> None:
        token = credentials.get("access_token") or credentials.get("api_key")
        if not token:
            raise ToolProviderCredentialValidationError(
                "Missing credentials: authorize with OAuth or enter an API key."
            )
        try:
            client = ChesoMCPClient(api_key=token, timeout=30)
            client.list_tools()
        except ChesoMCPError as exc:
            raise ToolProviderCredentialValidationError(str(exc)) from exc
        except Exception as exc:
            raise ToolProviderCredentialValidationError(
                f"Failed to connect to cheso MCP: {exc}"
            ) from exc

    # ---------------------------------------------------------------- oauth

    def _oauth_get_authorization_url(
        self, redirect_uri: str, system_credentials: Mapping[str, Any]
    ) -> str:
        client_id = system_credentials["client_id"]
        _, challenge = _pkce_pair(client_id, redirect_uri)
        params = {
            "response_type": "code",
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "scope": SCOPE,
            "resource": RESOURCE,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        }
        return f"{AUTHORIZE_URL}?{urlencode(params)}"

    def _oauth_get_credentials(
        self,
        redirect_uri: str,
        system_credentials: Mapping[str, Any],
        request: Request,
    ) -> OAuthCredentials:
        code = request.args.get("code")
        if not code:
            raise ToolProviderCredentialValidationError(
                "Authorization failed: no code returned from cheso."
            )
        client_id = system_credentials["client_id"]
        verifier, _ = _pkce_pair(client_id, redirect_uri)
        data = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "client_id": client_id,
            "code_verifier": verifier,
            "resource": RESOURCE,
        }
        if system_credentials.get("client_secret"):
            data["client_secret"] = system_credentials["client_secret"]
        resp = requests.post(TOKEN_URL, data=data, timeout=30)
        if resp.status_code != 200:
            raise ToolProviderCredentialValidationError(
                f"Token exchange failed: {resp.text[:300]}"
            )
        return self._to_oauth_credentials(resp.json())

    def _oauth_refresh_credentials(
        self,
        redirect_uri: str,
        system_credentials: Mapping[str, Any],
        credentials: Mapping[str, Any],
    ) -> OAuthCredentials:
        data = {
            "grant_type": "refresh_token",
            "refresh_token": credentials["refresh_token"],
            "client_id": system_credentials["client_id"],
            "resource": RESOURCE,
        }
        if system_credentials.get("client_secret"):
            data["client_secret"] = system_credentials["client_secret"]
        resp = requests.post(TOKEN_URL, data=data, timeout=30)
        if resp.status_code != 200:
            raise ToolProviderCredentialValidationError(
                f"Token refresh failed: {resp.text[:300]}"
            )
        return self._to_oauth_credentials(resp.json())

    @staticmethod
    def _to_oauth_credentials(token: dict) -> OAuthCredentials:
        expires_in = int(token.get("expires_in", 0) or 0)
        expires_at = int(time.time()) + expires_in if expires_in else -1
        return OAuthCredentials(
            credentials={
                "access_token": token["access_token"],
                "refresh_token": token.get("refresh_token", ""),
            },
            expires_at=expires_at,
        )
