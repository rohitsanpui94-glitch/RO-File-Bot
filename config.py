import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()

@dataclass(frozen=True)
class Settings:
    BOT_TOKEN: str = os.getenv("BOT_TOKEN", "")
    OWNER_ID: int = int(os.getenv("OWNER_ID", "0"))
    MONGODB_URI: str = os.getenv("MONGODB_URI", "")
    DB_NAME: str = os.getenv("DB_NAME", "ro_file_bot")
    FORCE_JOIN_CHANNEL: str = os.getenv("FORCE_JOIN_CHANNEL", "@moviezone0073")
    FORCE_JOIN_URL: str = os.getenv("FORCE_JOIN_URL", "https://t.me/moviezone0073")
    PREMIUM_CONTACT: str = os.getenv("PREMIUM_CONTACT", "@Vip_larka")
    FREE_DAILY_LIMIT: int = int(os.getenv("FREE_DAILY_LIMIT", "3"))
    DELETE_AFTER_SECONDS: int = int(os.getenv("DELETE_AFTER_SECONDS", "60"))
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")

settings = Settings()
if not settings.BOT_TOKEN or not settings.MONGODB_URI or not settings.OWNER_ID:
    raise RuntimeError("Set BOT_TOKEN, OWNER_ID and MONGODB_URI in environment variables.")
