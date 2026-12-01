"""Post-deployment check of the MCP gateway, following the steps Claude and VS Code take.

``mcp-radia check-gateway https://<gateway-host>/mcp`` verifies, without credentials:

* plain HTTP is refused or redirected to HTTPS;
* the OAuth Protected Resource Metadata (RFC 9728) is served at both well-known
  paths, names this exact URL as ``resource``, and answers within Claude's
  10-second discovery limit;
* an unauthenticated MCP request gets ``401`` with a ``resource_metadata`` and
  ``scope`` challenge;
* the advertised Entra issuer serves OpenID discovery with matching ``issuer``.

With a delegated user token in an environment variable (never on the command
line), it also checks the token's non-secret claims against the metadata, runs a
real MCP session (initialize, tools/list) through gateway -> backend -> mcp-radia,
confirms that only read-only tools are exposed and, with ``--call``, runs one tool
end to end against the real Jama or Violet tenant with the user's linked account.
"""

from __future__ import annotations

import base64
import json
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any
from urllib.parse import urlsplit

import httpx2
from mcp import types
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client

if TYPE_CHECKING:
    from collections.abc import Callable

# Claude's limit for OAuth discovery, registration and token endpoints.
DISCOVERY_LIMIT_SECONDS = 10.0
_WRITE_MARKERS = ("prepare", "confirm", "update", "create", "delete", "write")
_JSON_ACCEPT = {"Accept": "application/json, text/event-stream"}


@dataclass(frozen=True)
class CheckResult:
    name: str
    status: str  # "PASS", "WARN" or "FAIL"
    detail: str

    def __str__(self) -> str:
        return f"{self.status} {self.name}: {self.detail}"


def _token_claims(token: str) -> dict[str, Any]:
    """Decode the JWT payload for display only. The backend verifies the signature."""
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("not a JWT")
    payload = parts[1] + "=" * (-len(parts[1]) % 4)
    claims = json.loads(base64.urlsafe_b64decode(payload))
    if not isinstance(claims, dict):
        raise ValueError("JWT payload is not an object")
    return claims


def _parse_challenge(header: str) -> dict[str, str]:
    scheme, _, rest = header.partition(" ")
    if scheme.lower() != "bearer":
        return {}
    values: dict[str, str] = {}
    for part in rest.split(","):
        key, sep, value = part.strip().partition("=")
        if sep:
            values[key.strip().lower()] = value.strip().strip('"')
    return values


class GatewayChecker:
    def __init__(
        self,
        url: str,
        *,
        token: str | None = None,
        transport: httpx2.AsyncBaseTransport | None = None,
        check_plain_http: bool = True,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        parsed = urlsplit(url)
        if parsed.scheme != "https" or not parsed.hostname or url.endswith("/"):
            raise ValueError("The gateway URL must be an https URL without a trailing slash.")
        self.url = url
        self.origin = f"https://{parsed.netloc}"
        self.path = parsed.path
        self.token = token
        self._transport = transport
        self._check_plain_http = check_plain_http
        self._clock = clock
        self.results: list[CheckResult] = []
        self._metadata: dict[str, Any] = {}

    def _client(self) -> httpx2.AsyncClient:
        return httpx2.AsyncClient(transport=self._transport, timeout=DISCOVERY_LIMIT_SECONDS)

    def _add(self, name: str, status: str, detail: str) -> None:
        self.results.append(CheckResult(name, status, detail))

    @property
    def failed(self) -> bool:
        return any(result.status == "FAIL" for result in self.results)

    async def run(self, call: str | None = None, arguments: dict[str, Any] | None = None) -> None:
        async with self._client() as client:
            if self._check_plain_http:
                await self._plain_http(client)
            await self._metadata_documents(client)
            await self._challenge(client)
            await self._authorization_server(client)
        if self.token is None:
            self._add("user token", "WARN", "no token supplied; MCP session not tested")
            return
        self._token()
        await self._session(call, arguments or {})

    async def _timed_get(self, client: httpx2.AsyncClient, url: str) -> tuple[httpx2.Response, float]:
        start = self._clock()
        response = await client.get(url)
        return response, self._clock() - start

    async def _plain_http(self, client: httpx2.AsyncClient) -> None:
        url = f"http://{urlsplit(self.url).netloc}{self.path}"
        try:
            response = await client.get(url, follow_redirects=False)
        except httpx2.TransportError:
            self._add("https only", "PASS", "plain HTTP is not accepted")
            return
        location = response.headers.get("location", "")
        if response.is_redirect and location.startswith("https://"):
            self._add("https only", "PASS", f"plain HTTP redirects ({response.status_code}) to HTTPS")
        else:
            self._add("https only", "FAIL", f"plain HTTP answered {response.status_code}")

    async def _metadata_documents(self, client: httpx2.AsyncClient) -> None:
        paths = ["/.well-known/oauth-protected-resource"]
        if self.path not in ("", "/"):
            paths.insert(0, f"/.well-known/oauth-protected-resource{self.path}")
        for path in paths:
            name = f"metadata {path}"
            try:
                response, elapsed = await self._timed_get(client, f"{self.origin}{path}")
                document = response.json() if response.status_code == 200 else None
            except (httpx2.HTTPError, ValueError) as exc:
                self._add(name, "FAIL", f"{type(exc).__name__}")
                continue
            if not isinstance(document, dict):
                self._add(name, "FAIL", f"HTTP {response.status_code}")
                continue
            problems = []
            if document.get("resource") != self.url:
                problems.append(f"resource is {document.get('resource')!r}, expected {self.url!r}")
            if not document.get("authorization_servers"):
                problems.append("no authorization_servers")
            if not document.get("scopes_supported"):
                problems.append("no scopes_supported")
            if elapsed > DISCOVERY_LIMIT_SECONDS:
                problems.append(f"took {elapsed:.1f}s")
            if problems:
                self._add(name, "FAIL", "; ".join(problems))
            else:
                self._metadata = document
                self._add(
                    name,
                    "PASS",
                    f"issuer {document['authorization_servers'][0]}, "
                    f"scope {' '.join(document['scopes_supported'])}, {elapsed:.2f}s",
                )

    async def _challenge(self, client: httpx2.AsyncClient) -> None:
        body = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": types.LATEST_PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": "mcp-radia-check", "version": "1"},
            },
        }
        try:
            response = await client.post(self.url, json=body, headers=_JSON_ACCEPT)
        except httpx2.HTTPError as exc:
            self._add("401 challenge", "FAIL", type(exc).__name__)
            return
        challenge = _parse_challenge(response.headers.get("www-authenticate", ""))
        metadata_urls = {
            f"{self.origin}/.well-known/oauth-protected-resource",
            f"{self.origin}/.well-known/oauth-protected-resource{self.path}",
        }
        if response.status_code != 401:
            self._add("401 challenge", "FAIL", f"unauthenticated request got HTTP {response.status_code}")
        elif challenge.get("resource_metadata") not in metadata_urls:
            self._add("401 challenge", "FAIL", "WWW-Authenticate has no matching resource_metadata")
        elif not challenge.get("scope"):
            self._add("401 challenge", "WARN", "WWW-Authenticate has no scope")
        else:
            self._add("401 challenge", "PASS", f"scope {challenge['scope']}")

    async def _authorization_server(self, client: httpx2.AsyncClient) -> None:
        servers = self._metadata.get("authorization_servers") or []
        if not servers:
            self._add("authorization server", "FAIL", "no issuer to check")
            return
        issuer = str(servers[0]).rstrip("/")
        try:
            response, elapsed = await self._timed_get(
                client, f"{issuer}/.well-known/openid-configuration"
            )
            document = response.json() if response.status_code == 200 else None
        except (httpx2.HTTPError, ValueError) as exc:
            self._add("authorization server", "FAIL", type(exc).__name__)
            return
        if not isinstance(document, dict) or document.get("issuer") != issuer:
            self._add("authorization server", "FAIL", "OpenID discovery missing or issuer mismatch")
            return
        missing = [key for key in ("authorization_endpoint", "token_endpoint") if not document.get(key)]
        if missing or elapsed > DISCOVERY_LIMIT_SECONDS:
            self._add("authorization server", "FAIL", f"missing {missing} or slow ({elapsed:.1f}s)")
            return
        self._add("authorization server", "PASS", f"{issuer} discovery in {elapsed:.2f}s")
        if "S256" not in (document.get("code_challenge_methods_supported") or []):
            # Entra supports S256 PKCE but does not advertise it in its discovery document.
            self._add(
                "pkce metadata",
                "WARN",
                "issuer does not advertise code_challenge_methods_supported (expected for Entra)",
            )

    def _token(self) -> None:
        assert self.token is not None
        try:
            claims = _token_claims(self.token)
        except (ValueError, UnicodeDecodeError):
            self._add("token claims", "FAIL", "the supplied token is not a JWT")
            return
        servers = self._metadata.get("authorization_servers") or [""]
        scope = str((self._metadata.get("scopes_supported") or [""])[0])
        scope_name = scope.rsplit("/", 1)[-1]
        problems = []
        if claims.get("iss") != servers[0]:
            problems.append(f"iss {claims.get('iss')!r} is not the advertised issuer (v1 token?)")
        if scope_name not in str(claims.get("scp", "")).split():
            problems.append(f"scp lacks {scope_name!r}")
        roles = claims.get("roles") or []
        if not {"Radia.User", "Radia.Admin"} & set(roles):
            problems.append("no Radia.User/Radia.Admin role")
        if claims.get("exp", 0) <= time.time():
            problems.append("expired")
        summary = (
            f"ver {claims.get('ver')}, aud {claims.get('aud')}, scp {claims.get('scp')}, "
            f"roles {roles}, appid {claims.get('azp') or claims.get('appid')}"
        )
        self._add("token claims", "FAIL" if problems else "PASS", "; ".join(problems) or summary)

    async def _session(self, call: str | None, arguments: dict[str, Any]) -> None:
        headers = {"Authorization": f"Bearer {self.token}"}
        try:
            async with (
                httpx2.AsyncClient(transport=self._transport, headers=headers, timeout=60.0) as client,
                streamable_http_client(self.url, http_client=client) as (read, write),
                ClientSession(read, write) as session,
            ):
                init = await session.initialize()
                self._add(
                    "mcp initialize",
                    "PASS",
                    f"{init.server_info.name} {init.server_info.version}, protocol {init.protocol_version}",
                )
                names = sorted(tool.name for tool in (await session.list_tools()).tools)
                writes = [name for name in names if any(marker in name for marker in _WRITE_MARKERS)]
                if writes:
                    self._add("tools/list", "FAIL", f"write-capable tools exposed: {writes}")
                elif not names:
                    self._add("tools/list", "WARN", "no tools exposed")
                else:
                    self._add("tools/list", "PASS", f"{len(names)} read-only tools: {', '.join(names)}")
                if call:
                    result = await session.call_tool(call, arguments)
                    text = " ".join(
                        item.text for item in result.content if isinstance(item, types.TextContent)
                    )
                    preview = text[:200] + ("..." if len(text) > 200 else "")
                    self._add(f"tools/call {call}", "FAIL" if result.is_error else "PASS", preview)
        except Exception as exc:  # Report any transport or protocol failure as a FAIL line.
            self._add("mcp session", "FAIL", f"{type(exc).__name__}: {exc}"[:300])
