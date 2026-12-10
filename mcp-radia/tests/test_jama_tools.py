"""Tests for the Jama MCP tools, exercised through a real MCP client session.

These go through the full MCP path - tools/list and tools/call with real
JSON-RPC framing - so schema generation and error translation are covered, not
just the connector underneath.
"""

import pytest

from mcp_radia.config import ServerSettings
from mcp_radia.server import build_server
from tests.conftest import connected_client
from tests.jama_fixtures import (
    CHILDREN_PAYLOAD,
    ITEM_PAYLOAD,
    PROJECTS_PAYLOAD,
    SEARCH_PAYLOAD,
    jama_settings,
    json_responder,
    make_client,
)

pytestmark = pytest.mark.unit


def _server_with(responder, settings=None):  # type: ignore[no-untyped-def]
    """Build a server whose Jama connector is backed by a mock transport."""
    jama_client, handler = make_client(settings or jama_settings(), responder)
    server = build_server(
        ServerSettings(_env_file=None, environment="test"), jama_client=jama_client
    )
    return server, handler


async def test_both_jama_tools_are_advertised() -> None:
    server, _ = _server_with(json_responder(ITEM_PAYLOAD))

    async with connected_client(server) as session:
        tools = {t.name for t in (await session.list_tools()).tools}

    # Scoped to jama_* so adding another connector does not fail this test;
    # test_smoke.py owns the assertion about the full surface.
    assert {n for n in tools if n.startswith("jama_")} == {
        "jama_get_item",
        "jama_search",
        "jama_get_children",
        "jama_get_relationships",
        "jama_list_projects",
        "jama_list_item_versions",
        "jama_get_item_version",
        "jama_get_item_type",
        "jama_get_picklist",
        "jama_prepare_field_update",
        "jama_confirm_field_update",
    }


async def test_tools_are_annotated_read_only() -> None:
    """The read-only guarantee has to be visible to the client, not just in a docstring."""
    server, _ = _server_with(json_responder(ITEM_PAYLOAD))

    async with connected_client(server) as session:
        tools = {t.name: t for t in (await session.list_tools()).tools}

    for name in ("jama_get_item", "jama_search", "jama_get_children", "jama_list_projects"):
        annotations = tools[name].annotations
        assert annotations is not None
        assert annotations.read_only_hint is True
        assert annotations.destructive_hint is False


async def test_get_item_schema_requires_item_id() -> None:
    server, _ = _server_with(json_responder(ITEM_PAYLOAD))

    async with connected_client(server) as session:
        tools = {t.name: t for t in (await session.list_tools()).tools}

    schema = tools["jama_get_item"].input_schema
    assert schema["required"] == ["item_id"]


async def test_search_schema_has_no_required_arguments() -> None:
    """An unfiltered search is legitimate; every argument is optional."""
    server, _ = _server_with(json_responder(SEARCH_PAYLOAD))

    async with connected_client(server) as session:
        tools = {t.name: t for t in (await session.list_tools()).tools}

    assert tools["jama_search"].input_schema.get("required", []) == []


async def test_calling_get_item_returns_structured_content() -> None:
    server, handler = _server_with(json_responder(ITEM_PAYLOAD))

    async with connected_client(server) as session:
        result = await session.call_tool("jama_get_item", {"item_id": 12345})

    assert not result.is_error
    assert result.structured_content is not None
    assert result.structured_content["document_key"] == "SRS-42"
    assert result.structured_content["status"] == "Approved"
    assert handler.last_request.url.path == "/rest/v1/items/12345"


async def test_calling_search_passes_arguments_through_to_jama() -> None:
    server, handler = _server_with(json_responder(SEARCH_PAYLOAD))

    async with connected_client(server) as session:
        result = await session.call_tool(
            "jama_search", {"query": "battery", "project_id": 7, "max_results": 10}
        )

    assert not result.is_error
    assert handler.last_request.url.params["contains"] == "battery"
    assert handler.last_request.url.params["project"] == "7"
    assert handler.last_request.url.params["maxResults"] == "10"


async def test_search_with_no_arguments_is_allowed() -> None:
    server, _ = _server_with(json_responder(SEARCH_PAYLOAD))

    async with connected_client(server) as session:
        result = await session.call_tool("jama_search", {})

    assert not result.is_error
    assert result.structured_content is not None
    assert result.structured_content["total"] == 137


async def test_list_projects_resolves_project_names_to_numeric_ids() -> None:
    server, handler = _server_with(json_responder(PROJECTS_PAYLOAD))

    async with connected_client(server) as session:
        result = await session.call_tool("jama_list_projects", {})

    assert not result.is_error
    assert result.structured_content is not None
    projects = result.structured_content["result"]
    assert {p["project_key"]: p["id"] for p in projects} == {"BATT": 7, "SAND": 42}
    assert handler.last_request.url.path == "/rest/v1/projects"


async def test_item_version_tools_use_jama_version_endpoints() -> None:
    server, handler = _server_with(json_responder({"data": [{"versionNumber": 3}]}))
    async with connected_client(server) as session:
        versions = await session.call_tool(
            "jama_list_item_versions", {"item_id": 123, "start_at": 50, "max_results": 10}
        )
        assert not versions.is_error
        assert handler.last_request.url.path == "/rest/v1/abstractitems/123/versions"
        assert handler.last_request.url.params["startAt"] == "50"
        assert handler.last_request.url.params["maxResults"] == "10"
        version = await session.call_tool(
            "jama_get_item_version", {"item_id": 123, "version_number": 3}
        )
        assert not version.is_error
        assert handler.last_request.url.path == "/rest/v1/abstractitems/123/versions/3"


async def test_a_missing_item_becomes_a_tool_error_not_a_crash() -> None:
    server, _ = _server_with(json_responder({"meta": {}}, status_code=404))

    async with connected_client(server) as session:
        result = await session.call_tool("jama_get_item", {"item_id": 999})

    assert result.is_error


async def test_unconfigured_jama_reports_what_to_set() -> None:
    """The failure has to tell the operator which variable is missing."""
    server, _ = _server_with(json_responder(ITEM_PAYLOAD), settings=jama_settings(base_url=""))

    async with connected_client(server) as session:
        result = await session.call_tool("jama_get_item", {"item_id": 1})

    assert result.is_error
    message = str(result.content)
    assert "JAMA_BASE_URL" in message


async def test_call_without_a_linked_account_asks_the_user_to_link_one() -> None:
    """Over HTTP with no per-user headers there is no account to fall back to."""
    jama_client, handler = make_client(
        jama_settings(), json_responder(ITEM_PAYLOAD), credentials=None
    )
    server = build_server(
        ServerSettings(_env_file=None, environment="test"), jama_client=jama_client
    )

    async with connected_client(server) as session:
        result = await session.call_tool("jama_get_item", {"item_id": 1})

    assert result.is_error
    assert "Link your Jama account" in str(result.content)
    assert handler.requests == [], "must not call Jama without an account"


async def test_tools_are_still_listed_when_jama_is_unconfigured() -> None:
    """Discovery must not depend on credentials being present."""
    server, _ = _server_with(json_responder(ITEM_PAYLOAD), settings=jama_settings(base_url=""))

    async with connected_client(server) as session:
        tools = {t.name for t in (await session.list_tools()).tools}

    assert {n for n in tools if n.startswith("jama_")} == {
        "jama_get_item",
        "jama_search",
        "jama_get_children",
        "jama_get_relationships",
        "jama_list_projects",
        "jama_list_item_versions",
        "jama_get_item_version",
        "jama_get_item_type",
        "jama_get_picklist",
        "jama_prepare_field_update",
        "jama_confirm_field_update",
    }


async def test_out_of_range_page_size_is_rejected_by_the_schema() -> None:
    """max_results above Jama's cap should fail validation, not silently clamp at the edge."""
    server, handler = _server_with(json_responder(SEARCH_PAYLOAD))

    async with connected_client(server) as session:
        result = await session.call_tool("jama_search", {"max_results": 500})

    assert result.is_error
    assert handler.requests == [], "invalid arguments must not reach Jama"


# -- jama_get_children -------------------------------------------------------


async def test_get_children_schema_requires_only_item_id() -> None:
    server, _ = _server_with(json_responder(CHILDREN_PAYLOAD))

    async with connected_client(server) as session:
        tools = {t.name: t for t in (await session.list_tools()).tools}

    assert tools["jama_get_children"].input_schema["required"] == ["item_id"]


async def test_calling_get_children_returns_structured_content() -> None:
    server, handler = _server_with(json_responder(CHILDREN_PAYLOAD))

    async with connected_client(server) as session:
        result = await session.call_tool("jama_get_children", {"item_id": 12345})

    assert not result.is_error
    assert result.structured_content is not None
    assert result.structured_content["parent_id"] == 12345
    assert result.structured_content["total"] == 9
    assert [r["id"] for r in result.structured_content["results"]] == [22001, 22002]
    assert handler.last_request.url.path == "/rest/v1/items/12345/children"


async def test_get_children_passes_paging_through_to_jama() -> None:
    server, handler = _server_with(json_responder(CHILDREN_PAYLOAD))

    async with connected_client(server) as session:
        result = await session.call_tool(
            "jama_get_children", {"item_id": 12345, "start_at": 50, "max_results": 10}
        )

    assert not result.is_error
    assert handler.last_request.url.params["startAt"] == "50"
    assert handler.last_request.url.params["maxResults"] == "10"


async def test_get_children_on_a_missing_item_becomes_a_tool_error() -> None:
    server, _ = _server_with(json_responder({"meta": {}}, status_code=404))

    async with connected_client(server) as session:
        result = await session.call_tool("jama_get_children", {"item_id": 999})

    assert result.is_error


async def test_get_children_rejects_a_non_positive_item_id() -> None:
    server, handler = _server_with(json_responder(CHILDREN_PAYLOAD))

    async with connected_client(server) as session:
        result = await session.call_tool("jama_get_children", {"item_id": 0})

    assert result.is_error
    assert handler.requests == [], "invalid arguments must not reach Jama"


async def test_get_children_description_distinguishes_it_from_the_linking_tool() -> None:
    """Tool choice between containment and traceability rests entirely on this text."""
    server, _ = _server_with(json_responder(CHILDREN_PAYLOAD))

    async with connected_client(server) as session:
        tools = {t.name: t for t in (await session.list_tools()).tools}

    description = (tools["jama_get_children"].description or "").lower()
    assert "jama_get_relationships" in description
    assert "containment" in description
