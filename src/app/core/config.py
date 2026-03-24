from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = Field(default="ResearchHub", alias="APP_NAME")
    app_env: str = Field(default="development", alias="APP_ENV")
    debug: bool = Field(default=True, alias="DEBUG")

    postgres_host: str = Field(default="postgres", alias="POSTGRES_HOST")
    postgres_port: int = Field(default=5432, alias="POSTGRES_PORT")
    postgres_user: str = Field(default="researchhub", alias="POSTGRES_USER")
    postgres_password: str = Field(default="researchhub_secret", alias="POSTGRES_PASSWORD")
    postgres_db: str = Field(default="researchhub", alias="POSTGRES_DB")

    #: 仅用于本机执行 `alembic`：指向宿主机可访问的 Postgres（如 127.0.0.1），避免 .env 里 POSTGRES_HOST=postgres 时在本机解析失败。
    alembic_database_url: str | None = Field(default=None, alias="ALEMBIC_DATABASE_URL")

    redis_host: str = Field(default="redis", alias="REDIS_HOST")
    redis_port: int = Field(default=6379, alias="REDIS_PORT")
    redis_password: str = Field(default="", alias="REDIS_PASSWORD")

    minio_endpoint: str = Field(default="minio:9000", alias="MINIO_ENDPOINT")
    minio_access_key: str = Field(default="minioadmin", alias="MINIO_ACCESS_KEY")
    minio_secret_key: str = Field(default="minioadmin", alias="MINIO_SECRET_KEY")
    minio_bucket: str = Field(default="researchhub", alias="MINIO_BUCKET")

    milvus_host: str = Field(default="milvus", alias="MILVUS_HOST")
    milvus_port: int = Field(default=19530, alias="MILVUS_PORT")

    jwt_secret_key: str = Field(default="change-me", alias="JWT_SECRET_KEY")
    jwt_algorithm: str = Field(default="HS256", alias="JWT_ALGORITHM")
    jwt_access_token_expire_minutes: int = Field(default=1440, alias="JWT_ACCESS_TOKEN_EXPIRE_MINUTES")
    jwt_refresh_token_expire_days: int = Field(default=7, alias="JWT_REFRESH_TOKEN_EXPIRE_DAYS")

    llm_base_url: str = Field(default="https://api.siliconflow.cn/v1", alias="LLM_BASE_URL")
    llm_api_key: str = Field(default="", alias="LLM_API_KEY")
    llm_model: str = Field(default="deepseek-ai/DeepSeek-V3", alias="LLM_MODEL")
    embedding_model: str = Field(default="Qwen/Qwen3-Embedding-0.6B", alias="EMBEDDING_MODEL")
    embedding_dimensions: int = Field(default=1024, alias="EMBEDDING_DIMENSIONS")
    rerank_model: str = Field(default="Qwen/Qwen3-Reranker-0.6B", alias="RERANK_MODEL")
    gemini_api_key: str = Field(default="", alias="GEMINI_API_KEY")
    autodl_api_base: str = Field(default="https://api.autodl.com", alias="AUTODL_API_BASE")

    agent_max_iterations: int = Field(default=30, alias="AGENT_MAX_ITERATIONS")
    agent_read_file_max_chars: int = Field(default=120_000, alias="AGENT_READ_FILE_MAX_CHARS")
    agent_use_native_tools: bool = Field(default=True, alias="AGENT_USE_NATIVE_TOOLS")
    llm_models_sync_interval_hours: int = Field(default=6, alias="LLM_MODELS_SYNC_INTERVAL_HOURS", ge=1, le=168)
    memory_consolidation_threshold: int = Field(
        default=50, alias="MEMORY_CONSOLIDATION_THRESHOLD"
    )
    memory_max_inject: int = Field(default=15, alias="MEMORY_MAX_INJECT")

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def redis_url(self) -> str:
        auth = f":{self.redis_password}@" if self.redis_password else ""
        return f"redis://{auth}{self.redis_host}:{self.redis_port}/0"


settings = Settings()
