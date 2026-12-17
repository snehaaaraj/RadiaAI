"""Per-user Atlassian linking and bounded WindRunner issue refresh API."""

from __future__ import annotations

from typing import Annotated, Any

from anyio import to_thread
from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response  # noqa: TC002
from pydantic import BaseModel, Field, SecretStr, model_validator

from app.core.azure_clients import BlobStorageClient
from app.core.config import AppSettings, get_settings
from app.core.security import RadiaUserDep
from app.schemas.common import APIResponse
from app.services.windrunner_atlassian import (
    AtlassianAccountService,
    AtlassianCredentialRepository,
    validate_issue_keys,
)

router = APIRouter()


def get_atlassian_account_service(
    request: Request,
    settings: Annotated[AppSettings, Depends(get_settings)],
) -> AtlassianAccountService:
    repository = getattr(request.app.state, "atlassian_credential_repository", None)
    if repository is None and settings.atlassian.is_linking_configured:
        blob_client = BlobStorageClient(
            settings.azure_blob.model_copy(
                update={"container_name": settings.atlassian.credential_container_name}
            )
        )
        blob_client.ensure_container()
        repository = AtlassianCredentialRepository(
            blob_client, settings.atlassian.credential_encryption_key
        )
        request.app.state.atlassian_credential_repository = repository
    return AtlassianAccountService(settings.atlassian, repository)


def _set_private_response_headers(response: Response) -> None:
    response.headers["Cache-Control"] = "private, no-store"


AtlassianAccountServiceDep = Annotated[
    AtlassianAccountService, Depends(get_atlassian_account_service)
]


class JiraIssueRefreshRequest(BaseModel):
    issue_keys: list[str] = Field(min_length=1, max_length=100)
    next_page_token: str | None = Field(default=None, max_length=4096)


class JiraSiteSelectionRequest(BaseModel):
    cloud_id: str = Field(min_length=1, max_length=64)


class AtlassianCallbackRequest(BaseModel):
    state: SecretStr = Field(min_length=1, max_length=256)
    code: SecretStr | None = Field(default=None, min_length=1, max_length=4096)
    error: str | None = Field(default=None, min_length=1, max_length=128)

    @model_validator(mode="after")
    def require_code_or_error(self) -> AtlassianCallbackRequest:
        if (self.code is None) == (self.error is None):
            raise ValueError("Provide either an authorization code or an authorization error.")
        return self


@router.get("/account", response_model=APIResponse[dict[str, Any]])
async def account_status(
    request: Request,
    response: Response,
    user: RadiaUserDep,
    service: AtlassianAccountServiceDep,
) -> APIResponse[dict[str, Any]]:
    result = await to_thread.run_sync(lambda: service.status(user))
    _set_private_response_headers(response)
    return APIResponse(data=result, request_id=request.state.request_id)


@router.post("/connect", response_model=APIResponse[dict[str, str]])
async def begin_connect(
    request: Request,
    response: Response,
    user: RadiaUserDep,
    service: AtlassianAccountServiceDep,
) -> APIResponse[dict[str, str]]:
    authorization_url = await to_thread.run_sync(lambda: service.begin(user))
    _set_private_response_headers(response)
    return APIResponse(
        data={"authorization_url": authorization_url},
        request_id=request.state.request_id,
    )


@router.delete("/account", response_model=APIResponse[dict[str, Any]])
async def unlink_account(
    request: Request,
    response: Response,
    user: RadiaUserDep,
    service: AtlassianAccountServiceDep,
) -> APIResponse[dict[str, Any]]:
    result = await to_thread.run_sync(lambda: service.unlink(user))
    _set_private_response_headers(response)
    return APIResponse(data=result, request_id=request.state.request_id)


@router.put("/account/site", response_model=APIResponse[dict[str, Any]])
async def select_site(
    body: JiraSiteSelectionRequest,
    request: Request,
    response: Response,
    user: RadiaUserDep,
    service: AtlassianAccountServiceDep,
) -> APIResponse[dict[str, Any]]:
    result = await service.choose_site(user, body.cloud_id)
    _set_private_response_headers(response)
    return APIResponse(data=result, request_id=request.state.request_id)


@router.post("/issues", response_model=APIResponse[dict[str, Any]])
async def refresh_issues(
    body: JiraIssueRefreshRequest,
    request: Request,
    response: Response,
    user: RadiaUserDep,
    service: AtlassianAccountServiceDep,
) -> APIResponse[dict[str, Any]]:
    issue_keys = validate_issue_keys(body.issue_keys)
    result = await service.refresh_issues(user, issue_keys, body.next_page_token)
    _set_private_response_headers(response)
    return APIResponse(data=result, request_id=request.state.request_id)


@router.post("/oauth/callback", response_model=APIResponse[dict[str, Any]])
async def oauth_callback(
    body: AtlassianCallbackRequest,
    request: Request,
    response: Response,
    user: RadiaUserDep,
    service: AtlassianAccountServiceDep,
) -> APIResponse[dict[str, Any]]:
    await to_thread.run_sync(
        lambda: service.consume_callback_state(user, body.state.get_secret_value())
    )
    if body.error:
        result = {"connected": False, "reason": "access_denied"}
    else:
        assert body.code is not None
        await service.finish(user.subject_key, body.code.get_secret_value())
        result = {"connected": True, "reason": None}
    _set_private_response_headers(response)
    return APIResponse(data=result, request_id=request.state.request_id)
