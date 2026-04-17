# AquaVita

Telegram-бот для расчёта питьевого режима и напоминаний о воде.

## Требования

- Python 3.11
- Telegram bot token от BotFather

## Запуск

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Заполните `API_TOKEN` в `.env`, затем запустите бота:

```bash
python main.py
```

## Запуск через Docker

```bash
docker build -t aquavita .
docker run --env-file .env aquavita
```

## Переменные окружения

```env
API_TOKEN=your_botfather_token_here
DB_PATH=aquavita_pro.db
TIMEZONE=Europe/Moscow
```
