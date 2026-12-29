from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.sse import EventSourceResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.user import User
from app.infra.database import get_session
from app.modules.auth.dependencies import get_current_user
from .schema import ChatRequest
from .service import ChatService

router = APIRouter(prefix="/api/v1/chat", tags=["与AI对话接口"])


def get_chat_service(
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    # 1.创建ChatService
    agent = request.app.state.agent
    return ChatService(session, agent)


@router.post("", response_class=EventSourceResponse)
async def chat(
    request: ChatRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: ChatService = Depends(get_chat_service),
):
    # 当前登录用户由 access token 解析得到，不再信任客户端可伪造的 x-user-id
    async for sse in service.chat_stream(current_user.id, request):
        yield sse
