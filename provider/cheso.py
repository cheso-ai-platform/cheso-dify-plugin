"""Cheso tool provider: API-key auth + OAuth 2.1 (authorization code + PKCE).

Cheso's authorization server (https://cheso.ai) supports dynamic client
registration (RFC 7591) and PKCE public clients, so users never have to
copy a client id by hand: the plugin registers a Dify client on the fly
at authorization time and threads the returned client_id through the
OAuth `state` parameter (authorize -> token exchange) and through the
stored credentials (token refresh).
"""

import base64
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
REGISTRATION_URL = "https://cheso.ai/oauth/register"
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
    # RFC 7636 S256: challenge = base64url-no-pad(sha256(verifier))
    digest = hashlib.sha256(verifier.encode()).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
    return verifier, challenge


def _register_client(redirect_uri: str) -> str:
    """Register a public client for this Dify deployment via RFC 7591 DCR.

    Cheso's registration is stateless (the client_id is a signed payload),
    so registering once per authorization attempt is cheap and leaves no
    server-side residue. The redirect URI is deployment-specific, so a
    fresh registration is required for every new Dify instance anyway.
    """
    try:
        resp = requests.post(
            REGISTRATION_URL,
            json={
                "client_name": "Dify",
                "redirect_uris": [redirect_uri],
                "client_uri": "https://dify.ai",
            },
            timeout=30,
        )
    except requests.RequestException as exc:
        raise ToolProviderCredentialValidationError(
            f"Failed to register OAuth client with cheso: {exc}"
        ) from exc
    if resp.status_code not in (200, 201):
        raise ToolProviderCredentialValidationError(
            f"OAuth client registration failed: {resp.text[:300]}"
        )
    client_id = resp.json().get("client_id")
    if not client_id:
        raise ToolProviderCredentialValidationError(
            "OAuth client registration returned no client_id."
        )
    return client_id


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
        # Register a Dify client on the fly; the client_id rides back to us
        # in the `state` parameter of the OAuth callback.
        client_id = _register_client(redirect_uri)
        _, challenge = _pkce_pair(client_id, redirect_uri)
        params = {
            "response_type": "code",
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "scope": SCOPE,
            "resource": RESOURCE,
            "state": client_id,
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
        # The client_id registered during authorization is echoed back as state.
        client_id = request.args.get("state", "")
        if not client_id:
            raise ToolProviderCredentialValidationError(
                "Authorization failed: no client id returned from cheso."
            )
        verifier, _ = _pkce_pair(client_id, redirect_uri)
        data = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "client_id": client_id,
            "code_verifier": verifier,
            "resource": RESOURCE,
        }
        resp = requests.post(TOKEN_URL, data=data, timeout=30)
        if resp.status_code != 200:
            raise ToolProviderCredentialValidationError(
                f"Token exchange failed: {resp.text[:300]}"
            )
        return self._to_oauth_credentials(resp.json(), client_id)

    def _oauth_refresh_credentials(
        self,
        redirect_uri: str,
        system_credentials: Mapping[str, Any],
        credentials: Mapping[str, Any],
    ) -> OAuthCredentials:
        client_id = credentials.get("client_id", "")
        if not client_id:
            raise ToolProviderCredentialValidationError(
                "Stored credentials have no client id; please authorize again."
            )
        data = {
            "grant_type": "refresh_token",
            "refresh_token": credentials["refresh_token"],
            "client_id": client_id,
            "resource": RESOURCE,
        }
        resp = requests.post(TOKEN_URL, data=data, timeout=30)
        if resp.status_code != 200:
            raise ToolProviderCredentialValidationError(
                f"Token refresh failed: {resp.text[:300]}"
            )
        return self._to_oauth_credentials(resp.json(), client_id)

    @staticmethod
    def _to_oauth_credentials(token: dict, client_id: str) -> OAuthCredentials:
        expires_in = int(token.get("expires_in", 0) or 0)
        expires_at = int(time.time()) + expires_in if expires_in else -1
        return OAuthCredentials(
            credentials={
                "access_token": token["access_token"],
                "refresh_token": token.get("refresh_token", ""),
                # Persisted so refresh can present the same client id; cheso
                # binds refresh tokens to the client they were issued to.
                "client_id": client_id,
            },
            expires_at=expires_at,
        )
