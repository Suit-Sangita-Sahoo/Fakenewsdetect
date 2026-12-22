from functools import lru_cache
from pathlib import Path
from typing import ClassVar

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    project_root: ClassVar[Path] = Path(__file__).resolve().parents[2]
    backend_env: ClassVar[Path] = Path(__file__).resolve().parent / ".env"
    model_config = SettingsConfigDict(
        env_file=(project_root / ".env", backend_env),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    mongodb_uri: str = "mongodb://localhost:27017"
    database_name: str = "fact_checker"
    frontend_url: str = "http://localhost:5173"
    origin_proxy_secret: SecretStr = Field(default=SecretStr(""))
    require_proxy_auth: bool = False
    jwt_secret: SecretStr = Field(default=SecretStr(""))
    jwt_algorithm: str = "HS256"
    auth_cookie_name: str = "fact_checker_session"
    auth_cookie_secure: bool = True
    auth_cookie_samesite: str = "lax"
    auth_cookie_max_age_seconds: int = 3600
    auth_rate_limit_window_seconds: int = 60
    auth_signup_rate_limit: int = 5
    auth_login_rate_limit: int = 10
    gemini_api_key: SecretStr = Field(default=SecretStr(""))
    gemini_model: str = "gemini-3.8-flash"
    factcheck_api_key: SecretStr = Field(default=SecretStr(""))
    newsdata_api_key: SecretStr = Field(default=SecretStr(""))
    news_rss_fallback: bool = True
    news_timeout_seconds: float = Field(default=8.0, gt=0, le=30)
    news_rate_limit: int = Field(default=20, ge=1, le=120)
    smtp_host: str = ""
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_username: str = ""
    smtp_password: SecretStr = Field(default=SecretStr(""))
    smtp_from_email: str = ""
    smtp_use_tls: bool = True
    alert_recipient_email: str = ""
    analysis_max_tokens: int = Field(default=16000, ge=1000, le=100000)
    analysis_max_output_tokens: int = Field(default=3000, ge=128, le=8192)
    analysis_timeout_seconds: float = Field(default=60.0, gt=0, le=120)
    analysis_max_evidence_per_claim: int = Field(default=6, ge=1, le=12)

    @field_validator("jwt_secret")
    @classmethod
    def validate_jwt_secret(cls, value: SecretStr) -> SecretStr:
        secret = value.get_secret_value()
        if secret and len(secret) < 32:
            raise ValueError("JWT_SECRET must contain at least 32 characters")
        return value

    @field_validator("frontend_url")
    @classmethod
    def normalize_frontend_url(cls, value: str) -> str:
        return value.rstrip("/")


@lru_cache
def get_settings() -> Settings:
    return Settings()
