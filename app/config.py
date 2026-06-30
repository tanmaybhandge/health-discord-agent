from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = Field(alias="DATABASE_URL")
    discord_bot_token: str = Field(default="", alias="DISCORD_BOT_TOKEN")
    discord_channel_id: int = Field(default=0, alias="DISCORD_CHANNEL_ID")
    discord_allowed_user_id: int = Field(default=0, alias="DISCORD_ALLOWED_USER_ID")

    timezone: str = Field(default="Asia/Kolkata", alias="TIMEZONE")
    lft_start_date: str = Field(alias="LFT_START_DATE")
    doctor_appointment_start_date: str = Field(alias="DOCTOR_APPOINTMENT_START_DATE")
    event_reminder_hour: int = Field(default=9, alias="EVENT_REMINDER_HOUR")
    ingest_api_key: str = Field(default="", alias="INGEST_API_KEY")


settings = Settings()
