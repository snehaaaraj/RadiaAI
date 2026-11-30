"""Tests for private, concurrent, blob-backed chat history."""

from __future__ import annotations

from types import SimpleNamespace
from uuid import uuid4

import pytest
from azure.core.exceptions import ResourceExistsError, ResourceModifiedError, ResourceNotFoundError

from app.api.v1.endpoints.chat_history import (
    ChatHistoryConflict,
    ChatHistoryRepository,
    HistoryMessage,
    StoredHistory,
)


class FakeContainer:
    def __init__(self):
        self.records = {}
        self.race = False

    def get_blob_client(self, name):
        return FakeBlob(self, name)


class FakeBlob:
    def __init__(self, container, name):
        self.container = container
        self.name = name

    def download_blob(self):
        if self.name not in self.container.records:
            error = ResourceNotFoundError("missing")
            error.error_code = "BlobNotFound"
            raise error
        data, etag = self.container.records[self.name]
        return SimpleNamespace(readall=lambda: data, properties=SimpleNamespace(etag=etag))

    def upload_blob(self, data, *, overwrite, content_settings, **kwargs):
        current = self.container.records.get(self.name)
        if self.container.race:
            self.container.race = False
            other = StoredHistory(
                messages=[HistoryMessage(role="user", content="Other deployment")],
                revision=uuid4(),
            )
            self.container.records[self.name] = (other.model_dump_json().encode(), "other-etag")
            raise ResourceExistsError("race")
        if not overwrite and current:
            raise ResourceExistsError("exists")
        if overwrite and (not current or kwargs["etag"] != current[1]):
            raise ResourceModifiedError("changed")
        self.container.records[self.name] = (data, str(uuid4()))


@pytest.fixture
def repository():
    repo = ChatHistoryRepository.__new__(ChatHistoryRepository)
    repo._container = FakeContainer()
    return repo


def test_concurrent_append_is_retried_and_duplicate_operation_is_idempotent(repository):
    repository._container.race = True
    operation = uuid4()
    message = HistoryMessage(role="assistant", content="Reply")
    saved = repository.apply("tenant", "user", operation, [message])
    assert [turn.content for turn in saved.messages] == ["Other deployment", "Reply"]
    repeated = repository.apply("tenant", "user", operation, [message])
    assert repeated == saved


def test_user_and_tenant_isolation_and_clear_conflict(repository):
    first = repository.apply("tenant", "alice", uuid4(), [HistoryMessage(role="user", content="A")])
    repository.apply("tenant", "alice", uuid4(), [HistoryMessage(role="assistant", content="B")])
    assert repository.get("other", "alice").messages == []
    assert repository.get("tenant", "bob").messages == []
    with pytest.raises(ChatHistoryConflict):
        repository.apply("tenant", "alice", uuid4(), None, first.revision)
    current = repository.get("tenant", "alice")
    operation = uuid4()
    cleared = repository.apply("tenant", "alice", operation, None, current.revision)
    assert cleared.messages == []
    assert repository.apply("tenant", "alice", operation, None, current.revision) == cleared
    after_clear = repository.apply(
        "tenant", "alice", uuid4(), [HistoryMessage(role="user", content="New conversation")]
    )
    assert repository.apply("tenant", "alice", operation, None, current.revision) == after_clear


def test_clear_cannot_overwrite_a_concurrent_append(repository):
    current = repository.apply(
        "tenant", "alice", uuid4(), [HistoryMessage(role="user", content="A")]
    )
    repository._container.race = True
    with pytest.raises(ChatHistoryConflict):
        repository.apply("tenant", "alice", uuid4(), None, current.revision)
    assert repository.get("tenant", "alice").messages[0].content == "Other deployment"


def test_container_errors_are_not_treated_as_empty_history(repository, monkeypatch):
    def unavailable(_blob):
        error = ResourceNotFoundError("container missing")
        error.error_code = "ContainerNotFound"
        raise error

    monkeypatch.setattr(FakeBlob, "download_blob", unavailable)
    with pytest.raises(ResourceNotFoundError):
        repository.get("tenant", "alice")


def test_endpoints_bind_identity_to_authenticated_user(client, test_app, repository, monkeypatch):
    monkeypatch.setattr(test_app.state, "chat_history_repository", repository, raising=False)
    identity = {"tenant_id": "local", "user_id": "local-dev-user"}
    response = client.get("/api/v1/chat/history", params=identity)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    body = {
        **identity,
        "operation_id": str(uuid4()),
        "messages": [{"role": "user", "content": "Hi"}],
    }
    response = client.post("/api/v1/chat/history/append", json=body)
    assert response.status_code == 200
    assert response.json()["data"]["messages"] == [{"role": "user", "content": "Hi"}]
    response = client.get("/api/v1/chat/history", params={**identity, "user_id": "other"})
    assert response.status_code == 409
    response = client.post("/api/v1/chat/history/append", json={**body, "user_id": "other"})
    assert response.status_code == 409
