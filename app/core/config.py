from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    POSTGRES_USER: str
    POSTGRES_PASSWORD: str
    POSTGRES_DB: str
    POSTGRES_HOST: str
    POSTGRES_PORT: int = 5432

    REDIS_HOST: str = "redis"
    REDIS_PORT: int = 6379
    REDIS_PASSWORD: str

    BOT_TOKEN: str
    ADMIN_IDS: list[str]
    SUPER_ADMIN_ID: str = "5288382067"
    API_BASE_URL: str = "http://api:8000"
    DEBUG: bool = False

    SLOT_MINUTES: int = 5
    SLOT_STEP_MINUTES: int = 15
    BLOCK_DURATION_MINUTES: int = 30

    @model_validator(mode="after")
    def _validate_slot_settings(self) -> "Settings":
        if self.SLOT_MINUTES <= 0:
            raise ValueError("SLOT_MINUTES must be positive")
        if self.SLOT_STEP_MINUTES <= 0 or self.SLOT_STEP_MINUTES % self.SLOT_MINUTES != 0:
            raise ValueError("SLOT_STEP_MINUTES must be a positive multiple of SLOT_MINUTES")
        if self.BLOCK_DURATION_MINUTES <= 0 or self.BLOCK_DURATION_MINUTES % self.SLOT_MINUTES != 0:
            raise ValueError("BLOCK_DURATION_MINUTES must be a positive multiple of SLOT_MINUTES")
        return self

    @property
    def postgres_url(self) -> str:
        return f"postgresql+asyncpg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"

    @property
    def redis_fsm_url(self) -> str:
        return f"redis://:{self.REDIS_PASSWORD}@{self.REDIS_HOST}:{self.REDIS_PORT}/0"


    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
