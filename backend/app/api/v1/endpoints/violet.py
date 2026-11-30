"""Personal Violet account management."""

from anyio import to_thread
from fastapi import APIRouter, Request

from app.core.security import RadiaUserDep
from app.schemas.common import APIResponse
from app.services.mcp.violet_accounts import VioletAccountRequest, VioletAccountStatus
from radia_ai.features.jama_requirement_reviewer.dependencies.container import (
    VioletAccountServiceDep,
)

router = APIRouter()


@router.get("/account", response_model=APIResponse[VioletAccountStatus])
async def account_status(
    request: Request, user: RadiaUserDep, service: VioletAccountServiceDep
) -> APIResponse[VioletAccountStatus]:
    result = await to_thread.run_sync(lambda: service.status(user))
    return APIResponse(data=result, request_id=request.state.request_id)


@router.post("/account/test", response_model=APIResponse[bool])
async def test_account(
    body: VioletAccountRequest,
    request: Request,
    user: RadiaUserDep,
    service: VioletAccountServiceDep,
) -> APIResponse[bool]:
    await service.verify(user, body.api_key.get_secret_value())
    return APIResponse(data=True, request_id=request.state.request_id)


@router.put("/account", response_model=APIResponse[VioletAccountStatus])
async def link_account(
    body: VioletAccountRequest,
    request: Request,
    user: RadiaUserDep,
    service: VioletAccountServiceDep,
) -> APIResponse[VioletAccountStatus]:
    key = body.api_key.get_secret_value()
    await service.verify(user, key)
    result = await to_thread.run_sync(lambda: service.save(user, key))
    return APIResponse(data=result, request_id=request.state.request_id)


@router.delete("/account", response_model=APIResponse[VioletAccountStatus])
async def unlink_account(
    request: Request, user: RadiaUserDep, service: VioletAccountServiceDep
) -> APIResponse[VioletAccountStatus]:
    result = await to_thread.run_sync(lambda: service.unlink(user))
    return APIResponse(data=result, request_id=request.state.request_id)
