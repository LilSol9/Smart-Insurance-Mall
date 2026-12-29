from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.infra.database import get_session
from app.modules.auth.exceptions import (
    InactiveUserError,
    InvalidRefreshTokenError,
    UserNotFoundError,
)
from app.modules.auth.schemas import (
    AuthResponse,
    LoginRequest,
    LogoutResponse,
    RegisterRequest,
)
from app.modules.auth.service import AuthService

router = APIRouter(prefix="/api/v1/auth", tags=["用户认证接口"])


def get_auth_service(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> AuthService:
    return AuthService(session)


def _set_refresh_cookie(response: Response, refresh_token: str, expires_in: timedelta) -> None:
    response.set_cookie(
        key=settings.auth.refresh_cookie_name,
        value=refresh_token,
        max_age=int(expires_in.total_seconds()),
        path=settings.auth.refresh_cookie_path,
        httponly=True,
        secure=settings.auth.cookie_secure,
        samesite=settings.auth.cookie_samesite,
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        key=settings.auth.refresh_cookie_name,
        path=settings.auth.refresh_cookie_path,
        httponly=True,
        secure=settings.auth.cookie_secure,
        samesite=settings.auth.cookie_samesite,
    )


@router.post("/register", response_model=AuthResponse, summary="用户注册")
async def register(
    data: RegisterRequest,
    response: Response,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> AuthResponse:
    auth_response, refresh_token = await service.register(data)
    _set_refresh_cookie(
        response,
        refresh_token,
        timedelta(days=settings.auth.refresh_token_expire_days),
    )
    return auth_response


@router.post("/login", response_model=AuthResponse, summary="用户登录")
async def login(
    data: LoginRequest,
    response: Response,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> AuthResponse:
    auth_response, refresh_token = await service.login(data)
    _set_refresh_cookie(
        response,
        refresh_token,
        timedelta(days=settings.auth.refresh_token_expire_days),
    )
    return auth_response


@router.post("/refresh", response_model=AuthResponse, summary="刷新访问令牌")
async def refresh(
    request: Request,
    response: Response,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> AuthResponse:
    refresh_token = request.cookies.get(settings.auth.refresh_cookie_name)
    try:
        auth_response, new_refresh_token = await service.refresh(refresh_token)
    except (InvalidRefreshTokenError, UserNotFoundError, InactiveUserError) as exc:
        # 刷新失败时顺手清掉浏览器里已经无效的 refresh cookie
        error_response = JSONResponse(
            status_code=exc.status_code,
            content={"code": exc.code, "message": exc.message},
            headers=exc.headers,
        )
        _clear_refresh_cookie(error_response)
        return error_response
    _set_refresh_cookie(
        response,
        new_refresh_token,
        timedelta(days=settings.auth.refresh_token_expire_days),
    )
    return auth_response


@router.post("/logout", response_model=LogoutResponse, summary="退出登录")
async def logout(
    request: Request,
    response: Response,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> LogoutResponse:
    refresh_token = request.cookies.get(settings.auth.refresh_cookie_name)
    await service.logout(refresh_token)
    _clear_refresh_cookie(response)
    return LogoutResponse(ok=True)
