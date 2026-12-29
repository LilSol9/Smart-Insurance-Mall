from pathlib import Path

from pydantic import Field, computed_field, PostgresDsn
from pydantic_settings import BaseSettings, SettingsConfigDict

# 以当前文件为基准，找向上2级的父目录，也就是项目的根目录
APP_ROOT = Path(__file__).resolve().parents[2]

class EnvSettings(BaseSettings):
    """公共settings，配置.env文件位置"""
    model_config = SettingsConfigDict(
        env_file=(APP_ROOT / ".env",),
        env_file_encoding="utf-8",
        extra="ignore",  # settings中未定义的字段被忽略
    )

class AppSettings(EnvSettings):
    """应用相关设置"""
    name: str = Field(alias="APP_NAME")
    host: str = Field(alias="APP_HOST", default="127.0.0.1")
    port: int = Field(alias="APP_PORT", default=8001)
    debug: bool = Field(alias="APP_DEBUG", default=True, description="是否开启FastAPI的DEBUG模式")

class DatabaseSettings(EnvSettings):
    """数据库相关设置"""

    host: str = Field(alias="DB_HOST", default="localhost")
    port: int = Field(alias="DB_PORT", default=5432)
    name: str = Field(alias="DB_NAME", default="insurance")
    user: str = Field(alias="DB_USER", default="insurance")
    password: str = Field(alias="DB_PASSWORD", default="insurance123")
    echo: bool = Field(alias="DB_ECHO", default=False)
    pool_size: int = Field(alias="DB_POOL_SIZE", default=5)
    max_overflow: int = Field(alias="DB_MAX_OVERFLOW", default=10)
    pool_timeout: int = Field(alias="DB_POOL_TIMEOUT", default=30)
    pool_recycle: int = Field(alias="DB_POOL_RECYCLE", default=1800)

    def build_url(self, scheme: str) -> str:
        return PostgresDsn.build(
            scheme=scheme,
            host=self.host,
            port=self.port,
            username=self.user,
            password=self.password,
            path=self.name,
        ).encoded_string()

    @computed_field
    @property
    def url(self) -> str:
        return self.build_url("postgresql+asyncpg")

    @computed_field
    @property
    def checkpoint_url(self) -> str:
        return self.build_url("postgresql")

class LLMSettings(EnvSettings):
    """模型相关配置"""
    api_key: str = Field(alias="DEEPSEEK_API_KEY")
    chat_model: str = Field(alias="CHAT_MODEL", default="deepseek-v4-flash")

class LoggingSettings(EnvSettings):
    """日志相关配置"""
    level: str = Field(alias="LOGGING_LEVEL", default="INFO") # 可选值：DEBUG、INFO、WARNING、ERROR、CRITICAL

class RAGSettings(EnvSettings):
    """RAG相关配置"""
    mineru_token: str = Field(alias="MINERU_TOKEN")
    milvus_host: str = Field(alias="MILVUS_HOST", default="127.0.0.1")
    milvus_port: int = Field(alias="MILVUS_PORT", default=19530)
    ollama_base_url: str = Field(alias="OLLAMA_BASE_URL", default="http://127.0.0.1:11434")
    embedding_model: str = Field(alias="EMBEDDING_MODEL", default="qwen3-embedding:0.6b")
    # 向量化后端：ollama（本地，默认） / dashscope（阿里云 API，省本地内存）
    embedding_provider: str = Field(alias="EMBEDDING_PROVIDER", default="ollama")
    embedding_dimensions: int = Field(alias="EMBEDDING_DIMENSIONS", default=1024)
    dashscope_api_key: str = Field(alias="DASHSCOPE_API_KEY", default="")
    # Milvus：本地（host/port）或托管（Zilliz Cloud 的 MILVUS_URI + MILVUS_TOKEN）
    milvus_uri: str = Field(alias="MILVUS_URI", default="")
    milvus_token: str = Field(alias="MILVUS_TOKEN", default="")
    # 重排：milvus（服务端 Function，本地 Milvus 用） / dashscope（应用侧调 API，Zilliz Cloud 用） / auto
    rerank_provider: str = Field(alias="RERANK_PROVIDER", default="auto")
    rerank_model: str = Field(alias="RERANK_MODEL", default="gte-rerank-v2")

    @computed_field
    @property
    def milvus_url(self) -> str:
        if self.milvus_uri:
            return self.milvus_uri
        return f"http://{self.milvus_host}:{self.milvus_port}"

    @property
    def rerank_backend(self) -> str:
        """auto：本地 Milvus 走服务端 rerank，Zilliz 等托管走 dashscope 客户端 rerank。"""
        provider = self.rerank_provider.lower()
        if provider != "auto":
            return provider
        return "dashscope" if self.milvus_uri else "milvus"


class AuthSettings(EnvSettings):
    """注册登录相关配置（双 token + Redis jti 白名单）"""

    secret_key: str = Field(
        alias="AUTH_SECRET_KEY",
        default="dev-insecure-secret-key-please-change-me-0123456789abcdef",
    )
    algorithm: str = Field(alias="AUTH_JWT_ALGORITHM", default="HS256")
    access_token_expire_minutes: int = Field(
        alias="AUTH_ACCESS_TOKEN_EXPIRE_MINUTES", default=30
    )
    refresh_token_expire_days: int = Field(
        alias="AUTH_REFRESH_TOKEN_EXPIRE_DAYS", default=7
    )
    # 多标签页同时刷新时，旧 jti 在宽限期内重复使用不算泄露
    refresh_grace_seconds: int = Field(alias="AUTH_REFRESH_GRACE_SECONDS", default=10)
    refresh_cookie_name: str = Field(alias="AUTH_REFRESH_COOKIE_NAME", default="refresh_token")
    refresh_cookie_path: str = Field(alias="AUTH_REFRESH_COOKIE_PATH", default="/api/v1/auth")
    cookie_secure: bool = Field(alias="AUTH_COOKIE_SECURE", default=False)
    cookie_samesite: str = Field(alias="AUTH_COOKIE_SAMESITE", default="lax")
    login_max_failures: int = Field(alias="AUTH_LOGIN_MAX_FAILURES", default=5)
    login_lock_seconds: int = Field(alias="AUTH_LOGIN_LOCK_SECONDS", default=900)


class RedisSettings(EnvSettings):
    """Redis 配置：仅用于登录流程（refresh jti 白名单 + 登录失败限流）"""

    host: str = Field(alias="REDIS_HOST", default="127.0.0.1")
    port: int = Field(alias="REDIS_PORT", default=6379)
    db: int = Field(alias="REDIS_DB", default=0)
    password: str | None = Field(alias="REDIS_PASSWORD", default=None)

    @computed_field
    @property
    def url(self) -> str:
        auth = f":{self.password}@" if self.password else ""
        return f"redis://{auth}{self.host}:{self.port}/{self.db}"


class MQSettings(EnvSettings):
    """RabbitMQ 配置：知识库更新任务队列（Celery broker）"""

    host: str = Field(alias="RABBITMQ_HOST", default="127.0.0.1")
    port: int = Field(alias="RABBITMQ_PORT", default=5672)
    user: str = Field(alias="RABBITMQ_USER", default="insurance")
    password: str = Field(alias="RABBITMQ_PASSWORD", default="insurance123")
    vhost: str = Field(alias="RABBITMQ_VHOST", default="/")
    ingest_queue: str = Field(alias="RABBITMQ_INGEST_QUEUE", default="kb.ingest")
    dead_queue: str = Field(alias="RABBITMQ_DEAD_QUEUE", default="kb.ingest.dead")
    schedule_queue: str = Field(alias="RABBITMQ_SCHEDULE_QUEUE", default="kb.schedule")

    @computed_field
    @property
    def broker_url(self) -> str:
        from urllib.parse import quote

        vhost = quote(self.vhost, safe="")
        return f"amqp://{self.user}:{self.password}@{self.host}:{self.port}/{vhost}"


class KBSettings(EnvSettings):
    """知识库定期维护相关配置"""

    # 轮询间隔（分钟）：定时扫描条款文件 hash 与 products.clause_name 变化
    poll_interval_minutes: int = Field(alias="KB_POLL_INTERVAL_MINUTES", default=10)
    # 轮询扫描与卡死任务回收的执行间隔（秒）
    reconcile_interval_seconds: int = Field(alias="KB_RECONCILE_INTERVAL_SECONDS", default=60)
    # running 任务超过该时长仍未结束，视为 worker 已失联，重新入队
    lease_timeout_minutes: int = Field(alias="KB_LEASE_TIMEOUT_MINUTES", default=20)
    # 单个任务最多尝试次数（含首次）
    max_attempts: int = Field(alias="KB_JOB_MAX_ATTEMPTS", default=3)
    # 重试退避基数（秒），第 n 次重试等待 base * 2^(n-1)
    retry_backoff_seconds: int = Field(alias="KB_RETRY_BACKOFF_SECONDS", default=30)


class Settings(BaseSettings):
    app: AppSettings = Field(default_factory=AppSettings)
    db: DatabaseSettings = Field(default_factory=DatabaseSettings)
    llm: LLMSettings = Field(default_factory=LLMSettings)
    logging: LoggingSettings = Field(default_factory=LoggingSettings)
    rag: RAGSettings = Field(default_factory=RAGSettings)
    auth: AuthSettings = Field(default_factory=AuthSettings)
    redis: RedisSettings = Field(default_factory=RedisSettings)
    mq: MQSettings = Field(default_factory=MQSettings)
    kb: KBSettings = Field(default_factory=KBSettings)
# 项目启动直接初始化
settings = Settings()