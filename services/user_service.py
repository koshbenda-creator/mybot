from datetime import date
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import User, Visit, UserHoliday, GlobalHoliday
from utils.date_utils import (
    get_future_visit_dates, parse_visit_days, haversine_meters
)
from config import DEFAULT_HOLIDAYS, VISIT_RADIUS_METERS


async def get_user(session: AsyncSession, telegram_id: int) -> User | None:
    result = await session.execute(
        select(User).where(User.telegram_id == telegram_id)
    )
    return result.scalar_one_or_none()


async def create_user(
    session: AsyncSession,
    telegram_id: int,
    name: str,
    lat: float,
    lon: float,
    visit_days: list[int],
) -> User:
    user = User(
        telegram_id=telegram_id,
        name=name,
        target_lat=lat,
        target_lon=lon,
        visit_days=",".join(str(d) for d in visit_days),
        registration_date=date.today(),
        state="registered",
    )
    session.add(user)
    await session.flush()
    await _ensure_global_holidays(session)
    await _schedule_future_visits(session, user)
    await session.commit()
    await session.refresh(user)
    return user


async def update_user_coordinates(
    session: AsyncSession, user: User, lat: float, lon: float
) -> None:
    user.target_lat = lat
    user.target_lon = lon
    await session.commit()


async def update_visit_days(
    session: AsyncSession, user: User, visit_days: list[int]
) -> None:
    user.visit_days = ",".join(str(d) for d in visit_days)
    # удаляем только будущие pending-визиты и пересоздаём
    today = date.today()
    await session.execute(
        delete(Visit).where(
            Visit.user_id == user.id,
            Visit.scheduled_date >= today,
            Visit.status == "pending",
        )
    )
    await _schedule_future_visits(session, user)
    await session.commit()


async def update_notification_times(
    session: AsyncSession,
    user: User,
    prelim_time: str | None = None,
    current_time: str | None = None,
) -> None:
    if prelim_time is not None:
        user.prelim_notify_time = prelim_time
    if current_time is not None:
        user.current_notify_time = current_time
    await session.commit()


async def get_user_holidays(session: AsyncSession, user: User) -> set[date]:
    result = await session.execute(
        select(UserHoliday.holiday_date).where(UserHoliday.user_id == user.id)
    )
    return {row[0] for row in result.fetchall()}


async def get_global_holidays(session: AsyncSession) -> set[date]:
    result = await session.execute(select(GlobalHoliday.holiday_date))
    return {row[0] for row in result.fetchall()}


async def get_all_holidays(session: AsyncSession, user: User) -> set[date]:
    g = await get_global_holidays(session)
    u = await get_user_holidays(session, user)
    return g | u


async def add_user_holidays(
    session: AsyncSession, user: User, dates: list[date]
) -> None:
    existing = await get_user_holidays(session, user)
    for d in dates:
        if d not in existing:
            session.add(UserHoliday(user_id=user.id, holiday_date=d))
    await session.flush()
    # пересчитать только будущие pending
    today = date.today()
    await session.execute(
        delete(Visit).where(
            Visit.user_id == user.id,
            Visit.scheduled_date >= today,
            Visit.status == "pending",
        )
    )
    await _schedule_future_visits(session, user)
    await session.commit()


async def get_user_visits(session: AsyncSession, user: User) -> list[Visit]:
    result = await session.execute(
        select(Visit)
        .where(Visit.user_id == user.id)
        .order_by(Visit.scheduled_date)
    )
    return list(result.scalars().all())


async def get_next_visit(session: AsyncSession, user: User) -> Visit | None:
    today = date.today()
    result = await session.execute(
        select(Visit)
        .where(
            Visit.user_id == user.id,
            Visit.scheduled_date >= today,
            Visit.status == "pending",
        )
        .order_by(Visit.scheduled_date)
        .limit(1)
    )
    return result.scalar_one_or_none()


async def get_today_visit(session: AsyncSession, user: User) -> Visit | None:
    today = date.today()
    result = await session.execute(
        select(Visit).where(
            Visit.user_id == user.id,
            Visit.scheduled_date == today,
            Visit.status == "pending",
        )
    )
    return result.scalar_one_or_none()


async def mark_visit_success(
    session: AsyncSession,
    visit: Visit,
    distance_m: float,
) -> None:
    from datetime import datetime
    visit.status = "success"
    visit.completed_at = datetime.now()
    visit.distance_m = distance_m
    visit.day_ended = True

    user_res = await session.execute(select(User).where(User.id == visit.user_id))
    user = user_res.scalar_one()
    user.visits_done += 1
    user.state = "registered"
    await session.commit()


async def mark_visit_missed(session: AsyncSession, visit: Visit) -> None:
    visit.status = "missed"
    visit.day_ended = True

    user_res = await session.execute(select(User).where(User.id == visit.user_id))
    user = user_res.scalar_one()
    user.visits_missed += 1
    user.state = "registered"
    await session.commit()


async def check_location(
    session: AsyncSession,
    user: User,
    user_lat: float,
    user_lon: float,
) -> tuple[bool, float]:
    """Returns (success, distance_m)"""
    distance = haversine_meters(user_lat, user_lon, user.target_lat, user.target_lon)
    return distance <= VISIT_RADIUS_METERS, distance


# ─── Internal helpers ─────────────────────────────────────────────────────────

async def _ensure_global_holidays(session: AsyncSession) -> None:
    existing = await get_global_holidays(session)
    if existing:
        return
    from datetime import datetime
    for ds in DEFAULT_HOLIDAYS:
        d = datetime.strptime(ds, "%d.%m.%Y").date()
        if d not in existing:
            session.add(GlobalHoliday(holiday_date=d))
    await session.flush()


async def _schedule_future_visits(session: AsyncSession, user: User) -> None:
    holidays = await get_all_holidays(session, user)
    visit_days = [int(d) for d in user.visit_days.split(",")]
    future_dates = get_future_visit_dates(
        visit_days=visit_days,
        holidays=holidays,
        from_date=user.registration_date,
        months_ahead=12,
    )
    # existing scheduled dates
    existing_res = await session.execute(
        select(Visit.scheduled_date).where(
            Visit.user_id == user.id,
            Visit.status == "pending",
        )
    )
    existing_dates = {row[0] for row in existing_res.fetchall()}

    for d in future_dates:
        if d not in existing_dates:
            session.add(Visit(user_id=user.id, scheduled_date=d, status="pending"))
    await session.flush()
