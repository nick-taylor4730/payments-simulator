"""Runtime settings, read from environment variables."""

from decimal import Decimal
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PAYMENTS_")

    # Per-payment limit for the simulated rail; above it a payment is rejected AM02.
    # Override with the PAYMENTS_MAX_AMOUNT environment variable.
    max_amount: Decimal = Field(default=Decimal("10000.00"), gt=0)

    # Where the ledger lives. The default matches compose.yaml for local development.
    # Override with PAYMENTS_DATABASE_URL (in AKS it comes from Key Vault in Phase 4).
    database_url: str = "postgresql+psycopg://paysim:paysim-local-only@localhost:5432/paysim"

    # The local Service Bus emulator. SAS_KEY_VALUE is its fixed, public dev key, not a
    # secret. In Azure (Phase 4) the API signs in with a managed identity instead.
    servicebus_connection: str = (
        "Endpoint=sb://localhost;SharedAccessKeyName=RootManageSharedAccessKey;"
        "SharedAccessKey=SAS_KEY_VALUE;UseDevelopmentEmulator=true;"
    )
    settlement_queue: str = "payments.accepted"


@lru_cache
def get_settings() -> Settings:
    return Settings()
