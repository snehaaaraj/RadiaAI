"""Authorization policy for the experimental external MCP gateway."""

from urllib.parse import urlsplit

from anyio import to_thread

from app.core.config import AppSettings
from app.core.exceptions import AuthorizationError, ConfigurationError
from app.core.logging import get_logger
from app.core.security import AuthenticatedUser
from app.services.mcp.client import MCPClientAdapter, _contains_credential
from app.services.mcp.errors import MCPError
from app.services.mcp.transport import MCPToolCallResult, MCPToolDescriptor
from app.services.mcp.violet_accounts import VioletAccountService
from radia_ai.features.jama_requirement_reviewer.services.jama_account_service import (
    JamaAccountService,
)

logger = get_logger(__name__)

_TOOL_CACHE_SECONDS = 60.0

READ_ONLY_TOOLS = frozenset(
    {
        "jama_get_item",
        "jama_search",
        "jama_get_children",
        "jama_get_relationships",
        "jama_list_projects",
        "jama_list_item_versions",
        "jama_get_item_version",
        "jama_get_item_type",
        "jama_get_picklist",
        "violet_get_instructions",
        "violet_explore_entities",
        "violet_get_explore_column_values",
        "violet_get_schema_model",
        "violet_get_relationship_model",
        "violet_get_entity_relationships",
        "violet_get_entities_by_ids",
        "violet_list_programs",
        "violet_list_requirements",
        "violet_get_requirement",
    }
)


class GatewayToolError(Exception):
    """A safe, user-facing tool failure."""


def authorize_gateway(user: AuthenticatedUser, settings: AppSettings) -> None:
    if not settings.mcp.gateway_enabled:
        raise ConfigurationError("The MCP gateway is not enabled.")
    if user.auth_method != "entra" or user.is_app:
        raise AuthorizationError("The MCP gateway requires a delegated Microsoft user token.")
    if not settings.entra.is_configured:
        raise ConfigurationError("Microsoft Entra authentication is not configured.")
    if (
        not settings.mcp.is_configured
        or urlsplit(settings.mcp.server_url).scheme.lower() != "https"
    ):
        raise ConfigurationError("The MCP gateway requires a configured HTTPS private MCP service.")


class GatewayPolicy:
    def __init__(
        self,
        client: MCPClientAdapter,
        jama: JamaAccountService,
        violet: VioletAccountService,
    ) -> None:
        self._client = client
        self._jama = jama
        self._violet = violet

    async def tools(self) -> list[MCPToolDescriptor]:
        try:
            return [
                tool
                for tool in await self._client.available_tools(
                    refresh_after_seconds=_TOOL_CACHE_SECONDS
                )
                if tool.name in READ_ONLY_TOOLS
            ]
        except MCPError as exc:
            logger.info("gateway_tool_discovery_failed", error_type=type(exc).__name__)
            raise GatewayToolError("Tool discovery is temporarily unavailable.") from None

    async def call(
        self, user: AuthenticatedUser, name: str, arguments: dict[str, object]
    ) -> MCPToolCallResult:
        if name not in {tool.name for tool in await self.tools()}:
            raise GatewayToolError("This tool is not available through the MCP gateway.")

        jama_id = None
        jama_secret = None
        violet_key = None
        if name.startswith("jama_"):
            credentials = await to_thread.run_sync(lambda: self._jama.credentials_for(user))
            if credentials is None:
                raise GatewayToolError("Link your Jama account in Radia Settings first.")
            jama_id, jama_secret = credentials.client_id, credentials.client_secret
        elif self._violet.personal_keys_enabled:
            violet_key = await to_thread.run_sync(lambda: self._violet.credentials_for(user))
            if not violet_key:
                raise GatewayToolError("Link your personal Violet key in Radia Settings first.")
        # Otherwise no key is forwarded and mcp-radia uses its shared VIOLET_API_KEY.

        try:
            result = await self._client.call_tool(
                name,
                arguments,
                jama_client_id=jama_id,
                jama_client_secret=jama_secret,
                violet_api_key=violet_key,
            )
        except MCPError as exc:
            logger.info("gateway_tool_call_failed", tool=name, error_type=type(exc).__name__)
            raise GatewayToolError("The tool could not complete the request.") from None
        for secret in (jama_id, jama_secret, violet_key):
            if secret and (
                _contains_credential(result.text, secret)
                or _contains_credential(result.structured_content, secret)
            ):
                logger.error("gateway_tool_response_contained_credential", tool=name)
                raise GatewayToolError("The tool returned an unsafe response.")
        return result
