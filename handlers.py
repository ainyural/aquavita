import logging
from datetime import datetime

from aiogram import types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from bot_instance import dp
from database import delete_user, get_user, save_user
from reminders import calculate_water_plan, remove_user_jobs, schedule_reminders_for_user

logger = logging.getLogger(__name__)


# ── FSM-состояния ─────────────────────────────────────────────────────────────

class UserSetup(StatesGroup):
    weight     = State()
    wake_up    = State()
    sleep_time = State()


# ── Команды ───────────────────────────────────────────────────────────────────

@dp.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    welcome_text = (
        "💧 <b>AquaVita — Твой персональный водный тренер!</b>\n\n"
        "Я помогу тебе соблюдать питьевой режим, учитывая твой вес и график жизни.\n\n"
        "🔍 <b>Как я считаю:</b>\n"
        "1. Беру норму 35 мл на 1 кг веса.\n"
        "2. Вычитаю 25% — это вода, которую ты получаешь из еды.\n"
        "3. Оставшийся объём делю на равные порции.\n\n"
        "⚠️ <b>ВАЖНО:</b> Отключи энергосбережение для Telegram.\n\n"
        "<b>Введи свой вес в килограммах (числом):</b>"
    )
    await message.answer(welcome_text, parse_mode="HTML")
    await state.set_state(UserSetup.weight)


@dp.message(Command("reset"))
async def cmd_reset(message: types.Message, state: FSMContext):
    remove_user_jobs(message.from_user.id)
    delete_user(message.from_user.id)
    await cmd_start(message, state)


@dp.message(Command("myplan"))
async def cmd_myplan(message: types.Message):
    user_data = get_user(message.from_user.id)
    if not user_data:
        await message.answer("Ты ещё не настроил бота. Напиши /start, чтобы начать.")
        return
    text = (
        f"📊 <b>Твой текущий план AquaVita:</b>\n\n"
        f"⚖️ Вес: {user_data['weight']} кг\n"
        f"🌅 Пробуждение: {user_data['wake_up']}\n"
        f"🌙 Отход ко сну: {user_data['sleep_time']}\n"
        f"🥤 Суточная норма чистой воды: {user_data['total_ml']} мл\n"
        f"🍷 Порция: {user_data['portion']} мл\n"
        f"🔔 Количество приёмов: {user_data['count']}\n\n"
        f"Если хочешь изменить параметры, используй /reset."
    )
    await message.answer(text, parse_mode="HTML")


@dp.message(Command("help"))
async def cmd_help(message: types.Message):
    help_text = (
        "📖 <b>Доступные команды:</b>\n\n"
        "/start — начать настройку бота\n"
        "/myplan — показать текущий план\n"
        "/reset — сбросить настройки и настроить заново\n"
        "/help — показать это сообщение\n\n"
        "Бот будет присылать напоминания выпить воду в течение дня.\n"
        "Чтобы изменить параметры, используйте /reset."
    )
    await message.answer(help_text, parse_mode="HTML")


# ── FSM-обработчики ───────────────────────────────────────────────────────────

@dp.message(UserSetup.weight)
async def process_weight(message: types.Message, state: FSMContext):
    text = message.text.strip() if message.text else ""
    if not text.isdigit() or int(text) <= 0:
        await message.answer("Пожалуйста, введи только положительное число (например, 70).")
        return
    await state.update_data(weight=int(text))
    await message.answer("Во сколько ты обычно просыпаешься? (Формат ЧЧ:ММ, например 07:00)")
    await state.set_state(UserSetup.wake_up)


@dp.message(UserSetup.wake_up)
async def process_wake(message: types.Message, state: FSMContext):
    try:
        datetime.strptime(message.text.strip(), "%H:%M")
        await state.update_data(wake_up=message.text.strip())
        await message.answer("Во сколько ты ложишься спать? (Формат ЧЧ:ММ, например 23:30)")
        await state.set_state(UserSetup.sleep_time)
    except ValueError:
        await message.answer("Неверный формат времени! Напиши, например, 08:30")


@dp.message(UserSetup.sleep_time)
async def process_sleep(message: types.Message, state: FSMContext):
    try:
        sleep_str = message.text.strip()
        datetime.strptime(sleep_str, "%H:%M")
    except ValueError:
        await message.answer("Неверный формат времени! Напиши, например, 22:00")
        return

    data = await state.get_data()
    total, portion, count = calculate_water_plan(data['weight'])
    user_id = message.from_user.id

    save_user(user_id, data['weight'], data['wake_up'], sleep_str, portion, count, total)
    schedule_reminders_for_user(user_id, data['wake_up'], sleep_str, count, portion)

    result_text = (
        f"📊 <b>Твой личный план AquaVita готов!</b>\n\n"
        f"🔹 Суточная норма чистой воды: {total} мл.\n"
        f"🔹 Режим: {count} раз(а) в день по {portion} мл.\n\n"
        f"⏰ Первое напоминание придёт сегодня в ближайшее время.\n"
        f"Я буду присылать их автоматически каждый день.\n\n"
        f"<b>Пей воду и будь здоров!</b>"
    )
    await message.answer(result_text, parse_mode="HTML")
    await state.clear()
