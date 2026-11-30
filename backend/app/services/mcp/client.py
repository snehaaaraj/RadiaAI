"""Server-side-enforced MCP client adapter for the chat integration.

This is the only thing in the backend allowed to talk to mcp-radia. It wraps
:class:`~app.services.mcp.transport.MCPTransport` with the safety rules the
chat orchestration layer depends on and must not reimplement itself:

  - tool discovery through the protocol (never a hard-coded tool list)
  - a server-side allowlist, enforced regardless of what the model requests
  - JSON-Schema validation of arguments before they ever reach mcp-radia
  - per-call size and time bounds
  - one shared, reused MCP session instead of one per tool call
  - every failure mode (disabled, unreachable, malformed, oversized, rejected)
    raised as a typed :mod:`app.services.mcp.errors` exception the caller can
    turn into a safe user-facing message
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import replace
from urllib.parse import urlsplit

import anyio

from app.core.config import MCPSettings
from app.core.logging import get_logger
from app.services.mcp.errors import (
    MCPDisabledError,
    MCPError,
    MCPToolArgumentsInvalidError,
    MCPToolExecutionError,
    MCPToolNotAllowedError,
    MCPUnavailableError,
)
from app.services.mcp.schema_validation import SchemaValidationError, validate
from app.services.mcp.transport import MCPToolCallResult, MCPToolDescriptor, MCPTransport

logger = get_logger(__name__)

#: Headers carrying a signed-in user's linked Jama OAuth credentials, read by
#: mcp-radia's per-user credential passthrough (see mcp-radia/mcp_radia/tools/_identity.py).
#: Must match that module's header names exactly.
_JAMA_CLIENT_ID_HEADER = "X-Radia-Jama-Client-Id"
_JAMA_CLIENT_SECRET_HEADER = "X-Radia-Jama-Client-Secret"  # noqa: S105 (header name, not a secret)
_VIOLET_API_KEY_HEADER = "X-Radia-Violet-Api-Key"

#: Non-``jama_`` tools that also read Jama and honor the per-user credential headers.
_JAMA_IDENTITY_TOOLS = frozenset({"list_related_items"})

#: Per-tool argument values chat may use, narrowing what mcp-radia itself accepts.
#: ``list_related_items`` can also read Jira/Confluence, but those run on mcp-radia's
#: shared Atlassian credential (per-user Atlassian linking is on hold), so chat is
#: limited to Jama, which runs as the signed-in user's own linked account.
_CHAT_ARGUMENT_RESTRICTIONS: dict[str, dict[str, tuple[str, ...]]] = {
    "list_related_items": {"system": ("jama",)},
}


def _contains_credential(value: object, credential: str) -> bool:
    if isinstance(value, str):
        return credential in value
    if isinstance(value, dict):
        return any(
            _contains_credential(key, credential) or _contains_credential(item, credential)
            for key, item in value.items()
        )
    if isinstance(value, list):
        return any(_contains_credential(item, credential) for item in value)
    return False


def _restrict_schema(descriptor: MCPToolDescriptor) -> MCPToolDescriptor:
    """Return ``descriptor`` with its schema's enums narrowed to the chat restrictions."""
    restrictions = _CHAT_ARGUMENT_RESTRICTIONS.get(descriptor.name)
    properties = (descriptor.input_schema or {}).get("properties")
    if not restrictions or not isinstance(properties, dict):
        return descriptor
    narrowed = dict(properties)
    for argument, allowed in restrictions.items():
        spec = narrowed.get(argument)
        if isinstance(spec, dict):
            narrowed[argument] = {**spec, "enum": list(allowed)}
    return replace(descriptor, input_schema={**descriptor.input_schema, "properties": narrowed})


class MCPClientAdapter:
    """Chat-facing façade over one mcp-radia server.

    One instance is created at application startup and shared across
    requests (see the DI container), so every chat request reuses the same
    MCP session rather than paying a fresh handshake each time.
    """

    def __init__(self, settings: MCPSettings) -> None:
        self._settings = settings
        self._transport: MCPTransport | None = None
        self._tools: dict[str, MCPToolDescriptor] | None = None
        self._tools_loaded_at = 0.0
        self._lock = asyncio.Lock()

    @property
    def enabled(self) -> bool:
        return self._settings.is_configured

    def _require_enabled(self) -> MCPTransport:
        if not self.enabled:
            raise MCPDisabledError("MCP is disabled or not fully configured.")
        if self._transport is None:
            self._transport = MCPTransport(
                self._settings.server_url,
                service_token=self._settings.service_token,
                connect_timeout=self._settings.connect_timeout_seconds,
                read_timeout=self._settings.read_timeout_seconds,
                max_response_bytes=self._settings.max_response_bytes,
            )
        return self._transport

    async def aclose(self) -> None:
        if self._transport is not None:
            await self._transport.aclose()
            self._transport = None
        self._tools = None

    async def available_tools(
        self, *, refresh_after_seconds: float | None = None
    ) -> list[MCPToolDescriptor]:
        """Return the approved subset of tools mcp-radia advertises.

        Discovers tools via ``tools/list`` (never a hard-coded list), then
        intersects with ``MCPSettings.allowed_tools`` - a tool mcp-radia adds
        tomorrow is invisible to chat until an operator explicitly allows it.
        Cached for the process lifetime by default. Callers may opt into a
        bounded cache age when they need to discover upstream tool changes.
        """
        if not self.enabled:
            return []

        def needs_refresh() -> bool:
            return self._tools is None or (
                refresh_after_seconds is not None
                and time.monotonic() - self._tools_loaded_at >= refresh_after_seconds
            )

        if needs_refresh():
            async with self._lock:
                if needs_refresh():
                    transport = self._require_enabled()
                    try:
                        with anyio.fail_after(self._settings.connect_timeout_seconds + 5):
                            discovered = await transport.list_tools()
                    except TimeoutError as exc:
                        raise MCPUnavailableError("Timed out discovering MCP tools.") from exc
                    self._tools = {t.name: t for t in discovered}
                    self._tools_loaded_at = time.monotonic()
                    logger.info(
                        "mcp_tools_discovered",
                        discovered=sorted(self._tools),
                        allowed=sorted(self._settings.allowed_tools),
                    )
        tools = self._tools
        if tools is None:
            raise MCPUnavailableError("The MCP tool catalogue is unavailable.")
        allowed = set(self._settings.allowed_tools)
        return [_restrict_schema(tool) for name, tool in tools.items() if name in allowed]

    async def call_tool(
        self,
        name: str,
        arguments: dict[str, object],
        *,
        jama_client_id: str | None = None,
        jama_client_secret: str | None = None,
        violet_api_key: str | None = None,
    ) -> MCPToolCallResult:
        """Validate and execute one tool call, enforcing the allowlist and schema.

        Raises :class:`MCPToolNotAllowedError` for anything not on the
        allowlist - including a perfectly valid mcp-radia tool the operator
        has not approved - and :class:`MCPToolArgumentsInvalidError` when the
        arguments do not satisfy the tool's own declared JSON Schema. Neither
        reaches mcp-radia: both are rejected here, before the network call.
        """
        if not self.enabled:
            raise MCPDisabledError("MCP is disabled or not fully configured.")

        tools = {t.name: t for t in await self.available_tools()}
        descriptor = tools.get(name)
        if descriptor is None:
            logger.warning("mcp_tool_not_allowed", tool=name)
            raise MCPToolNotAllowedError(f"Tool '{name}' is not approved for chat use.")

        self._validate_arguments(descriptor, arguments)
        self._enforce_restrictions(name, arguments)

        extra_headers: dict[str, str] = {}
        reads_jama = name.startswith("jama_") or name in _JAMA_IDENTITY_TOOLS
        if reads_jama and jama_client_id and jama_client_secret:
            extra_headers[_JAMA_CLIENT_ID_HEADER] = jama_client_id
            extra_headers[_JAMA_CLIENT_SECRET_HEADER] = jama_client_secret
        if (
            name.startswith("violet_")
            and self._settings.violet_personal_keys_enabled
            and not violet_api_key
        ):
            raise MCPToolExecutionError(
                "Your Violet account is not connected. Connect your personal Violet API key "
                "in Radia settings."
            )
        if name.startswith("violet_") and violet_api_key:
            if urlsplit(self._settings.server_url).scheme.lower() != "https":
                raise MCPUnavailableError(
                    "Individual Violet credentials require an HTTPS MCP service URL."
                )
            extra_headers[_VIOLET_API_KEY_HEADER] = violet_api_key

        transport = self._require_enabled()
        try:
            with anyio.fail_after(self._settings.read_timeout_seconds + 2):
                result = await transport.call_tool(name, arguments, extra_headers=extra_headers)
        except TimeoutError as exc:
            raise MCPUnavailableError(f"Tool '{name}' timed out.") from exc
        except MCPError as exc:
            if name.startswith("violet_") and violet_api_key:
                logger.info("violet_transport_failed", error_type=type(exc).__name__)
                raise MCPUnavailableError("Violet could not complete the request.") from None
            raise

        if (
            name.startswith("violet_")
            and violet_api_key
            and (
                violet_api_key in result.text
                or _contains_credential(result.structured_content, violet_api_key)
            )
        ):
            logger.error("violet_tool_response_contained_credential", tool=name)
            raise MCPToolExecutionError("Violet returned an unsafe response.")
        if result.is_error and name.startswith("violet_") and violet_api_key:
            raise MCPToolExecutionError("Violet could not complete the request.")
        if result.is_error:
            raise MCPToolExecutionError(result.text or f"Tool '{name}' failed.")
        return result

    @staticmethod
    def _enforce_restrictions(name: str, arguments: dict[str, object]) -> None:
        """Re-check chat argument restrictions, independent of the schema the model saw."""
        for argument, allowed in _CHAT_ARGUMENT_RESTRICTIONS.get(name, {}).items():
            value = arguments.get(argument)
            if isinstance(value, str) and value.strip().lower() in allowed:
                continue
            raise MCPToolArgumentsInvalidError(
                f"Argument '{argument}' for '{name}' must be one of: {', '.join(allowed)}."
            )

    @staticmethod
    def _validate_arguments(descriptor: MCPToolDescriptor, arguments: dict[str, object]) -> None:
        schema = descriptor.input_schema
        if not schema:
            return
        try:
            validate(arguments, schema)
        except SchemaValidationError as exc:
            raise MCPToolArgumentsInvalidError(
                f"Arguments for '{descriptor.name}' failed validation: {exc.message}"
            ) from exc
