from __future__ import annotations

from dataclasses import dataclass
from os import getenv


@dataclass(frozen=True)
class Settings:
    """Runtime configuration loaded from environment variables."""

    mongo_uri: str
    mongo_db_name: str
    github_webhook_secret: str | None

    @staticmethod
    def from_env() -> "Settings":
        mongo_uri = getenv("MONGO_URI", "mongodb://localhost:27017")
        mongo_db_name = getenv("MONGO_DB_NAME", "github_events")
        github_webhook_secret = getenv("GITHUB_WEBHOOK_SECRET") or None

        return Settings(
            mongo_uri=mongo_uri,
            mongo_db_name=mongo_db_name,
            github_webhook_secret=github_webhook_secret,
        )

