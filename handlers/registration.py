import logging
from aiogram import Router, types, F
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext

from database.session import AsyncSessionLocal
from services import get_user, create_user
from handlers.states import Registration
from handlers.profile import show_profile
from utils import parse_coordinates, parse_visit_days

logger = logging.getLogger(__name__)
router = Router()


@router.message(CommandStart())
async def cmd_start(message: types.Message, state: FSMContext):
    async with AsyncSessionLocal() as session:
        user = await get_user(session, message.from_user.id)

    if user is not None:
        await state.clear()
        await show_profile(message, message.from_user.id)
        return

    await state.set_state(Registration.waiting_name)
    await message.answer(
        "👋 Добро пожаловать!\n\n"
        "Для начала работы пройдите быструю регистрацию.\n\n"
        "Введите ваше <b>имя</b>:",
        parse_mode="HTML",
    )


@router.message(Registration.waiting_name)
async def reg_name(message: types.Message, state: FSMContext):
    name = message.text.strip()
    if len(name) < 2 or len(name) > 100:
        await message.answer("❌ Имя должно быть от 2 до 100 символов. Попробуйте снова:")
        return
    await state.update_data(name=name)
    await state.set_state(Registration.waiting_coordinates)
    await message.answer(
        "📍 Введите <b>координаты целевой точки</b> в формате:\n"
        "<code>lat,lon</code>  или  <code>lat lon</code>\n\n"
        "Пример: <code>53.9045,27.5615</code>",
        parse_mode="HTML",
    )


@router.message(Registration.waiting_coordinates)
async def reg_coordinates(message: types.Message, state: FSMContext):
    coords = parse_coordinates(message.text)
    if coords is None:
        await message.answer(
            "❌ Неверный формат координат.\n"
            "Введите в формате <code>lat,lon</code>, например: <code>53.9045,27.5615</code>",
            parse_mode="HTML",
        )
        return
    await state.update_data(lat=coords[0], lon=coords[1])
    await state.set_state(Registration.waiting_visit_days)
    await message.answer(
        "📆 Введите <b>числа месяца</b> для визитов.\n\n"
        "Допустимые форматы:\n"
        "  <code>5,10,20</code>\n"
        "  <code>5 10 20</code>\n"
        "  <code>5.10.20</code>",
        parse_mode="HTML",
    )


@router.message(Registration.waiting_visit_days)
async def reg_visit_days(message: types.Message, state: FSMContext):
    days = parse_visit_days(message.text)
    if days is None:
        await message.answer(
            "❌ Неверный формат. Введите числа от 1 до 31, например: <code>5,10,20</code>",
            parse_mode="HTML",
        )
        return

    data = await state.get_data()
    async with AsyncSessionLocal() as session:
        user = await create_user(
            session,
            telegram_id=message.from_user.id,
            name=data["name"],
            lat=data["lat"],
            lon=data["lon"],
            visit_days=days,
        )

    await state.clear()
    await message.answer(
        f"✅ Регистрация завершена!\n\n"
        f"Имя: <b>{user.name}</b>\n"
        f"Точка: <code>{user.target_lat}, {user.target_lon}</code>\n"
        f"Числа визитов: <b>{user.visit_days}</b>",
        parse_mode="HTML",
    )
    await show_profile(message, message.from_user.id)
