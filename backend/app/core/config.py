"""InstaVibe configuration management via pydantic-settings (TRD §12)."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", ".env.local"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    APP_ENV: Literal["development", "testing", "production"] = "development"
    APP_HOST: str = "127.0.0.1"
    APP_PORT: int = 8000
    FRONTEND_ORIGIN: str = "http://localhost:8000"

    # Database
    DATABASE_URL: str | None = None
    DATABASE_HOST: str = "localhost"
    DATABASE_PORT: int = 3306
    DATABASE_NAME: str = "instavibe"
    DATABASE_USER: str = "instavibe_app"
    DATABASE_PASSWORD: str = "change_me"

    # Provider & Collection
    DATA_PROVIDER: Literal["instaloader", "demo"] = "instaloader"
    DEMO_MODE: bool = False
    INSTALOADER_MIN_VERSION: str = "4.14.1"
    INSTALOADER_MAX_CONNECTION_ATTEMPTS: int = Field(default=1, ge=1, le=5)
    INSTALOADER_REQUEST_TIMEOUT: int = Field(default=15, ge=1)
    REQUEST_DELAY_MIN: int = Field(default=2, ge=0)
    REQUEST_DELAY_MAX: int = Field(default=5, ge=1)
    COOLDOWN_MINUTES: int = Field(default=15, ge=1)

    # Scopes, Limits & Retention
    QUICK_MAX_POSTS: int = Field(default=24, ge=1, le=100)
    FULL_MAX_POSTS: int = Field(default=100, ge=1, le=200)
    QUICK_COMMENT_POSTS: int = Field(default=3, ge=1, le=20)
    QUICK_COMMENTS_PER_POST: int = Field(default=8, ge=1, le=50)
    CACHE_TTL_HOURS: int = Field(default=24, ge=1)
    RETENTION_DAYS: int = Field(default=30, ge=1)
    DAILY_SCANS_PER_DEVICE: int = Field(default=5, ge=1)
    DAILY_SCANS_PER_IP: int = Field(default=20, ge=1)
    DAILY_REVIEWS_PER_DEVICE: int = Field(default=10, ge=1)
    DAILY_REVIEWS_PER_IP: int = Field(default=30, ge=1)
    HASH_SALT: str = "change_me"

    # Worker & Jobs
    JOB_HEARTBEAT_SECONDS: int = Field(default=10, ge=1)
    JOB_STALE_SECONDS: int = Field(default=90, ge=10)
    JOB_MAX_RETRIES: int = Field(default=2, ge=0, le=5)

    # Groq AI Settings
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "llama-3.3-70b-versatile"
    GROQ_FALLBACK_MODEL: str = "llama-3.1-8b-instant"
    AI_TEMPERATURE_ANALYST: float = Field(default=0.3, ge=0.0, le=2.0)
    AI_TEMPERATURE_WHOLESOME: float = Field(default=0.6, ge=0.0, le=2.0)
    AI_TEMPERATURE_MEDIUM: float = Field(default=0.8, ge=0.0, le=2.0)
    AI_TEMPERATURE_UNHINGED: float = Field(default=0.9, ge=0.0, le=2.0)
    AI_TEMPERATURE_REVIEW: float = Field(default=0.4, ge=0.0, le=2.0)
    AI_MAX_OUTPUT_TOKENS_ANALYST: int = Field(default=2500, ge=500)
    AI_MAX_OUTPUT_TOKENS_WRITER: int = Field(default=1800, ge=500)
    AI_MAX_OUTPUT_TOKENS_REVIEW: int = Field(default=3000, ge=500)
    AI_BATCH_SIZE: int = Field(default=12, ge=1, le=50)
    AI_MAX_RETRIES: int = Field(default=3, ge=0, le=10)
    AI_CALL_TIMEOUT_SECONDS: int = Field(default=45, ge=5)
    AI_JOB_BUDGET_SECONDS: int = Field(default=150, ge=10)
    AI_ANALYST_POSTS_QUICK: int = Field(default=24, ge=1)
    AI_ANALYST_POSTS_FULL: int = Field(default=60, ge=1)
    AI_ANALYST_CAPTION_CHARS: int = Field(default=600, ge=50)
    AI_WRITER_CAPTION_CHARS: int = Field(default=220, ge=50)
    AI_ANALYST_CHAR_BUDGET: int = Field(default=24000, ge=1000)
    AI_WRITER_CHAR_BUDGET: int = Field(default=12000, ge=1000)
    AI_REVIEW_CHAR_BUDGET: int = Field(default=16000, ge=1000)
    AI_REVIEW_PREWARM: bool = False
    AI_SCORE_ADJUST_MAX: int = Field(default=15, ge=1, le=30)
    AI_NUMBER_TOLERANCE_PCT: float = Field(default=1.0, ge=0.0, le=10.0)
    AI_OUTPUT_LANGUAGE: str = "en"
    PROMPT_VERSION: int = Field(default=2, ge=1)

    # Media Proxy
    MEDIA_CACHE_DIR: str = "./media_cache"
    MEDIA_MAX_BYTES: int = Field(default=3000000, ge=100000)

    @field_validator("REQUEST_DELAY_MAX")
    @classmethod
    def validate_request_delay(cls, v: int, info) -> int:
        min_delay = info.data.get("REQUEST_DELAY_MIN", 2)
        if v < min_delay:
            raise ValueError(f"REQUEST_DELAY_MAX ({v}) must be >= REQUEST_DELAY_MIN ({min_delay})")
        return v

    @model_validator(mode="after")
    def validate_groq_key_or_demo(self) -> "Settings":
        # In live mode (DEMO_MODE=False), GROQ_API_KEY must be provided
        if not self.DEMO_MODE and not self.GROQ_API_KEY:
            # Only warn or fail if not testing/demo
            if self.APP_ENV != "testing" and self.DATA_PROVIDER != "demo":
                raise ValueError(
                    "GROQ_API_KEY is required when DEMO_MODE=false and DATA_PROVIDER is not 'demo'"
                )
        return self

    @property
    def database_url(self) -> str:
        """SQLAlchemy database connection URL."""
        if self.DATABASE_URL:
            return self.DATABASE_URL
        return (
            f"mysql+pymysql://{self.DATABASE_USER}:{self.DATABASE_PASSWORD}@"
            f"{self.DATABASE_HOST}:{self.DATABASE_PORT}/{self.DATABASE_NAME}"
            "?charset=utf8mb4"
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
