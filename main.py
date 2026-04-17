import asyncio
import logging

from bot_instance import bot, dp, logger, scheduler
from database import get_all_users, init_db
from reminders import schedule_reminders_for_user

import handlers  # noqa: F401 — регистрирует все хендлеры через декораторы


async def restore_schedules() -> None:
    """Восстанавливает расписание уведомлений для всех пользователей из БД."""
    init_db()
    users = get_all_users()
    for user_id, wake_up, sleep_time, portion, count in users:
        try:
            schedule_reminders_for_user(user_id, wake_up, sleep_time, count, portion)
        except Exception as e:
            logger.error(f"Не удалось восстановить расписание для {user_id}: {e}")
    logger.info(f"Восстановлено расписание для {len(users)} пользователей.")


async def main() -> None:
    await restore_schedules()
    scheduler.start()
    logger.info("Бот запущен и готов к работе!")
    await dp.start_polling(bot)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Бот остановлен.")
