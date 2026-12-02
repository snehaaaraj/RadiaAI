"""Unit tests for the MCP Streamable HTTP transport's response size limits.

The HTTP layer is replaced with ``httpx.MockTransport``; nothing touches the network.
"""

from __future__ import annotations

import json

import httpx
import pytest

from app.services.mcp.errors import MCPProtocolError, MCPUnavailableError
from app.services.mcp.transport import MCPTransport

pytestmark = pytest.mark.unit

_RESULT_LIMIT = 32_000


def _transport(handler) -> MCPTransport:  # type: ignore[no-untyped-def]
    transport = MCPTransport(
        "https://mcp-radia.internal/mcp",
        service_token="test-token",
        connect_timeout=5,
        read_timeout=5,
        max_response_bytes=_RESULT_LIMIT,
    )
    transport._client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return transport


def _respond(request: httpx.Request, result: dict) -> httpx.Response:
    payload = json.loads(request.content)
    if "id" not in payload:
        return httpx.Response(202)
    return httpx.Response(200, json={"jsonrpc": "2.0", "id": payload["id"], "result": result})


async def test_a_tool_catalogue_larger_than_the_result_limit_is_still_discovered() -> None:
    """Regression: a 33 KB tools/list once tripped the 32 KB result limit and hid every tool."""
    tools = [
        {
            "name": f"tool_{i}",
            "description": "x" * 4_000,
            "inputSchema": {"type": "object", "properties": {}},
        }
        for i in range(12)
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        method = json.loads(request.content)["method"]
        if method == "initialize":
            return _respond(request, {"protocolVersion": "2025-06-18"})
        return _respond(request, {"tools": tools})

    transport = _transport(handler)

    discovered = await transport.list_tools()

    assert len(discovered) == 12
    await transport.aclose()


async def test_an_oversized_tool_result_is_still_rejected() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        method = json.loads(request.content)["method"]
        if method == "initialize":
            return _respond(request, {"protocolVersion": "2025-06-18"})
        return _respond(request, {"content": [{"type": "text", "text": "y" * (_RESULT_LIMIT + 1)}]})

    transport = _transport(handler)

    with pytest.raises(MCPProtocolError, match="size limit"):
        await transport.call_tool("jama_get_item", {"item_id": 1})
    await transport.aclose()


@pytest.mark.parametrize("response_size", [90_000, 128_000, 128_001])
async def test_violet_instructions_have_a_bounded_larger_response_budget(
    response_size: int,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        if "id" not in payload:
            return httpx.Response(202)
        if payload["method"] == "initialize":
            return _respond(request, {"protocolVersion": "2025-06-18"})
        response = _respond(request, {"content": [{"type": "text", "text": ""}]})
        body = response.content.replace(
            b'"text":""', b'"text":"' + b"x" * (response_size - len(response.content)) + b'"'
        )
        assert len(body) == response_size
        return httpx.Response(200, content=body, headers={"content-type": "application/json"})

    transport = _transport(handler)
    try:
        if response_size > 128_000:
            with pytest.raises(MCPProtocolError, match="size limit"):
                await transport.call_tool("violet_get_instructions", {})
        else:
            result = await transport.call_tool("violet_get_instructions", {})
            assert result.text
            assert not result.is_error
    finally:
        await transport.aclose()


@pytest.mark.parametrize(
    "tool_name", ["violet_explore_entities", "jira_get_issue", "confluence_get_page"]
)
async def test_other_tools_keep_the_configured_response_budget(tool_name: str) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if json.loads(request.content)["method"] == "initialize":
            return _respond(request, {"protocolVersion": "2025-06-18"})
        return _respond(request, {"content": [{"type": "text", "text": "x" * 40_000}]})

    transport = _transport(handler)
    try:
        with pytest.raises(MCPProtocolError, match="size limit"):
            await transport.call_tool(tool_name, {})
    finally:
        await transport.aclose()


def _session_server(live_sessions: set[str], log: list[tuple[str, str | None]]):  # type: ignore[no-untyped-def]
    """A stateful server: hands out session ids and 404s any it no longer knows."""
    issued = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal issued
        payload = json.loads(request.content)
        session = request.headers.get("Mcp-Session-Id")
        log.append((payload["method"], session))
        if payload["method"] == "initialize":
            issued += 1
            new_session = f"s{issued}"
            live_sessions.add(new_session)
            response = _respond(request, {"protocolVersion": "2025-06-18"})
            response.headers["Mcp-Session-Id"] = new_session
            return response
        if session not in live_sessions:
            return httpx.Response(404)
        if payload["method"] == "tools/list":
            return _respond(request, {"tools": [{"name": "jama_list_projects"}]})
        return _respond(request, {"content": [{"type": "text", "text": "ok"}]})

    return handler


@pytest.mark.parametrize("operation", ["list_tools", "call_tool"])
async def test_an_expired_session_is_replaced_and_the_request_retried(operation: str) -> None:
    """Regression: after the server's idle timeout every call 404'd until a backend restart."""
    live: set[str] = set()
    log: list[tuple[str, str | None]] = []
    transport = _transport(_session_server(live, log))
    try:
        await transport.list_tools()
        live.clear()
        log.clear()

        if operation == "list_tools":
            assert [t.name for t in await transport.list_tools()] == ["jama_list_projects"]
        else:
            assert (await transport.call_tool("jama_list_projects", {})).text == "ok"

        method = "tools/list" if operation == "list_tools" else "tools/call"
        assert log == [
            (method, "s1"),
            ("initialize", None),
            ("notifications/initialized", "s2"),
            (method, "s2"),
        ]
    finally:
        await transport.aclose()


async def test_a_session_rejected_again_after_reinitializing_fails_without_looping() -> None:
    log: list[tuple[str, str | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        log.append((payload["method"], request.headers.get("Mcp-Session-Id")))
        if payload["method"] == "initialize":
            response = _respond(request, {"protocolVersion": "2025-06-18"})
            response.headers["Mcp-Session-Id"] = "s"
            return response
        if "id" not in payload:
            return httpx.Response(202)
        return httpx.Response(404)

    transport = _transport(handler)
    try:
        with pytest.raises(MCPUnavailableError):
            await transport.list_tools()
        assert [m for m, _ in log].count("tools/list") == 2
    finally:
        await transport.aclose()
