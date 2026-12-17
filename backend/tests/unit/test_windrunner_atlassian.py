from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from azure.core.exceptions import ResourceModifiedError, ResourceNotFoundError
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.api.v1.endpoints.windrunner_atlassian import get_atlassian_account_service
from app.core.config import AtlassianSettings, get_settings
from app.core.exceptions import ValidationError
from app.core.security import AuthenticatedUser
from app.services.windrunner_atlassian import (
    AtlassianAccountService,
    AtlassianConflictError,
    AtlassianCredentialRepository,
    AtlassianReauthenticationRequiredError,
    AtlassianStateError,
    validate_issue_keys,
)

pytestmark = pytest.mark.unit


class MemoryBlobStore:
    def __init__(self) -> None:
        self.blobs: dict[str, bytes] = {}
        self.versions: dict[str, int] = {}

    def upload_blob(self, blob_name: str, data: bytes, content_type: str = "") -> str:
        self.blobs[blob_name] = data
        self.versions[blob_name] = self.versions.get(blob_name, 0) + 1
        return blob_name

    def download_blob(self, blob_name: str) -> bytes:
        if blob_name not in self.blobs:
            raise ResourceNotFoundError("missing")
        return self.blobs[blob_name]

    def download_blob_with_etag(self, blob_name: str) -> tuple[bytes, str]:
        return self.download_blob(blob_name), str(self.versions[blob_name])

    def upload_blob_if_match(
        self, blob_name: str, data: bytes, etag: str, content_type: str = ""
    ) -> str:
        if str(self.versions.get(blob_name)) != etag:
            raise ResourceModifiedError(message="etag changed")
        return self.upload_blob(blob_name, data, content_type)

    def delete_blob(self, blob_name: str) -> None:
        self.blobs.pop(blob_name, None)
        self.versions.pop(blob_name, None)


def _settings() -> AtlassianSettings:
    return AtlassianSettings(
        _env_file=None,
        client_id="client-id",
        client_secret="client-secret",
        redirect_uri="https://app.example.test/settings/atlassian-callback",
        credential_encryption_key=Fernet.generate_key().decode(),
        credential_container_name="user-secrets",
    )


def _user(subject: str = "tenant:alice") -> AuthenticatedUser:
    tenant, user_id = subject.split(":", maxsplit=1)
    return AuthenticatedUser(
        user_id=user_id,
        tenant_id=tenant,
        email="alice@example.test",
        roles=frozenset({"Radia.User"}),
    )


def test_state_is_user_bound_one_time_and_link_ciphertext_hides_tokens():
    settings = _settings()
    store = MemoryBlobStore()
    repository = AtlassianCredentialRepository(store, settings.credential_encryption_key)
    service = AtlassianAccountService(settings, repository)

    authorization_url = service.begin(_user())
    query = parse_qs(urlparse(authorization_url).query)
    assert query["scope"] == ["read:jira-work offline_access"]
    assert query["redirect_uri"] == [settings.redirect_uri]
    state = query["state"][0]
    with pytest.raises(AtlassianStateError):
        service.consume_callback_state(_user("tenant:bob"), state)
    service.consume_callback_state(_user(), state)
    with pytest.raises(AtlassianStateError):
        service.consume_callback_state(_user(), state)

    repository.save(
        "tenant:alice",
        {
            "access_token": "alice-access",
            "refresh_token": "alice-refresh",
            "expires_at": datetime.now(UTC).isoformat(),
            "sites": [
                {
                    "id": "12345678-1234-1234-1234-123456789012",
                    "name": "Jira",
                    "url": "https://jira.example",
                }
            ],
            "cloud_id": "12345678-1234-1234-1234-123456789012",
        },
    )
    blob = store.blobs[repository._user_blob("tenant:alice")]
    assert b"alice-access" not in blob
    assert repository.read("tenant:bob") == (False, None)
    assert repository.read("tenant:alice")[1]["refresh_token"] == "alice-refresh"


async def test_status_refresh_rotates_tokens_and_requests_only_bounded_issue_fields():
    settings = _settings()
    store = MemoryBlobStore()
    repository = AtlassianCredentialRepository(store, settings.credential_encryption_key)
    cloud_id = "12345678-1234-1234-1234-123456789012"
    repository.save(
        "tenant:alice",
        {
            "access_token": "expired",
            "refresh_token": "refresh-old",
            "expires_at": (datetime.now(UTC) - timedelta(minutes=1)).isoformat(),
            "sites": [{"id": cloud_id, "name": "Radia", "url": "https://radia.atlassian.net"}],
            "cloud_id": cloud_id,
        },
    )
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url == "https://auth.atlassian.com/oauth/token":
            assert json.loads(request.content)["refresh_token"] == "refresh-old"
            return httpx.Response(
                200,
                json={
                    "access_token": "access-new",
                    "refresh_token": "refresh-new",
                    "expires_in": 3600,
                },
            )
        assert request.url.path.endswith("/rest/api/3/search/jql")
        body = json.loads(request.content)
        assert body["jql"] == "key in (ABC-1, XY_2-3) OR parent in (ABC-1, XY_2-3)"
        assert body["fields"] == ["status", "summary", "parent", "fixVersions"]
        assert body["maxResults"] == 100
        assert request.headers["authorization"] == "Bearer access-new"
        if body.get("nextPageToken"):
            assert body["nextPageToken"] == "page-2"
            return httpx.Response(
                200,
                json={
                    "issues": [{"key": "ABC-3", "fields": {"parent": {"key": "ABC-1"}}}],
                    "isLast": True,
                },
            )
        return httpx.Response(
            200,
            json={
                "issues": [
                    {"key": "ABC-1", "fields": {"status": {"name": "Done"}, "summary": "Example"}},
                    {
                        "key": "ABC-2",
                        "fields": {"status": {"name": "Open"}, "parent": {"key": "ABC-1"}},
                    },
                ],
                "nextPageToken": "page-2",
                "isLast": False,
                "maxResults": 2,
            },
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    service = AtlassianAccountService(settings, repository, client)
    result = await service.refresh_issues(_user(), ["abc-1", "xy_2-3"], None)

    assert result["issues"][0]["key"] == "ABC-1"
    assert result["issues"][1]["fields"]["parent"]["key"] == "ABC-1"
    assert result["next_page_token"] == "page-2"
    assert result["is_last"] is False
    page_two = await service.refresh_issues(_user(), ["abc-1", "xy_2-3"], result["next_page_token"])
    assert page_two["is_last"] is True
    assert page_two["issues"][0]["key"] == "ABC-3"
    assert len(requests) == 3
    assert repository.read("tenant:alice")[1]["refresh_token"] == "refresh-new"
    await client.aclose()


def test_issue_key_validation_rejects_jql_injection_and_overlong_batches():
    assert validate_issue_keys(["abc-1", "ABC-1", "xy_2-3"]) == ["ABC-1", "XY_2-3"]
    with pytest.raises(ValidationError, match="valid Jira project keys"):
        validate_issue_keys(["ABC-1) OR project is not EMPTY"])
    with pytest.raises(ValidationError, match="between 1 and 100"):
        validate_issue_keys([f"ABC-{n + 1}" for n in range(101)])


def test_state_expiry_and_denial_are_one_time():
    settings = _settings()
    store = MemoryBlobStore()
    repository = AtlassianCredentialRepository(store, settings.credential_encryption_key)
    service = AtlassianAccountService(settings, repository)
    repository.save_state("expired", "tenant:alice", datetime.now(UTC) - timedelta(seconds=1))
    with pytest.raises(AtlassianStateError):
        service.consume_callback_state(_user(), "expired")
    assert not repository.consume_state("expired", "tenant:alice")


async def test_concurrent_refresh_does_not_overwrite_newer_link():
    settings = _settings()
    store = MemoryBlobStore()
    repository = AtlassianCredentialRepository(store, settings.credential_encryption_key)
    cloud_id = "12345678-1234-1234-1234-123456789012"
    original = {
        "access_token": "old-access",
        "refresh_token": "old-refresh",
        "expires_at": (datetime.now(UTC) - timedelta(minutes=1)).isoformat(),
        "sites": [{"id": cloud_id, "name": "Jira", "url": "https://jira.example"}],
        "cloud_id": cloud_id,
    }
    repository.save("tenant:alice", original)
    started = asyncio.Event()
    proceed = asyncio.Event()
    token_requests = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal token_requests
        token_requests += 1
        started.set()
        await proceed.wait()
        return httpx.Response(
            200,
            json={
                "access_token": "rotated",
                "refresh_token": "rotated-refresh",
                "expires_in": 3600,
            },
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    service = AtlassianAccountService(settings, repository, client)
    task = asyncio.create_task(service.refresh_issues(_user(), ["ABC-1"], None))
    await started.wait()
    with pytest.raises(AtlassianConflictError):
        await service.refresh_issues(_user(), ["ABC-1"], None)
    newer = {
        **original,
        "access_token": "new-link-access",
        "refresh_token": "new-link-refresh",
        "expires_at": (datetime.now(UTC) + timedelta(hours=1)).isoformat(),
    }
    repository.save("tenant:alice", newer)
    proceed.set()
    with pytest.raises(AtlassianConflictError):
        await task
    assert token_requests == 1
    assert repository.read("tenant:alice")[1]["refresh_token"] == "new-link-refresh"
    await client.aclose()


async def test_rejected_refresh_token_requires_reconnecting_the_account():
    settings = _settings()
    store = MemoryBlobStore()
    repository = AtlassianCredentialRepository(store, settings.credential_encryption_key)
    cloud_id = "12345678-1234-1234-1234-123456789012"
    repository.save(
        "tenant:alice",
        {
            "access_token": "expired",
            "refresh_token": "revoked",
            "expires_at": (datetime.now(UTC) - timedelta(minutes=1)).isoformat(),
            "sites": [{"id": cloud_id, "name": "Radia", "url": "https://radia.atlassian.net"}],
            "cloud_id": cloud_id,
        },
    )
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda _request: httpx.Response(403, json={"error": "invalid_grant"})
        )
    )
    service = AtlassianAccountService(settings, repository, client)
    with pytest.raises(AtlassianReauthenticationRequiredError):
        await service.refresh_issues(_user(), ["ABC-1"], None)
    assert service.status(_user())["relink_required"] is True
    with pytest.raises(AtlassianConflictError):
        await service.refresh_issues(_user(), ["ABC-1"], None)
    await client.aclose()


def test_api_authentication_callback_and_single_use_state(secured_app, entra_tokens, caplog):
    settings = _settings()
    app_settings = secured_app.state.settings.model_copy(update={"atlassian": settings})
    secured_app.state.settings = app_settings
    secured_app.dependency_overrides[get_settings] = lambda: app_settings
    store = MemoryBlobStore()
    repository = AtlassianCredentialRepository(store, settings.credential_encryption_key)
    cloud_id = "12345678-1234-1234-1234-123456789012"

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url == "https://auth.atlassian.com/oauth/token":
            return httpx.Response(
                200,
                json={
                    "access_token": "private-access",
                    "refresh_token": "private-refresh",
                    "expires_in": 3600,
                },
            )
        return httpx.Response(
            200,
            json=[
                {
                    "id": cloud_id,
                    "name": "Radia Jira",
                    "url": "https://radia.atlassian.net",
                    "scopes": ["read:jira-work"],
                }
            ],
        )

    oauth_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    service = AtlassianAccountService(settings, repository, oauth_client)
    secured_app.dependency_overrides[get_atlassian_account_service] = lambda: service
    client = TestClient(secured_app)
    user_headers = entra_tokens.headers(oid="alice")

    assert client.get("/api/v1/windrunner/atlassian/account").status_code == 401
    assert (
        client.get(
            "/api/v1/windrunner/atlassian/account",
            headers=entra_tokens.headers(roles=[]),
        ).status_code
        == 403
    )
    connect = client.post("/api/v1/windrunner/atlassian/connect", headers=user_headers)
    assert connect.status_code == 200
    state = parse_qs(urlparse(connect.json()["data"]["authorization_url"]).query)["state"][0]

    payload = {"state": state, "code": "one-time-code"}
    assert (
        client.post("/api/v1/windrunner/atlassian/oauth/callback", json=payload).status_code == 401
    )
    mismatch = client.post(
        "/api/v1/windrunner/atlassian/oauth/callback",
        headers=entra_tokens.headers(oid="bob"),
        json=payload,
    )
    assert mismatch.status_code == 400
    assert not client.get(
        "/api/v1/windrunner/atlassian/account", headers=entra_tokens.headers(oid="bob")
    ).json()["data"]["linked"]
    callback = client.post(
        "/api/v1/windrunner/atlassian/oauth/callback", headers=user_headers, json=payload
    )
    assert callback.status_code == 200 and callback.json()["data"]["connected"]
    assert callback.headers["cache-control"] == "private, no-store"
    assert "private-access" not in callback.text
    assert all(b"private-access" not in blob for blob in store.blobs.values())
    status_response = client.get("/api/v1/windrunner/atlassian/account", headers=user_headers)
    assert status_response.headers["cache-control"] == "private, no-store"
    status = status_response.json()["data"]
    assert status["linked"] and status["selected_site_id"] == cloud_id

    replay = client.post(
        "/api/v1/windrunner/atlassian/oauth/callback",
        headers=user_headers,
        json=payload,
    )
    assert replay.status_code == 400
    assert replay.json()["error"]["code"] == "ATLASSIAN_INVALID_STATE"

    invalid = client.post(
        "/api/v1/windrunner/atlassian/oauth/callback",
        headers=user_headers,
        json={"state": "sensitive-state", "code": "sensitive-code", "error": "access_denied"},
    )
    assert invalid.status_code == 422
    assert "sensitive-code" not in invalid.text
    assert "sensitive-state" not in invalid.text
    assert "one-time-code" not in caplog.text
    assert "private-access" not in caplog.text
    assert "sensitive-code" not in caplog.text

    connect_denial = client.post("/api/v1/windrunner/atlassian/connect", headers=user_headers)
    denial_state = parse_qs(urlparse(connect_denial.json()["data"]["authorization_url"]).query)[
        "state"
    ][0]
    denied = client.post(
        "/api/v1/windrunner/atlassian/oauth/callback",
        headers=user_headers,
        json={"state": denial_state, "error": "access_denied"},
    )
    assert denied.json()["data"] == {"connected": False, "reason": "access_denied"}
    assert (
        client.post(
            "/api/v1/windrunner/atlassian/oauth/callback",
            headers=user_headers,
            json={"state": denial_state, "error": "access_denied"},
        ).status_code
        == 400
    )

    bad_keys = client.post(
        "/api/v1/windrunner/atlassian/issues",
        headers=user_headers,
        json={"issue_keys": ["ABC-1) OR project is not EMPTY"]},
    )
    assert bad_keys.status_code == 422
    unlinked = client.delete("/api/v1/windrunner/atlassian/account", headers=user_headers)
    assert unlinked.status_code == 200 and not unlinked.json()["data"]["linked"]

    asyncio.run(oauth_client.aclose())
    secured_app.dependency_overrides.pop(get_atlassian_account_service, None)
    secured_app.dependency_overrides.pop(get_settings, None)
