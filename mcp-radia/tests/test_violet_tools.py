"""Violet tools exercised through real in-memory MCP framing."""

import json
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import anyio
import pytest
from starlette.testclient import TestClient

from mcp_radia.auth import require_service_token
from mcp_radia.config import ServerSettings
from mcp_radia.connectors.errors import (
    ConnectorAuthError,
    ConnectorServiceError,
)
from mcp_radia.connectors.jama import JamaClient, JamaSettings
from mcp_radia.connectors.violet import VioletMCPClient, VioletSettings
from mcp_radia.server import build_server
from tests.conftest import connected_client

pytestmark = pytest.mark.unit


def test_violet_defaults_to_violetgov(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("VIOLET_SERVER_URL", raising=False)

    settings = VioletSettings(_env_file=None)

    assert settings.server_url == "https://mcp.violetgov.com/mcp"


def test_violet_endpoint_can_be_overridden(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VIOLET_SERVER_URL", "https://mcp.violetlabs.com/mcp")

    settings = VioletSettings(_env_file=None)

    assert settings.server_url == "https://mcp.violetlabs.com/mcp"


class FakeVioletTransport:
    """Records the remote call and optionally returns or raises a test outcome."""

    def __init__(
        self,
        *,
        result: dict[str, Any] | None = None,
        error: Exception | None = None,
        delay_forever: bool = False,
    ) -> None:
        self.result = result or {"programs": []}
        self.error = error
        self.delay_forever = delay_forever
        self.calls: list[tuple[str, dict[str, Any]]] = []

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        self.calls.append((name, arguments))
        if self.delay_forever:
            await anyio.sleep_forever()
        if self.error is not None:
            raise self.error
        return self.result


def _server(transport: FakeVioletTransport | None, *, api_key: str = "test-api-key"):
    settings = ServerSettings(_env_file=None, environment="test", log_level="DEBUG")
    jama = JamaClient(JamaSettings(_env_file=None, base_url=""))
    violet = VioletMCPClient(
        VioletSettings(_env_file=None, api_key=api_key, timeout_seconds=0.02),
        transport=transport,
    )
    return build_server(settings, jama_client=jama, violet_client=violet)


async def test_violet_tool_calls_remote_tool_and_returns_structured_result() -> None:
    fake = FakeVioletTransport(result={"programs": [{"id": "p-1", "name": "Flight"}]})

    async with connected_client(_server(fake)) as session:
        result = await session.call_tool("violet_list_programs", {})

    assert result.is_error is not True
    assert result.structured_content == {"programs": [{"id": "p-1", "name": "Flight"}]}
    assert fake.calls == [("listPrograms", {})]


def test_http_violet_calls_are_scoped_to_trusted_user_keys(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[tuple[str, str]] = []

    class UserTransport:
        def __init__(self, key: str) -> None:
            self.key = key

        async def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
            seen.append((self.key, name))
            if self.key == "invalid-key":
                raise ConnectorAuthError("Violet rejected the API key.", system="violet")
            return {"programs": [{"id": {"user-a": "program-a", "user-b": "program-b"}[self.key]}]}

    def scoped_client(_client: VioletMCPClient, key: str) -> VioletMCPClient:
        return VioletMCPClient(
            VioletSettings(_env_file=None, api_key=key),
            transport=UserTransport(key),
        )

    monkeypatch.setattr(VioletMCPClient, "with_api_key", scoped_client)
    shared = FakeVioletTransport(result={"programs": [{"id": "shared"}]})
    violet = VioletMCPClient(
        VioletSettings(_env_file=None, api_key="shared-key", require_user_api_key=True),
        transport=shared,
    )
    server = build_server(
        ServerSettings(_env_file=None, service_token="test-token"),
        jama_client=JamaClient(JamaSettings(_env_file=None, base_url="")),
        violet_client=violet,
    )
    app = require_service_token(
        server.streamable_http_app(stateless_http=True, streamable_http_path="/mcp"),
        token="test-token",
    )
    headers = {
        "Authorization": "Bearer test-token",
        "Accept": "application/json, text/event-stream",
    }
    request = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": "violet_list_programs", "arguments": {}},
    }

    with TestClient(app, base_url="http://localhost:8081") as client:
        denied = client.post(
            "/mcp",
            json=request,
            headers={"Accept": headers["Accept"], "X-Radia-Violet-Api-Key": "user-a"},
        )
        def call_for(key: str):
            return client.post(
                "/mcp", json=request, headers={**headers, "X-Radia-Violet-Api-Key": key}
            )

        with ThreadPoolExecutor(max_workers=2) as pool:
            alice, bob = list(pool.map(call_for, ("user-a", "user-b")))
        invalid = client.post(
            "/mcp", json=request, headers={**headers, "X-Radia-Violet-Api-Key": "invalid-key"}
        )
        missing = client.post("/mcp", json=request, headers=headers)
        catalogue = client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
            headers=headers,
        )

    assert denied.status_code == 401
    assert '"program-a"' in alice.text and '"program-b"' not in alice.text
    assert '"program-b"' in bob.text and '"program-a"' not in bob.text
    assert "user-a" not in alice.text and "user-b" not in bob.text
    assert "No individual Violet API key was provided" in missing.text
    assert "Violet rejected the API key" in invalid.text
    assert "invalid-key" not in invalid.text
    assert sorted(seen) == [
        ("invalid-key", "listPrograms"),
        ("user-a", "listPrograms"),
        ("user-b", "listPrograms"),
    ]
    assert shared.calls == []
    assert '"ctx"' not in catalogue.text


async def test_violet_explore_tool_maps_arguments_to_remote_schema() -> None:
    fake = FakeVioletTransport()

    async with connected_client(_server(fake)) as session:
        result = await session.call_tool(
            "violet_explore_entities",
            {"filter_model": {"Part Number": {"filterType": "text"}}, "page": 2},
        )

    assert result.is_error is not True
    assert fake.calls == [
        (
            "exploreEntities",
            {
                "filterModel": {"Part Number": {"filterType": "text"}},
                "page": 2,
                "limit": 100,
                "includeParameters": False,
                "includeSubEntities": False,
                "includeSchemas": False,
                "isCountQuery": False,
            },
        )
    ]


async def test_violet_explore_forwards_genesys_application_filter() -> None:
    fake = FakeVioletTransport(result={"entities": [{"id": "violet-id"}]})
    genesys_filter = {"application": {"filterType": "set", "values": ["Genesys"]}}

    async with connected_client(_server(fake)) as session:
        result = await session.call_tool(
            "violet_explore_entities", {"filter_model": genesys_filter, "limit": 10}
        )

    assert result.is_error is not True
    assert result.structured_content == {"entities": [{"id": "violet-id"}]}
    assert fake.calls[0][0] == "exploreEntities"
    assert fake.calls[0][1]["filterModel"] == genesys_filter
    assert fake.calls[0][1]["limit"] == 10


async def test_violet_auth_failure_is_a_safe_mcp_tool_error() -> None:
    fake = FakeVioletTransport(
        error=ConnectorAuthError(
            "Violet rejected the API key or denied access.",
            system="violet",
            status_code=401,
        )
    )

    async with connected_client(_server(fake)) as session:
        result = await session.call_tool("violet_list_programs", {})

    assert result.is_error is True
    assert "Violet rejected the API key" in result.content[0].text


async def test_violet_timeout_is_a_safe_mcp_tool_error() -> None:
    fake = FakeVioletTransport(delay_forever=True)

    async with connected_client(_server(fake)) as session:
        result = await session.call_tool("violet_list_programs", {})

    assert result.is_error is True
    assert "Violet MCP timed out" in result.content[0].text


async def test_violet_unavailable_error_is_a_safe_mcp_tool_error() -> None:
    fake = FakeVioletTransport(
        error=ConnectorServiceError("Could not reach Violet MCP.", system="violet")
    )

    async with connected_client(_server(fake)) as session:
        result = await session.call_tool("violet_list_programs", {})

    assert result.is_error is True
    assert "Could not reach Violet MCP" in result.content[0].text


async def test_unconfigured_violet_tool_explains_which_setting_is_missing() -> None:
    async with connected_client(_server(None, api_key="")) as session:
        result = await session.call_tool("violet_list_programs", {})

    assert result.is_error is True
    assert "VIOLET_API_KEY" in result.content[0].text


async def test_schema_defaults_to_entities_without_global_application_noise() -> None:
    fake = FakeVioletTransport(
        result={
            "data": {
                "applications": [{"name": "app"}] * 131,
                "entitySchemas": [{"name": "Jira Issue"}],
            }
        }
    )
    async with connected_client(_server(fake)) as session:
        result = await session.call_tool(
            "violet_get_schema_model", {"application": "Jira", "include_properties": False}
        )
    assert result.is_error is not True
    page = result.structured_content
    assert page is not None
    assert page["items"] == [{"name": "Jira Issue"}]
    assert page["total"] == 1
    assert page["next_offset"] is None
    assert "applications" not in page
    assert fake.calls == [("getSchemaModel", {"application": "Jira", "includeProperties": False})]


async def test_schema_pages_preserve_every_item_and_bound_serialized_response() -> None:
    entries = [{"name": f"Schema {i}", "description": "x" * 1200} for i in range(7)]
    fake = FakeVioletTransport(result={"data": {"entitySchemas": entries}})
    collected = []
    offset = 0
    async with connected_client(_server(fake)) as session:
        for _ in range(len(entries)):
            result = await session.call_tool("violet_get_schema_model", {"offset": offset})
            assert result.is_error is not True
            page = result.structured_content
            assert page is not None
            assert len(json.dumps(page)) < 4100
            wire = json.dumps(result.model_dump(mode="json", by_alias=True)).encode()
            assert len(wire) < 32_000
            collected.extend(page["items"])
            if page["next_offset"] is None:
                break
            assert page["next_offset"] > offset
            offset = page["next_offset"]
    assert collected == entries


async def test_schema_can_select_application_section_and_limit() -> None:
    fake = FakeVioletTransport(result={"data": {"applications": ["A", "B", "C"]}})
    async with connected_client(_server(fake)) as session:
        result = await session.call_tool(
            "violet_get_schema_model", {"section": "applications", "offset": 1, "limit": 1}
        )
    assert result.is_error is not True
    assert result.structured_content is not None
    assert result.structured_content["items"] == ["B"]
    assert result.structured_content["next_offset"] == 2
    assert fake.calls == [("getSchemaModel", {})]


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"data": {"entitySchemas": "invalid"}},
        {"data": {"entitySchemas": [{"description": "x" * 5000}]}},
    ],
)
async def test_invalid_or_oversized_schema_is_explicit_error_not_empty_results(
    data: dict[str, Any],
) -> None:
    fake = FakeVioletTransport(result=data)
    async with connected_client(_server(fake)) as session:
        result = await session.call_tool("violet_get_schema_model", {})
    assert result.is_error is True
    assert "absence" in result.content[0].text
