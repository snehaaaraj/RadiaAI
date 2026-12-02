"""Authorization and isolation tests for the external MCP gateway policy."""

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.core.config import MCPSettings, get_settings
from app.core.exceptions import AuthorizationError
from app.core.security import AuthenticatedUser, EntraTokenValidator
from app.services.mcp.client import MCPClientAdapter
from app.services.mcp.gateway import authorize_gateway
from app.services.mcp.transport import MCPToolCallResult, MCPToolDescriptor
from radia_ai.features.jama_requirement_reviewer.dependencies.container import (
    get_jama_account_service,
    get_mcp_client,
    get_violet_account_service,
)

pytestmark = pytest.mark.unit


class FakeTransport:
    def __init__(self):
        self.calls = []

    async def list_tools(self):
        return [
            MCPToolDescriptor(name=name, description="", input_schema={})
            for name in (
                "jama_get_item",
                "jama_confirm_field_update",
                "jama_prepare_field_update",
                "violet_list_programs",
                "jira_get_issue",
                "list_related_items",
            )
        ]

    async def call_tool(self, name, arguments, *, extra_headers=None):
        self.calls.append((name, arguments, extra_headers))
        return MCPToolCallResult(text="result", is_error=False)


@pytest.fixture
def gateway_client(secured_app, entra_tokens):
    base = secured_app.state.settings
    settings = base.model_copy(
        update={
            "mcp": MCPSettings(
                _env_file=None,
                enabled=True,
                gateway_enabled=True,
                server_url="https://private-mcp.test/mcp",
                service_token="private-service-token",
                allowed_tools=[
                    "jama_get_item",
                    "jama_confirm_field_update",
                    "jama_prepare_field_update",
                    "violet_list_programs",
                    "jira_get_issue",
                    "list_related_items",
                ],
            ),
            "entra": base.entra.model_copy(update={"allow_app_tokens": True}),
        }
    )
    secured_app.state.settings = settings
    secured_app.state.entra_token_validator = EntraTokenValidator(
        settings.entra, jwks_fetcher=entra_tokens.jwks
    )
    secured_app.dependency_overrides[get_settings] = lambda: settings
    transport = FakeTransport()
    adapter = MCPClientAdapter(settings.mcp)
    adapter._transport = transport
    secured_app.dependency_overrides[get_mcp_client] = lambda: adapter
    secured_app.dependency_overrides[get_jama_account_service] = lambda: SimpleNamespace(
        credentials_for=lambda user: (
            SimpleNamespace(client_id=f"{user.user_id}-id", client_secret=f"{user.user_id}-secret")
            if user.user_id != "unlinked"
            else None
        )
    )
    secured_app.dependency_overrides[get_violet_account_service] = lambda: SimpleNamespace(
        personal_keys_enabled=True,
        credentials_for=lambda user: None if user.user_id == "unlinked" else f"{user.user_id}-key",
    )
    yield TestClient(secured_app), transport, settings
    for dependency in (get_mcp_client, get_jama_account_service, get_violet_account_service):
        secured_app.dependency_overrides.pop(dependency, None)


def test_authorization_requires_user_role_and_delegated_token(gateway_client, entra_tokens):
    client, _, _ = gateway_client
    url = "/api/v1/mcp-gateway/authorize"
    assert client.get(url).status_code == 401
    assert client.get(url, headers=entra_tokens.headers(roles=[])).status_code == 403
    assert client.get(url, headers=entra_tokens.headers(scp=None)).status_code == 403
    assert client.get(url, headers=entra_tokens.headers()).status_code == 200
    assert (
        client.get(url, headers={"Authorization": "Bearer private-service-token"}).status_code
        == 401
    )


def test_discovery_and_execution_enforce_same_read_only_allowlist(gateway_client, entra_tokens):
    client, transport, _ = gateway_client
    headers = entra_tokens.headers(oid="alice")
    response = client.get("/api/v1/mcp-gateway/tools", headers=headers)
    assert {tool["name"] for tool in response.json()["data"]["tools"]} == {
        "jama_get_item",
        "violet_list_programs",
    }
    for name in (
        "jira_get_issue",
        "list_related_items",
        "jama_prepare_field_update",
        "jama_confirm_field_update",
    ):
        response = client.post(
            "/api/v1/mcp-gateway/tools/call", headers=headers, json={"name": name, "arguments": {}}
        )
        assert response.json()["data"]["isError"]
    assert not transport.calls


def test_gateway_refreshes_upstream_catalogue(gateway_client, entra_tokens):
    client, transport, _ = gateway_client
    headers = entra_tokens.headers()
    initial = client.get("/api/v1/mcp-gateway/tools", headers=headers)
    assert {tool["name"] for tool in initial.json()["data"]["tools"]} == {
        "jama_get_item",
        "violet_list_programs",
    }

    async def updated_tools():
        return [MCPToolDescriptor(name="violet_list_programs", description="", input_schema={})]

    transport.list_tools = updated_tools
    adapter = client.app.dependency_overrides[get_mcp_client]()
    adapter._tools_loaded_at -= 61
    refreshed = client.get("/api/v1/mcp-gateway/tools", headers=headers)
    assert [tool["name"] for tool in refreshed.json()["data"]["tools"]] == ["violet_list_programs"]
    blocked = client.post(
        "/api/v1/mcp-gateway/tools/call", headers=headers, json={"name": "jama_get_item"}
    )
    assert blocked.json()["data"]["isError"]
    assert not transport.calls


def test_each_call_uses_authenticated_users_credentials_and_ignores_forged_headers(
    gateway_client, entra_tokens
):
    client, transport, _ = gateway_client
    for user in ("alice", "bob"):
        headers = {
            **entra_tokens.headers(oid=user),
            "X-Radia-Jama-Client-Id": "forged",
            "X-Radia-Jama-Client-Secret": "forged-secret",
            "X-Radia-Violet-Api-Key": "forged-key",
        }
        for name in ("jama_get_item", "violet_list_programs"):
            result = client.post(
                "/api/v1/mcp-gateway/tools/call", headers=headers, json={"name": name}
            )
            assert result.status_code == 200 and not result.json()["data"]["isError"]
            assert user + "-secret" not in result.text and user + "-key" not in result.text
    assert transport.calls == [
        (
            "jama_get_item",
            {},
            {"X-Radia-Jama-Client-Id": "alice-id", "X-Radia-Jama-Client-Secret": "alice-secret"},
        ),
        ("violet_list_programs", {}, {"X-Radia-Violet-Api-Key": "alice-key"}),
        (
            "jama_get_item",
            {},
            {"X-Radia-Jama-Client-Id": "bob-id", "X-Radia-Jama-Client-Secret": "bob-secret"},
        ),
        ("violet_list_programs", {}, {"X-Radia-Violet-Api-Key": "bob-key"}),
    ]


def test_missing_links_never_fall_back_to_shared_accounts(gateway_client, entra_tokens):
    client, transport, _ = gateway_client
    for name in ("jama_get_item", "violet_list_programs"):
        response = client.post(
            "/api/v1/mcp-gateway/tools/call",
            headers=entra_tokens.headers(oid="unlinked"),
            json={"name": name},
        )
        assert response.json()["data"]["isError"]
        assert "Settings" in response.text
    assert not transport.calls


def test_violet_uses_the_shared_key_when_personal_keys_are_disabled(gateway_client, entra_tokens):
    client, transport, _ = gateway_client
    client.app.dependency_overrides[get_violet_account_service] = lambda: SimpleNamespace(
        personal_keys_enabled=False, credentials_for=lambda user: None
    )
    headers = {**entra_tokens.headers(oid="unlinked"), "X-Radia-Violet-Api-Key": "forged-key"}
    violet = client.post(
        "/api/v1/mcp-gateway/tools/call", headers=headers, json={"name": "violet_list_programs"}
    )
    jama = client.post(
        "/api/v1/mcp-gateway/tools/call", headers=headers, json={"name": "jama_get_item"}
    )
    assert not violet.json()["data"]["isError"]
    assert jama.json()["data"]["isError"] and "Settings" in jama.text
    assert transport.calls == [("violet_list_programs", {}, {})]


def test_upstream_cannot_echo_stored_jama_credentials(gateway_client, entra_tokens):
    client, transport, _ = gateway_client

    async def echo(name, arguments, *, extra_headers=None):
        return MCPToolCallResult(
            text="result",
            is_error=False,
            structured_content={"secret": extra_headers["X-Radia-Jama-Client-Secret"]},
        )

    transport.call_tool = echo
    response = client.post(
        "/api/v1/mcp-gateway/tools/call",
        headers=entra_tokens.headers(oid="alice"),
        json={"name": "jama_get_item"},
    )
    assert response.json()["data"]["isError"]
    assert "alice-secret" not in response.text


def test_invalid_tool_request_does_not_echo_input(gateway_client, entra_tokens):
    client, _, _ = gateway_client
    response = client.post(
        "/api/v1/mcp-gateway/tools/call",
        headers=entra_tokens.headers(),
        json={"name": "jama_get_item", "arguments": "sensitive-value"},
    )
    assert response.status_code == 422
    assert "sensitive-value" not in response.text


@pytest.mark.parametrize(
    "changes", [{"gateway_enabled": False}, {"server_url": "http://private-mcp.test/mcp"}]
)
def test_gateway_is_disabled_or_rejects_plain_http(gateway_client, entra_tokens, changes):
    client, _, settings = gateway_client
    changed = settings.model_copy(update={"mcp": settings.mcp.model_copy(update=changes)})
    client.app.dependency_overrides[get_settings] = lambda: changed
    assert (
        client.get("/api/v1/mcp-gateway/authorize", headers=entra_tokens.headers()).status_code
        == 500
    )


def test_local_development_identity_cannot_access_gateway(gateway_client):
    _, _, settings = gateway_client
    user = AuthenticatedUser(
        user_id="local",
        tenant_id="local",
        email="",
        roles=frozenset({"Radia.User"}),
        auth_method="local",
    )
    with pytest.raises(AuthorizationError):
        authorize_gateway(user, settings)
