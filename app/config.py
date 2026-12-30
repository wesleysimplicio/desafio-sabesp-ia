from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg2://nfse:nfse@localhost:5432/nfse_conference"
    ai_gateway_mode: str = "simulated"
    per_note_cost_cap_brl: float = 1.50
    monthly_cost_cap_brl: float = 3000.0
    monthly_volume: int = 2000
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_host: str = "https://cloud.langfuse.com"
    prompt_version: str = "nfse-v1.0.0"
    eval_accuracy_threshold: float = 0.88


@lru_cache
def get_settings() -> Settings:
    return Settings()