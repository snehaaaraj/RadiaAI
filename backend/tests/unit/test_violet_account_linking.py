"""Personal Violet links are verified, encrypted and isolated by Entra subject."""

from types import SimpleNamespace

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from tests.unit.test_jama_account_linking import MemoryBlobStore

from app.core.config import MCPSettings
from app.services.mcp.client import MCPClientAdapter
from app.services.mcp.errors import MCPToolExecutionError
from app.services.mcp.transport import MCPToolCallResult, MCPToolDescriptor
from app.services.mcp.violet_accounts import VioletCredentialRepository
from radia_ai.features.jama_requirement_reviewer.dependencies.container import (
    get_jama_account_service,
    get_mcp_client,
    get_rag_service,
)

pytestmark = pytest.mark.unit


class VioletTransport:
    def __init__(self) -> None:
        self.keys: list[str] = []

    async def list_tools(self):
        return [MCPToolDescriptor(name="violet_list_programs", description="", input_schema={})]

    async def call_tool(self, name, arguments, *, extra_headers=None):
        key = extra_headers["X-Radia-Violet-Api-Key"]
        self.keys.append(key)
        if key == "bad-key":
            return MCPToolCallResult(text=f"rejected {key}", is_error=True)
        return MCPToolCallResult(text="[]", is_error=False)


@pytest.fixture
def violet_client(secured_app):
    key = Fernet.generate_key().decode()
    mcp = MCPSettings(
        _env_file=None,
        enabled=True,
        server_url="https://mcp.test/mcp",
        service_token="token",
        violet_personal_keys_enabled=True,
        violet_credential_encryption_key=key,
    )
    secured_app.state.settings = secured_app.state.settings.model_copy(update={"mcp": mcp})
    store = MemoryBlobStore()
    secured_app.state.violet_credential_repository = VioletCredentialRepository(store, key)
    adapter = MCPClientAdapter(mcp)
    transport = VioletTransport()
    adapter._transport = transport
    secured_app.dependency_overrides[get_mcp_client] = lambda: adapter
    yield TestClient(secured_app), store, transport
    del secured_app.state.violet_credential_repository
    secured_app.dependency_overrides.pop(get_mcp_client, None)


def test_link_test_replace_unlink_and_subject_isolation(violet_client, entra_tokens):
    client, store, transport = violet_client
    alice = entra_tokens.headers(oid="alice")
    bob = entra_tokens.headers(oid="bob")
    assert client.get("/api/v1/violet/account").status_code == 401
    assert (
        client.get("/api/v1/violet/account", headers=entra_tokens.headers(roles=[])).status_code
        == 403
    )
    tested = client.post(
        "/api/v1/violet/account/test", headers=alice, json={"api_key": "alice-key"}
    )
    assert tested.status_code == 200 and not store.blobs
    linked = client.put("/api/v1/violet/account", headers=alice, json={"api_key": "alice-key"})
    assert linked.status_code == 200 and linked.json()["data"]["linked"]
    assert "alice-key" not in linked.text
    assert all(b"alice-key" not in value for value in store.blobs.values())
    assert not client.get("/api/v1/violet/account", headers=bob).json()["data"]["linked"]
    assert (
        client.put("/api/v1/violet/account", headers=bob, json={"api_key": "bob-key"}).status_code
        == 200
    )
    before = dict(store.blobs)
    rejected = client.put("/api/v1/violet/account", headers=alice, json={"api_key": "bad-key"})
    assert rejected.status_code == 422 and "bad-key" not in rejected.text
    assert store.blobs == before
    assert transport.keys == ["alice-key", "alice-key", "bob-key", "bad-key"]
    assert client.delete("/api/v1/violet/account", headers=alice).status_code == 200
    assert not client.get("/api/v1/violet/account", headers=alice).json()["data"]["linked"]
    assert client.get("/api/v1/violet/account", headers=bob).json()["data"]["linked"]


def test_validation_never_echoes_submitted_key(violet_client, entra_tokens):
    client, _, _ = violet_client
    for submitted in ({"api_key": "secret\ninvalid"}, {"api_key": {"value": "secret"}}):
        response = client.put(
            "/api/v1/violet/account", headers=entra_tokens.headers(), json=submitted
        )
        assert response.status_code == 422
        assert "secret" not in response.text


def test_encrypted_record_cannot_be_copied_to_another_subject():
    store = MemoryBlobStore()
    key = Fernet.generate_key().decode()
    repository = VioletCredentialRepository(store, key)
    repository.save("tenant:alice", "alice-key")
    assert repository.read("other-tenant:alice") == (False, None, None)
    store.blobs[repository._blob_name("tenant:bob")] = store.blobs[
        repository._blob_name("tenant:alice")
    ]
    assert repository.read("tenant:bob") == (True, None, None)
    rotated = VioletCredentialRepository(store, Fernet.generate_key().decode())
    assert rotated.read("tenant:alice") == (True, None, None)
    assert (
        VioletCredentialRepository(store, f"{Fernet.generate_key().decode()},{key}").read(
            "tenant:alice"
        )[1]
        == "alice-key"
    )


async def test_personal_mode_rejects_missing_key_and_unsafe_transport_output():
    settings = MCPSettings(
        _env_file=None,
        enabled=True,
        server_url="https://mcp.test/mcp",
        service_token="token",
        violet_personal_keys_enabled=True,
    )
    adapter = MCPClientAdapter(settings)
    transport = VioletTransport()
    adapter._transport = transport
    with pytest.raises(MCPToolExecutionError, match="not connected"):
        await adapter.call_tool("violet_list_programs", {})
    assert transport.keys == []
    with pytest.raises(MCPToolExecutionError) as error:
        await adapter.call_tool("violet_list_programs", {}, violet_api_key="bad-key")
    assert "bad-key" not in str(error.value)


@pytest.mark.parametrize("stream", [False, True])
def test_chat_uses_only_the_current_users_key(violet_client, entra_tokens, stream):
    client, _, transport = violet_client
    alice = entra_tokens.headers(oid="alice")
    bob = entra_tokens.headers(oid="bob")
    assert (
        client.put(
            "/api/v1/violet/account", headers=alice, json={"api_key": "alice-key"}
        ).status_code
        == 200
    )
    assert (
        client.put("/api/v1/violet/account", headers=bob, json={"api_key": "bob-key"}).status_code
        == 200
    )

    class Model:
        def chat_completion_with_tools(self, messages, tools, **kwargs):
            assert "alice-key" not in str(messages) and "bob-key" not in str(messages)
            if not any(message["role"] == "tool" for message in messages):
                return SimpleNamespace(
                    content=None,
                    tool_calls=[
                        SimpleNamespace(
                            id="1",
                            function=SimpleNamespace(name="violet_list_programs", arguments="{}"),
                        )
                    ],
                )
            return SimpleNamespace(content="Violet response", tool_calls=[])

    app = client.app
    app.dependency_overrides[get_rag_service] = lambda: SimpleNamespace(openai_client=Model())
    app.dependency_overrides[get_jama_account_service] = lambda: SimpleNamespace(
        credentials_for=lambda user: None
    )
    transport.keys.clear()
    try:
        for headers in (alice, bob):
            response = client.post(
                "/api/v1/chat/stream" if stream else "/api/v1/chat",
                headers=headers,
                json={"question": "List programs", "mode": "radiaai"},
            )
            assert response.status_code == 200
            assert "Violet response" in response.text
            assert "alice-key" not in response.text and "bob-key" not in response.text
        assert transport.keys == ["alice-key", "bob-key"]
        response = client.post(
            "/api/v1/chat/stream" if stream else "/api/v1/chat",
            headers=entra_tokens.headers(oid="unlinked"),
            json={"question": "List programs", "mode": "radiaai"},
        )
        assert response.status_code == 200
        assert transport.keys == ["alice-key", "bob-key"]
    finally:
        app.dependency_overrides.pop(get_rag_service, None)
        app.dependency_overrides.pop(get_jama_account_service, None)
