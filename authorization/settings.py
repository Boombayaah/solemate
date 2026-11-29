from pydantic_settings import BaseSettings, SettingsConfigDict
from pathlib import Path


class Settings(BaseSettings):
    app_name: str = "SoleMate"
    environment: str = "development"
    debug: bool = False
    secret_key: str = "unsafe-development-secret-change-me"
    access_token_expire_minutes: int = 60
    database_url: str = "sqlite:///./solemate_dev.db" # TODO: Panggil variable environment
    bank_name: str = "Bank Mandiri"
    bank_account_name: str = "PT SoleMate Indonesia"
    bank_account_number: str = "1234567890"
    model_config = SettingsConfigDict(
        env_file=".secrets/.env", env_file_encoding="utf-8", extra="ignore"
    )


settings = Settings()
