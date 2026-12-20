from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://app:app@db:5432/techinsight"

    cors_origins: list[str] = ["http://localhost:3000"]


settings = Settings()
