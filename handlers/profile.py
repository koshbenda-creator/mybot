from aiogram import Router, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext

from database.session import AsyncSessionLocal
from services import get_user, get_next_visit
from handlers.keyboards import profile_keyboard

router = Router()


async def show_profile(target: types.Message | types.CallbackQuery, user_id: int):
    async with AsyncSessionLocal() as session:
        user = await get_user(session, user_id)
        if user is None:
            text = "Пользователь не найден. Введите /start для регистрации."
            if isinstance(target, types.CallbackQuery):
                await target.message.edit_text(text)
            else:
                await target.answer(text)
            return

        next_visit = await get_next_visit(session, user)
        next_date_str = (
            next_visit.scheduled_date.strftime("%d.%m.%Y")
            if next_visit else "нет запланированных"
        )
        total = user.visits_done + user.visits_missed
        rate = (user.visits_done / total * 100) if total > 0 else 0.0

        visit_days_str = ", ".join(user.visit_days.split(","))
        text = (
            f"👤 <b>Профиль</b>\n\n"
            f"📛 Имя: {user.name}\n"
            f"📍 Точка: {user.target_lat}, {user.target_lon}\n"
            f"📆 Числа месяца: {visit_days_str}\n\n"
            f"📊 <b>Статистика:</b>\n"
            f"  ✅ Выполнено: {user.visits_done}\n"
            f"  ❌ Пропущено: {user.visits_missed}\n"
            f"  📈 Успешность: {rate:.1f}%\n\n"
            f"📅 Следующий визит: {next_date_str}"
        )
        kb = profile_keyboard()

        if isinstance(target, types.CallbackQuery):
            await target.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
            await target.answer()
        else:
            await target.answer(text, reply_markup=kb, parse_mode="HTML")


@router.message(Command("profile"))
async def cmd_profile(message: types.Message, state: FSMContext):
    await state.clear()
    await show_profile(message, message.from_user.id)
