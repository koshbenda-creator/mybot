from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton


def profile_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📅 Календарь", callback_data="menu:calendar")],
        [InlineKeyboardButton(text="🔔 Время уведомлений", callback_data="menu:notify_times")],
        [InlineKeyboardButton(text="📆 Числа месяца", callback_data="menu:edit_days")],
        [InlineKeyboardButton(text="🎉 Добавить праздник", callback_data="menu:add_holiday")],
        [InlineKeyboardButton(text="📍 Изменить точку", callback_data="menu:edit_point")],
    ])


def back_keyboard(back_to: str = "profile") -> InlineKeyboardMarkup:
    buttons = []
    if back_to != "profile":
        buttons.append(InlineKeyboardButton(text="◀️ Назад", callback_data=f"nav:back:{back_to}"))
    buttons.append(InlineKeyboardButton(text="👤 Профиль", callback_data="nav:profile"))
    return InlineKeyboardMarkup(inline_keyboard=[buttons])


def notify_times_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⏰ Предварительное", callback_data="notify:prelim")],
        [InlineKeyboardButton(text="🔔 Текущее", callback_data="notify:current")],
        [InlineKeyboardButton(text="◀️ Назад", callback_data="nav:back:profile"),
         InlineKeyboardButton(text="👤 Профиль", callback_data="nav:profile")],
    ])


def back_and_profile_keyboard(back_to: str = "profile") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="◀️ Назад", callback_data=f"nav:back:{back_to}"),
        InlineKeyboardButton(text="👤 Профиль", callback_data="nav:profile"),
    ]])
