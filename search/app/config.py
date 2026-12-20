from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):

    # "model_" is a reserved prefix in Pydantic; the fields below use it on purpose.
    model_config = SettingsConfigDict(protected_namespaces=("settings_",))


    # The embedding model. The name and the revision are written only here.
    model_name: str = "MongoDB/voyage-4-nano"
    model_revision: str = "587d8d6dcaec029a9779c2098d6af020e4a07c01"
    model_dir: str = "/models/voyage-4-nano"
    embedding_dim: int = 1024
    # A longer body is cut at this number of tokens before it goes into the model.
    embedding_max_tokens: int = 1024

    lancedb_path: str = "/data/lancedb"

    cors_origins: list[str] = ["http://localhost:3000"]


settings = Settings()
