"""
Telegram bot entrypoint.

First-run token flow:
  - If BOT_TOKEN is not found in config.env or environment,
    the admin is prompted via CLI to enter it.
  - Token is saved to config.env and never asked again.
"""
import asyncio
import logging
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from config import load_token, save_token, SCHEDULER_INTERVAL_SECONDS
from database import init_db
from handlers import registration_router, profile_router, menu_router
from services.notification_service import set_bot, run_notification_tick

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger(__name__)


def prompt_token() -> str:
    print("=" * 60)
    print("Telegram Bot Token не найден.")
    print("Введите токен бота (от @BotFather):")
    token = input("BOT_TOKEN: ").strip()
    if not token:
        print("Токен не может быть пустым. Завершение.")
        sys.exit(1)
    save_token(token)
    print("Токен сохранён в config.env")
    print("=" * 60)
    return token


async def main() -> None:
    # ── Token resolution ──────────────────────────────────────────────────────
    token = load_token()
    if not token:
        token = prompt_token()

    # ── DB init ───────────────────────────────────────────────────────────────
    await init_db()
    logger.info("Database initialised.")

    # ── Bot + Dispatcher ──────────────────────────────────────────────────────
    bot = Bot(
        token=token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=MemoryStorage())

    # Register routers (order matters for FSM priority)
    dp.include_router(registration_router)
    dp.include_router(profile_router)
    dp.include_router(menu_router)

    # ── Notification scheduler ────────────────────────────────────────────────
    set_bot(bot)
    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        run_notification_tick,
        trigger="interval",
        seconds=SCHEDULER_INTERVAL_SECONDS,
        id="global_notification_tick",
        replace_existing=True,
    )
    scheduler.start()
    logger.info(f"Scheduler started (interval={SCHEDULER_INTERVAL_SECONDS}s).")

    # ── Start polling ─────────────────────────────────────────────────────────
    logger.info("Bot is starting...")
    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        scheduler.shutdown(wait=False)
        await bot.session.close()
        logger.info("Bot stopped.")


if __name__ == "__main__":
    asyncio.run(main())
