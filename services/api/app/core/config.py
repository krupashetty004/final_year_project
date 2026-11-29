from functools import lru_cache
import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import model_validator


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=os.environ.get("RETAIL_API_ENV_FILE") or (".env", Path(__file__).resolve().parents[2] / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "AI Powered Retail Connect API"
    API_ENV: str = "development"
    API_HOST: str = "127.0.0.1"
    API_PORT: int = 8000

    DATABASE_URL: str = "postgresql+psycopg://postgres:postgres@localhost:5432/retail_connect"
    SUPABASE_URL: str = ""
    SUPABASE_ANON_KEY: str = ""
    SUPABASE_SERVICE_ROLE_KEY: str = ""
    SUPABASE_STORAGE_BUCKET: str = "kirana-product-images"

    JWT_SECRET: str = "change-me-in-production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    OLLAMA_BASE_URL: str = ""
    OLLAMA_MODEL: str = ""
    OSRM_BASE_URL: str = ""
    TEXT_EMBEDDING_MODEL_DIR: str = ""
    SPEECH_MODEL_DIR: str = ""
    VISION_SERVICE_URL: str = "http://localhost:8001"
    GEMINI_API_KEY: str = ""
    SYNTHETIC_SEED: int = 42
    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:5173"

    @model_validator(mode="after")
    def validate_production(self):
        if self.JWT_ALGORITHM!="HS256" or not 1<=self.ACCESS_TOKEN_EXPIRE_MINUTES<=1440:
            raise ValueError("Invalid JWT algorithm or lifetime")
        if self.API_ENV.lower() == "production" and (len(self.JWT_SECRET.encode("utf-8")) < 32 or self.JWT_SECRET.lower().startswith("change-me")):
            raise ValueError("Production requires a unique JWT_SECRET of at least 32 bytes")
        if "*" in [origin.strip() for origin in self.CORS_ORIGINS.split(",")]:
            raise ValueError("Wildcard CORS origins are not permitted")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
