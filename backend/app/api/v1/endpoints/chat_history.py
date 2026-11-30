"""Private, account-scoped chat history shared by application deployments."""

from __future__ import annotations

import hashlib
import json
from contextlib import suppress
from http import HTTPStatus
from typing import Literal
from uuid import UUID, uuid4

from azure.core import MatchConditions
from azure.core.exceptions import ResourceExistsError, ResourceModifiedError, ResourceNotFoundError
from azure.storage.blob import BlobClient, BlobServiceClient, ContentSettings
from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, Field

from app.core.exceptions import ConfigurationError, RadiaBaseException
from app.core.security import RadiaUserDep
from app.schemas.common import APIResponse
from radia_ai.features.jama_requirement_reviewer.dependencies.container import SettingsDep

router = APIRouter()
_CONTAINER = "radia-chat-history"


class ChatHistoryConflict(RadiaBaseException):
    http_status = HTTPStatus.CONFLICT
    error_code = "CHAT_HISTORY_CONFLICT"


class HistoryMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=1_000_000)


class HistoryData(BaseModel):
    messages: list[HistoryMessage] = Field(default_factory=list)
    revision: UUID | None = None


class StoredHistory(HistoryData):
    operations: list[UUID] = Field(default_factory=list)


class HistoryIdentity(BaseModel):
    tenant_id: str
    user_id: str


class AppendHistory(HistoryIdentity):
    operation_id: UUID
    messages: list[HistoryMessage] = Field(min_length=1, max_length=20)


class ClearHistory(HistoryIdentity):
    revision: UUID | None
    operation_id: UUID


class ChatHistoryRepository:
    def __init__(self, connection_string: str) -> None:
        service = BlobServiceClient.from_connection_string(connection_string)
        self._container = service.get_container_client(_CONTAINER)
        with suppress(ResourceExistsError):
            self._container.create_container()
        if self._container.get_container_properties().public_access:
            raise ConfigurationError("The chat history container must be private.")

    def _blob(self, tenant_id: str, user_id: str) -> BlobClient:
        identity = json.dumps([tenant_id, user_id], ensure_ascii=True).encode()
        return self._container.get_blob_client(f"{hashlib.sha256(identity).hexdigest()}.json")

    def _read(self, blob: BlobClient) -> tuple[StoredHistory, str | None]:
        try:
            download = blob.download_blob()
            return StoredHistory.model_validate_json(download.readall()), download.properties.etag
        except ResourceNotFoundError as exc:
            if str(getattr(exc, "error_code", "")) not in (
                "BlobNotFound",
                "StorageErrorCode.BLOB_NOT_FOUND",
            ):
                raise
            return StoredHistory(), None

    def get(self, tenant_id: str, user_id: str) -> HistoryData:
        record, _ = self._read(self._blob(tenant_id, user_id))
        return HistoryData(messages=record.messages, revision=record.revision)

    def apply(
        self,
        tenant_id: str,
        user_id: str,
        operation_id: UUID,
        messages: list[HistoryMessage] | None,
        expected_revision: UUID | None = None,
    ) -> HistoryData:
        blob = self._blob(tenant_id, user_id)
        for _ in range(10):
            record, etag = self._read(blob)
            if operation_id in record.operations:
                return HistoryData(messages=record.messages, revision=record.revision)
            if messages is None and record.revision != expected_revision:
                raise ChatHistoryConflict(
                    "The conversation changed elsewhere. Review it before clearing."
                )
            record.messages = [] if messages is None else [*record.messages, *messages]
            record.operations.append(operation_id)
            record.revision = uuid4()
            try:
                payload = record.model_dump_json().encode()
                if etag is None:
                    blob.upload_blob(
                        payload,
                        overwrite=False,
                        content_settings=ContentSettings(content_type="application/json"),
                    )
                else:
                    blob.upload_blob(
                        payload,
                        overwrite=True,
                        etag=etag,
                        match_condition=MatchConditions.IfNotModified,
                        content_settings=ContentSettings(content_type="application/json"),
                    )
                return HistoryData(messages=record.messages, revision=record.revision)
            except (ResourceExistsError, ResourceModifiedError):
                continue
        raise ChatHistoryConflict("Chat history is being updated elsewhere. Please retry.")


def _repository(request: Request, settings: SettingsDep) -> ChatHistoryRepository:
    repository = getattr(request.app.state, "chat_history_repository", None)
    if repository is None:
        repository = ChatHistoryRepository(settings.azure_blob.connection_string)
        request.app.state.chat_history_repository = repository
    return repository


def _check_identity(user: RadiaUserDep, tenant_id: str, user_id: str) -> None:
    if user.tenant_id != tenant_id or user.user_id != user_id:
        raise ChatHistoryConflict("The signed-in account changed. Reload the conversation.")


@router.get("", response_model=APIResponse[HistoryData])
def get_history(
    request: Request,
    response: Response,
    user: RadiaUserDep,
    settings: SettingsDep,
    tenant_id: str,
    user_id: str,
) -> APIResponse[HistoryData]:
    _check_identity(user, tenant_id, user_id)
    response.headers["Cache-Control"] = "no-store"
    return APIResponse(
        data=_repository(request, settings).get(tenant_id, user_id),
        request_id=request.state.request_id,
    )


@router.post("/append", response_model=APIResponse[HistoryData])
def append_history(
    body: AppendHistory, request: Request, user: RadiaUserDep, settings: SettingsDep
) -> APIResponse[HistoryData]:
    _check_identity(user, body.tenant_id, body.user_id)
    data = _repository(request, settings).apply(
        body.tenant_id, body.user_id, body.operation_id, body.messages
    )
    return APIResponse(data=data, request_id=request.state.request_id)


@router.post("/clear", response_model=APIResponse[HistoryData])
def clear_history(
    body: ClearHistory, request: Request, user: RadiaUserDep, settings: SettingsDep
) -> APIResponse[HistoryData]:
    _check_identity(user, body.tenant_id, body.user_id)
    data = _repository(request, settings).apply(
        body.tenant_id, body.user_id, body.operation_id, None, body.revision
    )
    return APIResponse(data=data, request_id=request.state.request_id)
