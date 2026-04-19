import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).parent
ENV_FILE = BASE_DIR / "config.env"
DB_PATH = BASE_DIR / "bot.db"
DB_URL = f"sqlite+aiosqlite:///{DB_PATH}"

DEFAULT_HOLIDAYS = [
    "01.01.2026", "02.01.2026", "07.01.2026", "08.03.2026",
    "20.04.2026", "21.04.2026", "01.05.2026", "09.05.2026",
    "03.07.2026", "07.11.2026", "25.12.2026",
]

VISIT_RADIUS_METERS = 300
VISIT_END_HOUR = 17
NOTIFICATION_REPEAT_MINUTES = 60
SCHEDULER_INTERVAL_SECONDS = 60


def load_token() -> str | None:
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text().splitlines():
            line = line.strip()
            if line.startswith("BOT_TOKEN="):
                token = line.split("=", 1)[1].strip()
                if token:
                    return token
    return os.environ.get("BOT_TOKEN")


def save_token(token: str) -> None:
    ENV_FILE.write_text(f"BOT_TOKEN={token}\n")
