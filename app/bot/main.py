import asyncio
import logging
from zoneinfo import ZoneInfo
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.redis import RedisStorage

from apscheduler.schedulers.asyncio import AsyncIOScheduler, SchedulerNotRunningError
from apscheduler.triggers.interval import IntervalTrigger

from app.core.config import settings
from app.bot.utils.api_client import api_client

from app.bot.handlers.start import router as start_router
from app.bot.handlers.booking import router as booking_router
from app.bot.handlers.barber import router as barber_router
from app.bot.handlers.admin import router as admin_router


async def main():
    TZ = ZoneInfo("Europe/Minsk")
    scheduler = AsyncIOScheduler(timezone=TZ)

    scheduler.add_job(
        api_client.update_appointments_status,
        trigger=IntervalTrigger(minutes=1),
        max_instances=1,
        coalesce=True,
        misfire_grace_time=30
    )

    logging.basicConfig(level=logging.INFO)

    bot = Bot(token=settings.BOT_TOKEN)
    storage = RedisStorage.from_url(settings.redis_fsm_url)
    dp = Dispatcher(storage=storage)

    dp.include_router(start_router)
    dp.include_router(booking_router)
    dp.include_router(barber_router)
    dp.include_router(admin_router)

    try:
        logging.info("🚀 Telegram-бот BarberBOT успешно запущен в режиме Polling!")
        await bot.delete_webhook(drop_pending_updates=True)
        scheduler.start()
        logging.info("Планировщик статуса записей запущен")
        await dp.start_polling(bot)
    
    finally:
        if scheduler.running:
            try:
                scheduler.shutdown(wait=True)
            except SchedulerNotRunningError:
                pass
            except Exception:
                logging.exception("Ошибка при остановке планировщика")

        try:
            await api_client.close()
        except Exception:
            logging.exception("Ошибка при закрытии httpx-клиента")

        try:
            await bot.session.close()
        except Exception:
            logging.exception("Ошибка при закрытии сессии бота")
    

if __name__ == "__main__":
    asyncio.run(main())