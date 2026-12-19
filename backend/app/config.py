from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All settings of the back end. Every process reads this one object.

    Each field is read from the environment variable of the same name in
    upper case (DATABASE_URL, MODEL_NAME, ...).
    """

    # "model_" is a reserved prefix in Pydantic; the fields below use it on purpose.
    model_config = SettingsConfigDict(protected_namespaces=("settings_",))

    database_url: str = "postgresql+psycopg://app:app@db:5432/techinsight"

    # The embedding model. The name and the revision are written only here.
    model_name: str = "MongoDB/voyage-4-nano"
    model_revision: str = "587d8d6dcaec029a9779c2098d6af020e4a07c01"
    model_dir: str = "/models/voyage-4-nano"
    embedding_dim: int = 1024
    # A longer body is cut at this number of tokens before it goes into the model.
    embedding_max_tokens: int = 1024

    worker_interval_seconds: float = 5.0
    worker_batch_size: int = 16

    cors_origins: list[str] = ["http://localhost:3000"]


settings = Settings()
