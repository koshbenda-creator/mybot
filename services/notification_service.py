"""
Global notification engine.
One APScheduler job runs every 60 seconds and handles ALL users.
"""
import logging
from datetime import date, datetime, time

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import User, Visit
from database.session import AsyncSessionLocal
from config import VISIT_END_HOUR, NOTIFICATION_REPEAT_MINUTES

logger = logging.getLogger(__name__)

_bot_ref = None  # set at startup


def set_bot(bot) -> None:
    global _bot_ref
    _bot_ref = bot


async def run_notification_tick() -> None:
    """Called every minute by APScheduler."""
    if _bot_ref is None:
        return
    now = datetime.now()
    today = now.date()
    now_time = now.time().replace(second=0, microsecond=0)

    async with AsyncSessionLocal() as session:
        # Load all users with a pending visit today OR tomorrow (for prelim)
        users_res = await session.execute(select(User))
        users: list[User] = list(users_res.scalars().all())

        for user in users:
            try:
                await _process_user(session, user, now, today, now_time)
            except Exception as e:
                logger.error(f"Notification error for user {user.telegram_id}: {e}")


async def _process_user(
    session: AsyncSession,
    user: User,
    now: datetime,
    today: date,
    now_time: time,
) -> None:
    from datetime import timedelta

    # ── 1. Предварительное уведомление (за день) ──────────────────────────────
    if user.prelim_notify_time:
        prelim_h, prelim_m = _parse_hhmm(user.prelim_notify_time)
        if now_time == time(prelim_h, prelim_m):
            tomorrow = today + timedelta(days=1)
            prelim_visit_res = await session.execute(
                select(Visit).where(
                    Visit.user_id == user.id,
                    Visit.scheduled_date == tomorrow,
                    Visit.status == "pending",
                    Visit.prelim_sent == False,
                )
            )
            prelim_visit = prelim_visit_res.scalar_one_or_none()
            if prelim_visit:
                await _send_message(
                    user.telegram_id,
                    f"⏰ Напоминание!\nЗавтра ({tomorrow.strftime('%d.%m.%Y')}) "
                    f"запланирован визит к точке.\n"
                    f"Координаты: {user.target_lat}, {user.target_lon}",
                )
                prelim_visit.prelim_sent = True
                await session.commit()

    # ── 2. Сегодняшний визит ──────────────────────────────────────────────────
    today_visit_res = await session.execute(
        select(Visit).where(
            Visit.user_id == user.id,
            Visit.scheduled_date == today,
            Visit.status == "pending",
            Visit.day_ended == False,
        )
    )
    visit: Visit | None = today_visit_res.scalar_one_or_none()
    if visit is None:
        return

    # 2a. Старт текущих уведомлений
    if user.current_notify_time and not visit.current_notify_started:
        cur_h, cur_m = _parse_hhmm(user.current_notify_time)
        if now_time >= time(cur_h, cur_m):
            visit.current_notify_started = True
            await session.commit()
            await _send_visit_reminder(user, visit, now)
            visit.last_hourly_sent = now
            await session.commit()
            return

    # 2b. Проверка 17:00 — финал дня
    if now.hour >= VISIT_END_HOUR and visit.current_notify_started:
        await _end_of_day(session, user, visit)
        return

    # 2c. Почасовые уведомления
    if visit.current_notify_started:
        last_sent = visit.last_hourly_sent
        if last_sent is None or (now - last_sent).total_seconds() >= NOTIFICATION_REPEAT_MINUTES * 60:
            await _send_visit_reminder(user, visit, now)
            visit.last_hourly_sent = now
            await session.commit()


async def _end_of_day(session: AsyncSession, user: User, visit: Visit) -> None:
    from services.user_service import mark_visit_missed
    await mark_visit_missed(session, visit)
    await _send_message(
        user.telegram_id,
        "❌ Вы не посетили инспекцию!\n"
        "Визит отмечен как пропущенный.",
    )


async def _send_visit_reminder(user: User, visit: Visit, now: datetime) -> None:
    await _send_message(
        user.telegram_id,
        f"📍 Напоминание о визите!\n"
        f"Сегодня ({visit.scheduled_date.strftime('%d.%m.%Y')}) необходимо посетить точку.\n"
        f"Координаты: {user.target_lat}, {user.target_lon}\n\n"
        f"Отправьте вашу геолокацию для подтверждения визита.",
    )


async def _send_message(telegram_id: int, text: str) -> None:
    if _bot_ref is None:
        return
    try:
        await _bot_ref.send_message(telegram_id, text)
    except Exception as e:
        logger.warning(f"Failed to send message to {telegram_id}: {e}")


def _parse_hhmm(s: str) -> tuple[int, int]:
    h, m = s.split(":")
    return int(h), int(m)
