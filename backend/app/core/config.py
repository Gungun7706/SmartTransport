"""
Application configuration loaded from environment variables.
Never hardcode secrets here — use .env file or OS environment.
"""

from pathlib import Path
from functools import lru_cache
from pydantic_settings import BaseSettings
from pydantic import field_validator

BACKEND_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./smarttransport.db"

    # JWT
    SECRET_KEY: str = "dev_smarttransport_phase2_super_secret_jwt_key_2026_antigravity_safe"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # CORS
    CORS_ORIGINS: str = "http://localhost:8080,http://127.0.0.1:8080,http://localhost:3000"

    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    DEBUG: bool = False

    @field_validator("DATABASE_URL", mode="after")
    @classmethod
    def normalize_database_url(cls, v: str) -> str:
        """
        Normalize DATABASE_URL for async SQLAlchemy:
        - Convert Render/Heroku postgres:// or postgresql:// to postgresql+asyncpg://
        - Resolve relative SQLite paths deterministically to backend/ dir.
        """
        if v.startswith("postgres://"):
            return "postgresql+asyncpg://" + v[len("postgres://"):]
        if v.startswith("postgresql://"):
            return "postgresql+asyncpg://" + v[len("postgresql://"):]
        if v.startswith("sqlite+aiosqlite:///./"):
            rel_path = v[len("sqlite+aiosqlite:///./"):]
            abs_path = (BACKEND_DIR / rel_path).resolve().as_posix()
            return f"sqlite+aiosqlite:///{abs_path}"
        return v

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    model_config = {
        "env_file": BACKEND_DIR / ".env",
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }


@lru_cache
def get_settings() -> Settings:
    return Settings()
