from app.core.exceptions import ApplicationError


class InvalidRegisterRequestError(ApplicationError):
    """注册参数不合法：用户名为空、邮箱格式错误或密码少于 6 位"""

    status_code = 400
    code = "INVALID_REGISTER_REQUEST"
    message = "注册信息不合法"


class UserExistsError(ApplicationError):
    """用户名或邮箱已存在"""

    status_code = 409
    code = "USER_EXISTS"
    message = "用户名或邮箱已存在"


class InvalidCredentialsError(ApplicationError):
    """用户名/邮箱或密码错误"""

    status_code = 400
    code = "INVALID_CREDENTIALS"
    message = "用户名/邮箱或密码错误"


class InvalidRefreshTokenError(ApplicationError):
    """Refresh Token 缺失、无效或已过期"""

    status_code = 401
    code = "INVALID_REFRESH_TOKEN"
    message = "Refresh token is invalid or expired"


class InvalidAccessTokenError(ApplicationError):
    """Access Token 缺失、无效或已过期"""

    status_code = 401
    code = "INVALID_ACCESS_TOKEN"
    message = "Access token is invalid or expired"


class UserNotFoundError(ApplicationError):
    """用户不存在"""

    status_code = 404
    code = "USER_NOT_FOUND"
    message = "User not found"


class InactiveUserError(ApplicationError):
    """用户已被停用"""

    status_code = 400
    code = "INACTIVE_USER"
    message = "用户已被停用"


class RateLimitedError(ApplicationError):
    """登录失败次数过多，暂时锁定"""

    status_code = 429
    code = "RATE_LIMITED"
    message = "尝试过于频繁，请稍后再试"

    def __init__(self, retry_after: int) -> None:
        self.headers = {"Retry-After": str(retry_after)}
        self.message = f"尝试过于频繁，请 {retry_after} 秒后再试"
        super().__init__(self.message)
