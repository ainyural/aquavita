import asyncio
import logging
import random
from datetime import datetime, timedelta

from bot_instance import bot
from config import TZ
from database import delete_user
from phrases import SUPPORT_PHRASES

logger = logging.getLogger(__name__)
_jobs: dict[str, asyncio.Task] = {}


def calculate_water_plan(weight: int) -> tuple[int, int, int]:
    """Возвращает (total_ml, portion, count)."""
    raw_total = weight * 35
    pure_water_total = int(raw_total * 0.75)
    portion = 250 if pure_water_total > 2000 else 200
    count = max(round(pure_water_total / portion), 5)
    return pure_water_total, portion, count


async def send_reminder(chat_id: int, amount: int) -> None:
    phrase = random.choice(SUPPORT_PHRASES)
    text = (
        f"🔔 <b>AQUAVITA НА СВЯЗИ!</b>\n\n"
        f"🥛 Твоя цель сейчас: {amount} мл чистой воды.\n\n"
        f"✨ <i>{phrase}</i>\n\n"
        f"📍 Напоминание: Проверь, чтобы телефон не был в режиме «Тихо» или «Не беспокоить»."
    )
    try:
        await bot.send_message(chat_id, text, parse_mode="HTML")
        logger.info(f"Уведомление отправлено пользователю {chat_id}")
    except Exception as e:
        logger.error(f"Ошибка отправки пользователю {chat_id}: {e}")
        if "Forbidden" in str(e):
            # Пользователь заблокировал бота — очищаем всё
            remove_user_jobs(chat_id)
            delete_user(chat_id)
            logger.info(f"Пользователь {chat_id} удалён (бот заблокирован).")


def remove_user_jobs(user_id: int) -> None:
    jobs_to_remove = [job_id for job_id in _jobs if job_id.startswith(f"job_{user_id}")]
    for job_id in jobs_to_remove:
        task = _jobs.pop(job_id)
        task.cancel()


def schedule_reminders_for_user(user_id: int, wake_str: str, sleep_str: str,
                                 count: int, portion: int) -> None:
    """
    Планирует уведомления:
    - Сегодня: равномерно от текущего момента (или wake_up) до sleep_time − 40 мин.
    - Завтра и далее: ежедневные задачи (start_date = завтра, чтобы
      избежать дублирования с однократными задачами на сегодня).
    """
    remove_user_jobs(user_id)

    wake_t = datetime.strptime(wake_str, "%H:%M").time()
    sleep_t = datetime.strptime(sleep_str, "%H:%M").time()

    # Текущее время в нужном часовом поясе
    now = datetime.now(tz=TZ)
    today = now.date()
    tomorrow = today + timedelta(days=1)

    # ── СЕГОДНЯ (разовые задачи) ─────────────────────────────────────────────
    today_start = datetime.combine(today, wake_t, tzinfo=TZ)
    today_end = datetime.combine(today, sleep_t, tzinfo=TZ)
    if today_end <= today_start:
        today_end += timedelta(days=1)  # ложится спать после полуночи

    if now < today_end:
        start_today = max(now, today_start)
        end_today = today_end - timedelta(minutes=40)

        if start_today < end_today:
            active_today = end_today - start_today
            _schedule_one_shot_jobs(user_id, portion, start_today, active_today, count)

    # ── СЛЕДУЮЩИЕ ДНИ (ежедневные задачи, стартуют с завтра) ────────────────
    start_dt = datetime.combine(today, wake_t, tzinfo=TZ)
    end_dt = datetime.combine(today, sleep_t, tzinfo=TZ)
    if end_dt <= start_dt:
        end_dt += timedelta(days=1)

    full_active = end_dt - start_dt - timedelta(minutes=40)
    if full_active.total_seconds() <= 0:
        full_active = timedelta(minutes=1)

    _schedule_cron_jobs(user_id, portion, start_dt, full_active, count, tomorrow)


def _schedule_one_shot_jobs(user_id: int, portion: int,
                             start: datetime, active: timedelta,
                             count: int) -> None:
    if count == 1:
        run_time = start + active / 2
        _add_one_shot_job(f"job_{user_id}_today_0", user_id, portion, run_time)
        logger.info(f"Сегодня для {user_id}: 1 уведомление в {run_time:%H:%M}")
    else:
        interval = active / (count - 1)
        for i in range(count):
            run_time = start + interval * i
            _add_one_shot_job(f"job_{user_id}_today_{i}", user_id, portion, run_time)
        logger.info(f"Сегодня для {user_id}: {count} уведомлений")


def _schedule_cron_jobs(user_id: int, portion: int,
                        start_dt: datetime, full_active: timedelta,
                        count: int, start_date) -> None:
    if count == 1:
        mid_time = start_dt + full_active / 2
        first_run = datetime.combine(start_date, mid_time.time(), tzinfo=TZ)
        _add_daily_job(f"job_{user_id}_cron", user_id, portion, first_run)
        logger.info(f"Для {user_id}: ежедневно в {mid_time.hour:02d}:{mid_time.minute:02d}")
    else:
        interval = full_active / (count - 1)
        for i in range(count):
            run_time = start_dt + interval * i
            first_run = datetime.combine(start_date, run_time.time(), tzinfo=TZ)
            _add_daily_job(f"job_{user_id}_cron_{i}", user_id, portion, first_run)
        logger.info(f"Для {user_id} созданы {count} ежедневных задач (с {start_date})")


def _add_one_shot_job(job_id: str, user_id: int, portion: int, run_time: datetime) -> None:
    _replace_job(job_id, _run_once(job_id, user_id, portion, run_time))


def _add_daily_job(job_id: str, user_id: int, portion: int, first_run: datetime) -> None:
    _replace_job(job_id, _run_daily(job_id, user_id, portion, first_run))


def _replace_job(job_id: str, coroutine) -> None:
    old_task = _jobs.pop(job_id, None)
    if old_task:
        old_task.cancel()
    _jobs[job_id] = asyncio.create_task(coroutine)


async def _run_once(job_id: str, user_id: int, portion: int, run_time: datetime) -> None:
    try:
        await _sleep_until(run_time)
        await send_reminder(user_id, portion)
    except asyncio.CancelledError:
        raise
    finally:
        _jobs.pop(job_id, None)


async def _run_daily(job_id: str, user_id: int, portion: int, first_run: datetime) -> None:
    run_time = _next_daily_run(first_run)
    while True:
        await _sleep_until(run_time)
        await send_reminder(user_id, portion)
        run_time = _next_daily_run(run_time + timedelta(days=1))


async def _sleep_until(run_time: datetime) -> None:
    delay = max((run_time - datetime.now(tz=TZ)).total_seconds(), 0)
    await asyncio.sleep(delay)


def _next_daily_run(run_time: datetime) -> datetime:
    now = datetime.now(tz=TZ)
    while run_time <= now:
        run_time += timedelta(days=1)
    return run_time
