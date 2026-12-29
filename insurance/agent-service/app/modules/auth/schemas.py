from pydantic import BaseModel, ConfigDict, Field


class RegisterRequest(BaseModel):
    """注册请求。

    字段全部给默认空串，由 service 统一做校验并返回 400 INVALID_REGISTER_REQUEST，
    避免字段缺失时被 FastAPI 的 422 校验拦截、与接口文档约定的错误码不一致。
    """

    username: str = Field(default="", description="用户名，不能为空")
    email: str = Field(default="", description="邮箱，必须包含 @")
    password: str = Field(default="", description="密码，长度至少 6 位")


class LoginRequest(BaseModel):
    """登录请求：username 可以是用户名或邮箱。"""

    username: str = Field(default="")
    password: str = Field(default="")


class UserResponse(BaseModel):
    """用户信息"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: str
    display_name: str | None = None


class AuthResponse(BaseModel):
    """登录 / 注册 / 刷新的统一响应"""

    access_token: str
    token_type: str = "Bearer"
    user: UserResponse


class LogoutResponse(BaseModel):
    ok: bool = True
