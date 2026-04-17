import os
from pathlib import Path
from zoneinfo import ZoneInfo


BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"


def load_env(path: Path = ENV_PATH) -> None:
    """Загружает переменные из .env без внешних зависимостей."""
    if not path.exists():
        return

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        if line.startswith("export "):
            line = line[len("export "):].strip()

        key, separator, value = line.partition("=")
        if not separator:
            continue

        key = key.strip()
        value = value.strip().strip("\"'")
        if key:
            os.environ.setdefault(key, value)


load_env()

API_TOKEN = os.getenv("API_TOKEN")
if not API_TOKEN:
    raise RuntimeError(
        "Не задан API_TOKEN. Создайте .env рядом с config.py "
        "и добавьте API_TOKEN=<токен от BotFather>."
    )

DB_PATH = os.getenv("DB_PATH", "aquavita_pro.db")
TIMEZONE = os.getenv("TIMEZONE", "Europe/Moscow")

# Часовой пояс для всех расчётов времени и планировщика
TZ = ZoneInfo(TIMEZONE)
