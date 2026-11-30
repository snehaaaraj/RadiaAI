"""Backend API for the separately hosted, read-only MCP gateway."""

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from app.core.security import RadiaUserDep
from app.schemas.common import APIResponse
from app.services.mcp.gateway import GatewayPolicy, GatewayToolError, authorize_gateway
from radia_ai.features.jama_requirement_reviewer.dependencies.container import (
    JamaAccountServiceDep,
    MCPClientDep,
    SettingsDep,
    VioletAccountServiceDep,
)

router = APIRouter()


def require_gateway(user: RadiaUserDep, settings: SettingsDep) -> None:
    authorize_gateway(user, settings)


GatewayDep = Depends(require_gateway)


class ToolRequest(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    arguments: dict[str, object] = Field(default_factory=dict)


@router.get("/authorize", dependencies=[GatewayDep])
async def gateway_authorize(request: Request) -> APIResponse[bool]:
    return APIResponse(data=True, request_id=request.state.request_id)


@router.get("/tools", dependencies=[GatewayDep])
async def gateway_tools(
    request: Request,
    client: MCPClientDep,
    jama: JamaAccountServiceDep,
    violet: VioletAccountServiceDep,
) -> APIResponse[dict[str, object]]:
    try:
        tools = await GatewayPolicy(client, jama, violet).tools()
    except GatewayToolError as exc:
        from app.core.exceptions import AzureServiceError

        raise AzureServiceError(str(exc)) from None
    return APIResponse(
        data={
            "tools": [
                {
                    "name": tool.name,
                    "description": tool.description,
                    "inputSchema": tool.input_schema,
                }
                for tool in tools
            ]
        },
        request_id=request.state.request_id,
    )


@router.post("/tools/call", dependencies=[GatewayDep])
async def gateway_call(
    body: ToolRequest,
    request: Request,
    user: RadiaUserDep,
    client: MCPClientDep,
    jama: JamaAccountServiceDep,
    violet: VioletAccountServiceDep,
) -> APIResponse[dict[str, object]]:
    try:
        result = await GatewayPolicy(client, jama, violet).call(user, body.name, body.arguments)
    except GatewayToolError as exc:
        data: dict[str, object] = {"content": [{"type": "text", "text": str(exc)}], "isError": True}
    else:
        data = {"content": [{"type": "text", "text": result.text}], "isError": False}
        if result.structured_content is not None:
            data["structuredContent"] = result.structured_content
    return APIResponse(data=data, request_id=request.state.request_id)
