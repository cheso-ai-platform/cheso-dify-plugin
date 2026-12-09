"""Minimal Streamable HTTP MCP client for the cheso MCP server.

Self-contained (only depends on `requests`) so it runs inside the Dify
plugin daemon without extra heavy dependencies.

Protocol flow per invocation:
  1. POST initialize            -> capture `Mcp-Session-Id`
  2. POST notifications/initialized
  3. POST the actual JSON-RPC call (tools/list, tools/call, ...)

The server answers either `application/json` or `text/event-stream`;
both are handled.
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

import requests

DEFAULT_BASE_URL = "https://mcp.cheso.ai/mcp"
PROTOCOL_VERSION = "2025-03-26"

# Parameters whose MCP schema type is array/object. Dify has no array/object
# parameter types, so these arrive as strings containing JSON. Values that
# are empty or fail to parse (e.g. a stray "/" left by the variable picker)
# are dropped instead of being sent verbatim, because the server validates
# types strictly and would reject the whole call.
TOOL_JSON_PARAMS: Dict[str, frozenset] = {
    "create_task": frozenset({"file_ids"}),
    "reply_task": frozenset({"answers", "args"}),
}


class ChesoMCPError(RuntimeError):
    """Raised for transport- or protocol-level failures."""


class ChesoMCPClient:
    def __init__(
        self,
        api_key: str,
        base_url: str = DEFAULT_BASE_URL,
        timeout: int = 300,
    ) -> None:
        if not api_key:
            raise ChesoMCPError("Missing API key.")
        self.base_url = base_url
        self.timeout = timeout
        self._session = requests.Session()
        self._session.headers.update(
            {
                "Content-Type": "application/json",
                "Accept": "application/json, text/event-stream",
                "Authorization": f"Bearer {api_key}",
            }
        )
        self._session_id: Optional[str] = None
        self._next_id = 0

    # ------------------------------------------------------------------ rpc

    def _rpc(self, method: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        self._next_id += 1
        payload: Dict[str, Any] = {
            "jsonrpc": "2.0",
            "id": self._next_id,
            "method": method,
            "params": params or {},
        }
        headers = {}
        if self._session_id:
            headers["Mcp-Session-Id"] = self._session_id
        resp = self._session.post(
            self.base_url, json=payload, headers=headers, timeout=self.timeout
        )
        if resp.status_code == 401:
            raise ChesoMCPError("Invalid or missing cheso API key (401 Unauthorized).")
        if resp.status_code != 200:
            raise ChesoMCPError(
                f"cheso MCP returned HTTP {resp.status_code}: {resp.text[:300]}"
            )
        sid = resp.headers.get("Mcp-Session-Id")
        if sid:
            self._session_id = sid
        message = self._parse_body(resp)
        if "error" in message:
            err = message["error"]
            raise ChesoMCPError(
                f"MCP error {err.get('code')}: {err.get('message')}"
            )
        return message.get("result", {})

    @staticmethod
    def _iter_sse_events(text: str):
        """Yield raw data-line groups of each SSE event (blank-line separated).

        Splits only on "\n": str.splitlines() also breaks on U+0085/U+2028
        etc., which would corrupt JSON payloads containing those characters.
        """
        data_lines: List[str] = []
        for line in text.split("\n"):
            line = line.rstrip("\r")
            if line.startswith("data:"):
                data_lines.append(line[len("data:"):].lstrip())
            elif not line.strip():
                if data_lines:
                    yield data_lines
                    data_lines = []
        if data_lines:
            yield data_lines

    @staticmethod
    def _parse_body(resp: requests.Response) -> Dict[str, Any]:
        ctype = resp.headers.get("Content-Type", "")
        # Decode UTF-8 explicitly: Content-Type has no charset, so requests
        # would default to ISO-8859-1 and mangle non-ASCII payloads.
        body = resp.content.decode("utf-8", errors="replace")
        if "text/event-stream" in ctype:
            for data_lines in ChesoMCPClient._iter_sse_events(body):
                # Per SSE spec the data lines join with "\n"; some servers
                # chunk raw bytes instead, so fall back to a plain concat.
                for joined in ("\n".join(data_lines), "".join(data_lines)):
                    try:
                        message = json.loads(joined)
                    except json.JSONDecodeError:
                        continue
                    if isinstance(message, dict) and (
                        "result" in message or "error" in message
                    ):
                        return message
                    break  # valid JSON but not a response (e.g. notification)
            raise ChesoMCPError("No JSON-RPC response in SSE stream from cheso MCP.")
        try:
            return json.loads(body)
        except json.JSONDecodeError as exc:
            raise ChesoMCPError(
                f"Invalid JSON response from cheso MCP: {exc}"
            ) from exc

    def _initialize(self) -> None:
        self._rpc(
            "initialize",
            {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": "dify-plugin-cheso", "version": "0.1.0"},
            },
        )
        headers = {}
        if self._session_id:
            headers["Mcp-Session-Id"] = self._session_id
        self._session.post(
            self.base_url,
            json={"jsonrpc": "2.0", "method": "notifications/initialized"},
            headers=headers,
            timeout=self.timeout,
        )

    # -------------------------------------------------------------- public

    def list_tools(self) -> List[Dict[str, Any]]:
        self._initialize()
        return self._rpc("tools/list").get("tools", [])

    def call_tool(self, name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        self._initialize()
        return self._rpc("tools/call", {"name": name, "arguments": arguments})


def render_result_messages(tool, result: Dict[str, Any]):
    """Turn an MCP tools/call result into Dify ToolInvokeMessages.

    Handles text content and base64 image/file content. Resource links are
    surfaced as text so the LLM (and end user) can follow the URL.
    """
    if result.get("isError"):
        texts = [
            c.get("text", "")
            for c in result.get("content", [])
            if c.get("type") == "text"
        ]
        raise ChesoMCPError("cheso tool reported an error: " + " ".join(texts))

    contents: List[Dict[str, Any]] = result.get("content", [])
    if not contents:
        yield tool.create_text_message("(cheso returned an empty result)")
        return

    for item in contents:
        itype = item.get("type")
        if itype == "text":
            text = item.get("text", "")
            if text:
                yield tool.create_text_message(text)
        elif itype == "image":
            import base64

            blob = base64.b64decode(item.get("data", ""))
            yield tool.create_blob_message(
                blob=blob,
                meta={"mime_type": item.get("mimeType", "image/png")},
            )
        elif itype == "resource":
            resource = item.get("resource", {})
            uri = resource.get("uri") or ""
            text = resource.get("text") or ""
            label = resource.get("name") or uri
            yield tool.create_text_message(f"{label}: {uri}\n{text}".strip())
        elif itype == "resource_link":
            uri = item.get("uri", "")
            label = item.get("name") or uri
            desc = item.get("description") or ""
            yield tool.create_text_message(f"{label}: {uri} {desc}".strip())

    structured = result.get("structuredContent")
    if not isinstance(structured, dict):
        # Fallback: the first text content that parses as a JSON object.
        for item in contents:
            if item.get("type") != "text":
                continue
            try:
                parsed = json.loads(item.get("text", ""))
            except (json.JSONDecodeError, TypeError):
                continue
            if isinstance(parsed, dict):
                structured = parsed
                break
    if isinstance(structured, dict):
        yield tool.create_json_message(structured)
        # Expose each top-level field as a named workflow variable so Dify
        # loop conditions / variable pickers can use them directly. Skip the
        # reserved output names (text/files/json) to avoid clobbering them.
        for key, value in structured.items():
            if key in ("text", "files", "json") or value is None:
                continue
            yield tool.create_variable_message(key, value)


def coerce_parameters(params: Dict[str, Any], json_keys: frozenset = frozenset()) -> Dict[str, Any]:
    """Coerce Dify tool parameters into JSON-RPC arguments.

    Parameters declared as array/object in the MCP schema (json_keys) must
    contain valid JSON; values that are empty or fail to parse are dropped
    so a stray character in the form cannot fail the entire call. Other
    parameters keep the lenient JSON-sniffing behaviour, and empty strings
    become "not provided".
    """
    out: Dict[str, Any] = {}
    for key, value in params.items():
        if value is None or value == "":
            continue
        if isinstance(value, str):
            stripped = value.strip()
            if key in json_keys:
                try:
                    out[key] = json.loads(stripped)
                except json.JSONDecodeError:
                    continue  # not valid JSON: treat as "not provided"
                continue
            if stripped.startswith(("{", "[")):
                try:
                    out[key] = json.loads(stripped)
                    continue
                except json.JSONDecodeError:
                    pass
            out[key] = value
        else:
            out[key] = value
    return out


def invoke_cheso_tool(tool, name: str, arguments: Dict[str, Any]):
    """Shared implementation for every cheso Dify tool.

    Resolves credentials (OAuth access token), coerces raw Dify parameters
    into JSON-RPC arguments, calls the MCP tool and renders the result as
    Dify messages.
    """
    credentials = tool.runtime.credentials or {}
    token = credentials.get("access_token") or credentials.get("api_key")
    if not token:
        raise ChesoMCPError(
            "Cheso is not authorized yet. Open the plugin settings and "
            "complete OAuth authorization."
        )
    arguments = coerce_parameters(arguments, TOOL_JSON_PARAMS.get(name, frozenset()))
    client = ChesoMCPClient(api_key=token)
    result = client.call_tool(name, arguments)
    yield from render_result_messages(tool, result)
