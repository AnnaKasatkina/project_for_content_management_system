from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    project_name: str = Field(default="GENERATOR_3000")
    environment: str = Field(default="local")

    database_url: str = Field(
        default="postgresql+asyncpg://textgen:textgen_password@postgres:5432/textgen"
    )
    redis_url: str = Field(default="redis://redis:6379/0")
    celery_broker_url: str = Field(default="redis://redis:6379/1")
    celery_result_backend: str = Field(default="redis://redis:6379/2")

    model_provider: str = Field(default="hf_local")
    model_name: str = Field(default="sshleifer/tiny-gpt2")
    model_cache_dir: str = Field(default="/models")
    model_inference_timeout_seconds: int = Field(default=30, ge=1, le=300)
    model_max_new_tokens: int = Field(default=128, ge=1, le=512)
    model_batch_size: int = Field(default=1, ge=1, le=8)
    model_use_quantization: bool = Field(default=True)
    public_api_prefix: str = Field(default="/api")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
