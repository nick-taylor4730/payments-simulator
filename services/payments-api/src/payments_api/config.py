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


@lru_cache
def get_settings() -> Settings:
    return Settings()
