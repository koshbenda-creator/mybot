import re
from datetime import date
from aiogram import Router, types, F
from aiogram.fsm.context import FSMContext

from database.session import AsyncSessionLocal
from services import (
    get_user, update_user_coordinates, update_visit_days,
    update_notification_times, add_user_holidays, get_user_visits, get_next_visit,
    get_all_holidays,
)
from handlers.states import EditPoint, EditDays, AddHoliday, SetNotifyTime
from handlers.keyboards import (
    profile_keyboard, notify_times_keyboard,
    back_and_profile_keyboard,
)
from handlers.profile import show_profile
from utils import parse_coordinates, parse_visit_days, parse_date_ddmmyyyy, get_future_visit_dates

router = Router()


# ── Navigation ────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "nav:profile")
async def nav_profile(cb: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await show_profile(cb, cb.from_user.id)


@router.callback_query(F.data.startswith("nav:back:"))
async def nav_back(cb: types.CallbackQuery, state: FSMContext):
    await state.clear()
    destination = cb.data.split(":", 2)[2]
    if destination == "profile":
        await show_profile(cb, cb.from_user.id)
    elif destination == "notify_times":
        await cb.message.edit_text(
            "🔔 <b>Время уведомлений</b>\n\nВыберите тип уведомления:",
            reply_markup=notify_times_keyboard(),
            parse_mode="HTML",
        )
        await cb.answer()
    else:
        await show_profile(cb, cb.from_user.id)


# ── Calendar ──────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "menu:calendar")
async def menu_calendar(cb: types.CallbackQuery):
    async with AsyncSessionLocal() as session:
        user = await get_user(session, cb.from_user.id)
        if not user:
            await cb.answer("Пользователь не найден", show_alert=True)
            return
        holidays = await get_all_holidays(session, user)
        visit_days = [int(d) for d in user.visit_days.split(",")]
        future_visits = get_future_visit_dates(
            visit_days=visit_days,
            holidays=holidays,
            from_date=user.registration_date,
            months_ahead=3,
        )

    if not future_visits:
        text = "📅 <b>Календарь визитов</b>\n\nНет запланированных визитов."
    else:
        lines = [f"📅 <b>Календарь визитов (ближайшие 3 месяца)</b>\n"]
        today = date.today()
        for d in future_visits:
            marker = "🔹" if d >= today else "✅"
            lines.append(f"{marker} {d.strftime('%d.%m.%Y')} ({_weekday_ru(d.weekday())})")
        text = "\n".join(lines)

    await cb.message.edit_text(
        text,
        reply_markup=back_and_profile_keyboard("profile"),
        parse_mode="HTML",
    )
    await cb.answer()


# ── Notify times menu ─────────────────────────────────────────────────────────

@router.callback_query(F.data == "menu:notify_times")
async def menu_notify_times(cb: types.CallbackQuery):
    await cb.message.edit_text(
        "🔔 <b>Время уведомлений</b>\n\nВыберите тип уведомления:",
        reply_markup=notify_times_keyboard(),
        parse_mode="HTML",
    )
    await cb.answer()


@router.callback_query(F.data == "notify:prelim")
async def notify_prelim(cb: types.CallbackQuery, state: FSMContext):
    await state.set_state(SetNotifyTime.waiting_prelim_time)
    await cb.message.edit_text(
        "⏰ <b>Предварительное уведомление</b>\n\n"
        "Введите время в формате <code>HH:MM</code>\n"
        "Уведомление придёт за 1 день до визита.\n\n"
        "Пример: <code>09:00</code>",
        reply_markup=back_and_profile_keyboard("notify_times"),
        parse_mode="HTML",
    )
    await cb.answer()


@router.callback_query(F.data == "notify:current")
async def notify_current(cb: types.CallbackQuery, state: FSMContext):
    await state.set_state(SetNotifyTime.waiting_current_time)
    await cb.message.edit_text(
        "🔔 <b>Текущее уведомление</b>\n\n"
        "Введите время в формате <code>HH:MM</code>\n"
        "Уведомления начнутся в этот час в день визита и будут повторяться каждый час.\n\n"
        "Пример: <code>08:00</code>",
        reply_markup=back_and_profile_keyboard("notify_times"),
        parse_mode="HTML",
    )
    await cb.answer()


@router.message(SetNotifyTime.waiting_prelim_time)
async def set_prelim_time(message: types.Message, state: FSMContext):
    t = _validate_time(message.text)
    if t is None:
        await message.answer("❌ Неверный формат. Введите время как <code>HH:MM</code>, например <code>09:00</code>", parse_mode="HTML")
        return
    async with AsyncSessionLocal() as session:
        user = await get_user(session, message.from_user.id)
        await update_notification_times(session, user, prelim_time=t)
    await state.clear()
    await message.answer(f"✅ Предварительное уведомление установлено на <b>{t}</b>", parse_mode="HTML")
    await show_profile(message, message.from_user.id)


@router.message(SetNotifyTime.waiting_current_time)
async def set_current_time(message: types.Message, state: FSMContext):
    t = _validate_time(message.text)
    if t is None:
        await message.answer("❌ Неверный формат. Введите время как <code>HH:MM</code>, например <code>08:00</code>", parse_mode="HTML")
        return
    async with AsyncSessionLocal() as session:
        user = await get_user(session, message.from_user.id)
        await update_notification_times(session, user, current_time=t)
    await state.clear()
    await message.answer(f"✅ Текущее уведомление установлено на <b>{t}</b>", parse_mode="HTML")
    await show_profile(message, message.from_user.id)


# ── Edit visit days ───────────────────────────────────────────────────────────

@router.callback_query(F.data == "menu:edit_days")
async def menu_edit_days(cb: types.CallbackQuery, state: FSMContext):
    await state.set_state(EditDays.waiting_days)
    await cb.message.edit_text(
        "📆 <b>Изменить числа месяца</b>\n\n"
        "Введите новые числа, например: <code>5,10,20</code>",
        reply_markup=back_and_profile_keyboard("profile"),
        parse_mode="HTML",
    )
    await cb.answer()


@router.message(EditDays.waiting_days)
async def edit_days_input(message: types.Message, state: FSMContext):
    days = parse_visit_days(message.text)
    if days is None:
        await message.answer("❌ Неверный формат. Пример: <code>5,10,20</code>", parse_mode="HTML")
        return
    async with AsyncSessionLocal() as session:
        user = await get_user(session, message.from_user.id)
        await update_visit_days(session, user, days)
    await state.clear()
    await message.answer(f"✅ Числа визитов обновлены: <b>{', '.join(str(d) for d in days)}</b>", parse_mode="HTML")
    await show_profile(message, message.from_user.id)


# ── Edit point ────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "menu:edit_point")
async def menu_edit_point(cb: types.CallbackQuery, state: FSMContext):
    await state.set_state(EditPoint.waiting_coordinates)
    await cb.message.edit_text(
        "📍 <b>Изменить целевую точку</b>\n\n"
        "Введите новые координаты в формате <code>lat,lon</code>\n"
        "Пример: <code>53.9045,27.5615</code>",
        reply_markup=back_and_profile_keyboard("profile"),
        parse_mode="HTML",
    )
    await cb.answer()


@router.message(EditPoint.waiting_coordinates)
async def edit_point_input(message: types.Message, state: FSMContext):
    coords = parse_coordinates(message.text)
    if coords is None:
        await message.answer("❌ Неверный формат. Пример: <code>53.9045,27.5615</code>", parse_mode="HTML")
        return
    async with AsyncSessionLocal() as session:
        user = await get_user(session, message.from_user.id)
        await update_user_coordinates(session, user, coords[0], coords[1])
    await state.clear()
    await message.answer(f"✅ Точка обновлена: <code>{coords[0]}, {coords[1]}</code>", parse_mode="HTML")
    await show_profile(message, message.from_user.id)


# ── Add holidays ──────────────────────────────────────────────────────────────

@router.callback_query(F.data == "menu:add_holiday")
async def menu_add_holiday(cb: types.CallbackQuery, state: FSMContext):
    await state.set_state(AddHoliday.waiting_dates)
    await cb.message.edit_text(
        "🎉 <b>Добавить праздник</b>\n\n"
        "Введите одну или несколько дат в формате <code>dd.mm.yyyy</code>\n"
        "Каждую дату с новой строки или через запятую.\n\n"
        "Пример:\n<code>01.06.2026\n12.06.2026</code>",
        reply_markup=back_and_profile_keyboard("profile"),
        parse_mode="HTML",
    )
    await cb.answer()


@router.message(AddHoliday.waiting_dates)
async def add_holiday_input(message: types.Message, state: FSMContext):
    raw = re.split(r"[\n,]+", message.text.strip())
    dates = []
    errors = []
    for part in raw:
        part = part.strip()
        if not part:
            continue
        d = parse_date_ddmmyyyy(part)
        if d is None:
            errors.append(part)
        else:
            dates.append(d)

    if errors:
        await message.answer(
            f"❌ Не удалось распознать: {', '.join(errors)}\n"
            "Формат: <code>dd.mm.yyyy</code>",
            parse_mode="HTML",
        )
        return

    if not dates:
        await message.answer("❌ Не введено ни одной даты.")
        return

    async with AsyncSessionLocal() as session:
        user = await get_user(session, message.from_user.id)
        await add_user_holidays(session, user, dates)

    added = ", ".join(d.strftime("%d.%m.%Y") for d in dates)
    await state.clear()
    await message.answer(f"✅ Добавлено праздников: {len(dates)}\n{added}")
    await show_profile(message, message.from_user.id)


# ── Location (visit check) ────────────────────────────────────────────────────

@router.message(F.location)
async def handle_location(message: types.Message):
    from services import get_today_visit, mark_visit_success, check_location
    loc = message.location
    async with AsyncSessionLocal() as session:
        user = await get_user(session, message.from_user.id)
        if not user:
            await message.answer("Вы не зарегистрированы. Введите /start")
            return

        today_visit = await get_today_visit(session, user)
        if today_visit is None:
            await message.answer("📅 Сегодня у вас нет запланированного визита.")
            return

        success, distance = await check_location(
            session, user, loc.latitude, loc.longitude
        )

        if success:
            await mark_visit_success(session, today_visit, distance)
            await message.answer(
                f"✅ Визит подтверждён!\n"
                f"📏 Расстояние до точки: {distance:.0f} м\n"
                f"Отличная работа, {user.name}!"
            )
        else:
            await message.answer(
                f"❌ Вы слишком далеко от точки.\n"
                f"📏 Расстояние: {distance:.0f} м (нужно ≤300 м)\n"
                f"Уведомления продолжатся каждый час."
            )


# ── Helpers ───────────────────────────────────────────────────────────────────

def _validate_time(text: str) -> str | None:
    text = text.strip()
    m = re.match(r"^(\d{1,2}):(\d{2})$", text)
    if not m:
        return None
    h, mi = int(m.group(1)), int(m.group(2))
    if 0 <= h <= 23 and 0 <= mi <= 59:
        return f"{h:02d}:{mi:02d}"
    return None


def _weekday_ru(wd: int) -> str:
    return ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"][wd]
