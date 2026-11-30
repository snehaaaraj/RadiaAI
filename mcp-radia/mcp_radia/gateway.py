"""Experimental read-only MCP protocol gateway backed by Radia's user authorization API."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import TYPE_CHECKING, Any
from urllib.parse import urlsplit

import httpx2
from mcp import types
from mcp.server.lowlevel import Server
from mcp.server.transport_security import TransportSecuritySettings
from pydantic_settings import BaseSettings, SettingsConfigDict
from starlette.datastructures import Headers
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from mcp_radia import __version__
from mcp_radia.config import ENV_FILE
from mcp_radia.logging import get_logger

logger = get_logger(__name__)

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from mcp.server.context import ServerRequestContext
    from starlette.applications import Starlette
    from starlette.requests import Request
    from starlette.types import ASGIApp, Receive, Scope, Send


class GatewaySettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="RADIA_GATEWAY_", env_file=ENV_FILE, extra="ignore")

    backend_url: str = ""
    allowed_hosts: str = ""
    allowed_origins: str = ""
    public_url: str = ""
    authorization_server: str = ""
    required_scope: str = ""
    resource_name: str = "Radia AI MCP"


class GatewayBackend:
    """Forward only the end-user bearer token to the same Radia resource server."""

    def __init__(self, base_url: str, *, client: httpx2.AsyncClient | None = None) -> None:
        parsed = urlsplit(base_url)
        if (
            parsed.scheme.lower() != "https"
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("The gateway backend URL must be an absolute HTTPS URL.")
        self._base_url = base_url.rstrip("/")
        self._client = client or httpx2.AsyncClient(timeout=30.0)
        self._owns_client = client is None

    async def close(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def request(
        self, method: str, path: str, authorization: str, body: dict[str, Any] | None = None
    ) -> httpx2.Response:
        return await self._client.request(
            method,
            f"{self._base_url}/api/v1/mcp-gateway/{path}",
            headers={"Authorization": authorization},
            json=body,
        )


class _AuthenticateEveryRequest:
    def __init__(
        self,
        app: ASGIApp,
        backend: GatewayBackend,
        *,
        metadata_paths: frozenset[str],
        challenge: str,
        allowed_hosts: frozenset[str],
        allowed_origins: frozenset[str],
    ) -> None:
        self._app = app
        self._backend = backend
        self._metadata_paths = metadata_paths
        self._challenge = challenge
        self._allowed_hosts = allowed_hosts
        self._allowed_origins = allowed_origins

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        if scope["method"] == "GET" and scope["path"] in self._metadata_paths:
            headers = Headers(scope=scope)
            if headers.get("host", "").casefold() not in self._allowed_hosts:
                await Response("Misdirected request.", status_code=421)(scope, receive, send)
                return
            origin = headers.get("origin")
            if origin and self._allowed_origins and origin not in self._allowed_origins:
                await Response("Origin not allowed.", status_code=403)(scope, receive, send)
                return
            await self._app(scope, receive, send)
            return
        authorization = Headers(scope=scope).get("authorization", "")
        scheme, separator, token = authorization.partition(" ")
        if not separator or scheme.lower() != "bearer" or not token.strip():
            response = Response(
                "A delegated user token is required.",
                status_code=401,
                headers={"WWW-Authenticate": self._challenge},
            )
            await response(scope, receive, send)
            return
        try:
            result = await self._backend.request("GET", "authorize", authorization)
        except httpx2.HTTPError:
            logger.warning("gateway_authorization_backend_unavailable")
            await Response("Authorization service unavailable.", status_code=503)(scope, receive, send)
            return
        if result.status_code != 200:
            code = result.status_code if result.status_code in (401, 403) else 503
            response_headers = {"WWW-Authenticate": self._challenge} if code == 401 else None
            await Response(
                "Gateway authorization failed.", status_code=code, headers=response_headers
            )(scope, receive, send)
            return
        await self._app(scope, receive, send)


def build_gateway_app(
    backend_url: str,
    *,
    allowed_hosts: list[str],
    public_url: str,
    authorization_server: str,
    required_scope: str,
    resource_name: str = "Radia AI MCP",
    allowed_origins: list[str] | None = None,
    backend: GatewayBackend | None = None,
) -> Starlette:
    """Build the stateless, read-only MCP gateway with Entra OAuth discovery."""
    if not allowed_hosts:
        raise ValueError("At least one gateway host must be configured.")
    public_origin = _validate_public_origin(public_url, allowed_hosts)
    issuer = _validate_https_url(authorization_server, "authorization server")
    issuer_path = [segment for segment in urlsplit(issuer).path.split("/") if segment]
    if (
        len(issuer_path) != 2
        or issuer_path[1].casefold() != "v2.0"
        or issuer_path[0].casefold() in {"common", "organizations", "consumers"}
    ):
        raise ValueError(
            "The gateway authorization server must be a tenant-specific Entra v2.0 issuer."
        )
    scope = required_scope.strip()
    if not scope or any(ord(char) < 33 or ord(char) > 126 or char in {'"', "\\"} for char in scope):
        raise ValueError("The gateway OAuth scope must be a single printable OAuth scope.")
    if not resource_name.strip():
        raise ValueError("The gateway resource name must not be empty.")

    bridge = backend or GatewayBackend(backend_url)
    resource_url = f"{public_origin}/mcp"
    metadata_url = f"{public_origin}/.well-known/oauth-protected-resource"
    metadata_paths = frozenset(
        {"/.well-known/oauth-protected-resource", "/.well-known/oauth-protected-resource/mcp"}
    )
    metadata = {
        "resource": resource_url,
        "authorization_servers": [issuer],
        "scopes_supported": [scope],
        "bearer_methods_supported": ["header"],
        "resource_name": resource_name.strip(),
    }
    challenge = f'Bearer resource_metadata="{metadata_url}", scope="{scope}"'

    def authorization(ctx: ServerRequestContext[Any]) -> str:
        headers = getattr(ctx.request, "headers", {})
        return str(headers.get("authorization", ""))

    async def list_tools(
        ctx: ServerRequestContext[Any], params: types.PaginatedRequestParams | None
    ) -> types.ListToolsResult:
        try:
            response = await bridge.request("GET", "tools", authorization(ctx))
            response.raise_for_status()
            return types.ListToolsResult.model_validate(response.json()["data"])
        except (httpx2.HTTPError, ValueError, KeyError) as exc:
            logger.warning("gateway_discovery_failed", error_type=type(exc).__name__)
            raise RuntimeError("Tool discovery is temporarily unavailable.") from None

    async def call_tool(
        ctx: ServerRequestContext[Any], params: types.CallToolRequestParams
    ) -> types.CallToolResult:
        try:
            response = await bridge.request(
                "POST",
                "tools/call",
                authorization(ctx),
                {"name": params.name, "arguments": params.arguments or {}},
            )
            response.raise_for_status()
            return types.CallToolResult.model_validate(response.json()["data"])
        except (httpx2.HTTPError, ValueError, KeyError) as exc:
            logger.warning("gateway_call_failed", error_type=type(exc).__name__)
            return types.CallToolResult(
                content=[types.TextContent(type="text", text="The tool request failed.")],
                is_error=True,
            )

    server: Server[Any] = Server(
        "radia-read-only",
        version=__version__,
        instructions="Jama and Violet tools are read-only and use your linked Radia accounts.",
        on_list_tools=list_tools,
        on_call_tool=call_tool,
    )
    app = server.streamable_http_app(
        stateless_http=True,
        json_response=True,
        max_request_body_size=256_000,
        transport_security=TransportSecuritySettings(
            allowed_hosts=allowed_hosts,
            allowed_origins=allowed_origins or [],
        ),
    )

    async def get_resource_metadata(request: Request) -> JSONResponse:
        return JSONResponse(metadata)

    for path in sorted(metadata_paths):
        app.router.routes.append(Route(path, get_resource_metadata, methods=["GET"]))

    sdk_lifespan = app.router.lifespan_context

    @asynccontextmanager
    async def lifespan(application: Starlette) -> AsyncIterator[Any]:
        try:
            async with sdk_lifespan(application) as state:
                yield state
        finally:
            await bridge.close()

    app.router.lifespan_context = lifespan
    app.add_middleware(
        _AuthenticateEveryRequest,
        backend=bridge,
        metadata_paths=metadata_paths,
        challenge=challenge,
        allowed_hosts=frozenset(host.strip().casefold() for host in allowed_hosts),
        allowed_origins=frozenset(origin.strip() for origin in (allowed_origins or [])),
    )
    return app


def _validate_https_url(value: str, label: str) -> str:
    parsed = urlsplit(value.strip())
    try:
        _port = parsed.port
    except ValueError as exc:
        raise ValueError(f"The gateway {label} must use a valid port.") from exc
    if (
        parsed.scheme.lower() != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError(f"The gateway {label} must be an absolute HTTPS URL.")
    return value.strip().rstrip("/")


def _validate_public_origin(value: str, allowed_hosts: list[str]) -> str:
    origin = _validate_https_url(value, "public URL")
    parsed = urlsplit(origin)
    if parsed.path not in ("", "/"):
        raise ValueError("The gateway public URL must be an HTTPS origin without a path.")
    if parsed.netloc.casefold() not in {host.strip().casefold() for host in allowed_hosts}:
        raise ValueError("The gateway public URL host must be included in allowed hosts.")
    return f"https://{parsed.netloc}"
