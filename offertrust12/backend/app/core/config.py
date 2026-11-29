from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    APP_NAME: str = "OfferTrust API"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = "postgresql+psycopg://offertrust:offertrust@localhost:5432/offertrust"
    REDIS_URL: str = "redis://localhost:6379/0"

    # Security & JWT
    JWT_SECRET_KEY: str = Field(min_length=32)
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    REFRESH_COOKIE_NAME: str = "offertrust_refresh"
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: str = "lax"
    AUTH_REQUIRE_EMAIL_VERIFICATION: bool = False
    STORAGE_SIGNING_SECRET: str = "change-me-storage-signing-secret"

    # CORS
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Storage adapter: "local" or "s3"
    STORAGE_BACKEND: str = "local"
    LOCAL_STORAGE_DIR: str = "./private_storage"
    MAX_UPLOAD_SIZE_BYTES: int = Field(default=10 * 1024 * 1024, gt=0)
    S3_BUCKET_NAME: str = ""
    S3_REGION: str = "ap-south-1"
    S3_ENDPOINT_URL: str = ""

    # OCR & Background tasks
    OCR_PROVIDER: str = "local_regex"  # "local_regex" or "tesseract"
    CELERY_TASK_ALWAYS_EAGER: bool = True

    # Email adapter: "console" or "smtp"
    EMAIL_PROVIDER: str = "console"
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_FROM: str = "noreply@offertrust.local"
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    FRONTEND_URL: str = "http://localhost:5173"

    # Analytics privacy threshold
    ANALYTICS_MIN_SAMPLE_SIZE: int = Field(default=3, ge=3)

    @model_validator(mode="after")
    def validate_production_security(self) -> "Settings":
        if self.APP_ENV.lower() == "production":
            if self.DEBUG:
                raise ValueError("DEBUG must be disabled in production.")
            if not self.COOKIE_SECURE:
                raise ValueError("COOKIE_SECURE must be enabled in production.")
            if not self.AUTH_REQUIRE_EMAIL_VERIFICATION:
                raise ValueError("Email verification must be enabled in production.")
            if self.STORAGE_SIGNING_SECRET == "change-me-storage-signing-secret":
                raise ValueError("Set a unique STORAGE_SIGNING_SECRET in production.")
            if self.EMAIL_PROVIDER != "smtp" or not self.SMTP_HOST:
                raise ValueError("Configure SMTP email delivery in production.")
        return self

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
