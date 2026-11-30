"""MCP SDK integration tests for the delegated-user gateway."""

import json

import anyio
import httpx2
import pytest
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client

from mcp_radia.gateway import GatewayBackend, build_gateway_app

pytestmark = pytest.mark.unit


class FakeBackend:
    def __init__(self):
        self.calls = []

    def handle(self, request: httpx2.Request) -> httpx2.Response:
        auth = request.headers.get("authorization", "")
        self.calls.append((request.url.path, auth, request.headers.get("x-radia-violet-api-key")))
        if auth not in ("Bearer alice-token", "Bearer bob-token"):
            return httpx2.Response(401)
        if request.url.path.endswith("/authorize"):
            return httpx2.Response(200, json={"data": True})
        if request.url.path.endswith("/tools"):
            return httpx2.Response(
                200,
                json={
                    "data": {
                        "tools": [
                            {
                                "name": "violet_list_programs",
                                "description": "Read Violet programs",
                                "inputSchema": {"type": "object", "properties": {}},
                            }
                        ]
                    }
                },
            )
        if request.url.path.endswith("/tools/call"):
            body = json.loads(request.content)
            assert body == {"name": "violet_list_programs", "arguments": {}}
            user = auth.split()[1].split("-")[0]
            return httpx2.Response(
                200,
                json={
                    "data": {
                        "content": [{"type": "text", "text": f"{user}-program"}],
                        "isError": False,
                    }
                },
            )
        return httpx2.Response(404)


@pytest.fixture
def fake_backend():
    fake = FakeBackend()
    backend_http = httpx2.AsyncClient(transport=httpx2.MockTransport(fake.handle))
    backend = GatewayBackend("https://backend.test", client=backend_http)
    app = build_gateway_app(
        "https://backend.test", allowed_hosts=["gateway.test"], backend=backend
    )
    return app, fake, backend_http


async def test_real_mcp_client_handshake_discovery_and_isolated_calls(fake_backend):
    app, fake, backend_http = fake_backend
    try:
        async with app.router.lifespan_context(app):
            for user in ("alice", "bob"):
                async with (
                    httpx2.AsyncClient(
                        transport=httpx2.ASGITransport(app=app),
                        headers={"Authorization": f"Bearer {user}-token", "X-Radia-Violet-Api-Key": "forged"},
                    ) as client,
                    streamable_http_client("https://gateway.test/mcp", http_client=client) as (read, write),
                    ClientSession(read, write) as session,
                ):
                    await session.initialize()
                    tools = await session.list_tools()
                    assert [tool.name for tool in tools.tools] == ["violet_list_programs"]
                    result = await session.call_tool("violet_list_programs", {})
                    assert result.content[0].text == f"{user}-program"
        assert all(not header for _, _, header in fake.calls)
        assert {auth for _, auth, _ in fake.calls} == {"Bearer alice-token", "Bearer bob-token"}
    finally:
        await backend_http.aclose()


async def test_concurrent_users_keep_their_own_tokens(fake_backend):
    app, fake, backend_http = fake_backend
    results = {}

    async def call(user):
        async with (
            httpx2.AsyncClient(
                transport=httpx2.ASGITransport(app=app),
                headers={"Authorization": f"Bearer {user}-token"},
            ) as client,
            streamable_http_client("https://gateway.test/mcp", http_client=client) as (read, write),
            ClientSession(read, write) as session,
        ):
            await session.initialize()
            result = await session.call_tool("violet_list_programs", {})
            results[user] = result.content[0].text

    try:
        async with app.router.lifespan_context(app), anyio.create_task_group() as group:
            group.start_soon(call, "alice")
            group.start_soon(call, "bob")
        assert results == {"alice": "alice-program", "bob": "bob-program"}
        calls = [(path, auth) for path, auth, _ in fake.calls if path.endswith("/tools/call")]
        assert sorted(calls) == [
            ("/api/v1/mcp-gateway/tools/call", "Bearer alice-token"),
            ("/api/v1/mcp-gateway/tools/call", "Bearer bob-token"),
        ]
    finally:
        await backend_http.aclose()


async def test_gateway_authenticates_every_request_and_rejects_bad_origin(fake_backend):
    app, fake, backend_http = fake_backend
    try:
        async with (
            app.router.lifespan_context(app),
            httpx2.AsyncClient(transport=httpx2.ASGITransport(app=app)) as client,
        ):
                body = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
                headers = {"Accept": "application/json, text/event-stream"}
                assert (await client.post("https://gateway.test/mcp", json=body, headers=headers)).status_code == 401
                assert (
                    await client.post(
                        "https://gateway.test/mcp", json=body,
                        headers={**headers, "Authorization": "Bearer invalid"},
                    )
                ).status_code == 401
                assert (
                    await client.post(
                        "https://gateway.test/mcp", json=body,
                        headers={**headers, "Authorization": "Bearer alice-token", "Origin": "https://evil.test"},
                    )
                ).status_code == 403
                assert (
                    await client.post(
                        "https://evil.test/mcp", json=body,
                        headers={**headers, "Authorization": "Bearer alice-token"},
                    )
                ).status_code == 421
        assert not any(path.endswith("/tools") for path, _, _ in fake.calls)
    finally:
        await backend_http.aclose()


def test_backend_requires_https_and_gateway_requires_host():
    with pytest.raises(ValueError, match="HTTPS"):
        GatewayBackend("http://backend.test")
    with pytest.raises(ValueError, match="host"):
        build_gateway_app("https://backend.test", allowed_hosts=[])


async def test_backend_outage_fails_closed():
    def unavailable(request):
        raise httpx2.ConnectError("unavailable", request=request)

    backend_http = httpx2.AsyncClient(transport=httpx2.MockTransport(unavailable))
    backend = GatewayBackend("https://backend.test", client=backend_http)
    app = build_gateway_app("https://backend.test", allowed_hosts=["gateway.test"], backend=backend)
    try:
        async with (
            app.router.lifespan_context(app),
            httpx2.AsyncClient(transport=httpx2.ASGITransport(app=app)) as client,
        ):
            response = await client.post(
                "https://gateway.test/mcp",
                headers={"Authorization": "Bearer alice-token"},
                json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
            )
        assert response.status_code == 503
        assert "alice-token" not in response.text
    finally:
        await backend_http.aclose()
