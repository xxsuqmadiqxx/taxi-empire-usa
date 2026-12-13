from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    database_url: str = "sqlite:///./taxi_empire.db"
    redis_url: str = "redis://localhost:6379/0"
    telegram_bot_token: str = ""
    telegram_bot_username: str = ""
    admin_api_key: str = "change-me"
    admin_totp_secret: str = ""
    app_secret: str = "change-me-too"
    ton_network: str = "mainnet"
    ton_recipient_address: str = ""
    tonapi_token: str = ""
    cors_origins: str = "http://localhost:5173,http://localhost:5174"
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
