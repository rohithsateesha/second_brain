from pydantic_settings import BaseSettings
from typing import Literal


class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql+asyncpg://second_brain:second_brain@localhost:5432/second_brain"
    CHROMA_PATH: str = "../data/chroma"
    AI_PROVIDER: Literal["claude", "openai", "grok"] = "claude"

    ANTHROPIC_API_KEY: str = ""
    OPENAI_API_KEY: str = ""
    XAI_API_KEY: str = ""

    class Config:
        env_file = ".env"


settings = Settings()
