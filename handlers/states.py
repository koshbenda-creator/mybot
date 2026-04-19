from aiogram.fsm.state import State, StatesGroup


class Registration(StatesGroup):
    waiting_name = State()
    waiting_coordinates = State()
    waiting_visit_days = State()


class EditPoint(StatesGroup):
    waiting_coordinates = State()


class EditDays(StatesGroup):
    waiting_days = State()


class AddHoliday(StatesGroup):
    waiting_dates = State()


class SetNotifyTime(StatesGroup):
    waiting_prelim_time = State()
    waiting_current_time = State()
