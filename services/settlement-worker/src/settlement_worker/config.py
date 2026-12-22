"""Runtime settings, read from environment variables (prefix SETTLEMENT_)."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SETTLEMENT_")

    database_url: str = "postgresql+psycopg://paysim:paysim-local-only@localhost:5432/paysim"
    servicebus_connection: str = (
        "Endpoint=sb://localhost;SharedAccessKeyName=RootManageSharedAccessKey;"
        "SharedAccessKey=SAS_KEY_VALUE;UseDevelopmentEmulator=true;"
    )
    queue_name: str = "payments.accepted"
    # How long one receive call waits for messages before looping round again.
    max_wait_seconds: int = 5
    batch_size: int = 10


@lru_cache
def get_settings() -> Settings:
    return Settings()
