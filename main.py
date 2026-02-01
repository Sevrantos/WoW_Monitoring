#!/usr/bin/env python3
import sys
import os
import logging
import asyncio
import argparse
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor

from dotenv import load_dotenv
load_dotenv()

from src.config.settings import load_config
from src.core.monitor import GuildMonitor
from src.bot.client import GuildMonitorBot


def setup_logging(debug: bool = False) -> None:
    os.makedirs("logs", exist_ok=True)

    level = logging.DEBUG if debug else logging.INFO
    log_format = "%(asctime)s | %(levelname)-8s | %(name)-20s | %(message)s"

    logging.basicConfig(
        level=level,
        format=log_format,
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(f"logs/monitor_{datetime.now().strftime('%Y%m%d')}.log", encoding='utf-8')
        ]
    )

    for lib in ["urllib3", "requests", "discord", "discord.http"]:
        logging.getLogger(lib).setLevel(logging.WARNING)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="WoW Guild Monitor")
    parser.add_argument("--once", action="store_true", help="Одноразова перевірка")
    parser.add_argument("--debug", action="store_true", help="Debug режим")
    parser.add_argument("--version", action="version", version="1.0.0")
    return parser.parse_args()


async def run_monitoring_loop(monitor: GuildMonitor, bot: GuildMonitorBot, interval: int):
    logger = logging.getLogger("loop")

    await bot.wait_until_ready()
    logger.info("🚀 Цикл моніторингу запущено")

    bot.check_interval = interval
    loop = asyncio.get_event_loop()
    monitor.set_incident_callback(bot.send_incident_notification, loop)

    with ThreadPoolExecutor() as executor:
        members = await loop.run_in_executor(executor, monitor.update_guild_roster)

    await bot.send_startup_message(monitor.config.guild.name, len(members))

    while not bot.is_closed():
        try:
            bot.set_next_check_time(interval)
            logger.info("Перевірка...")

            with ThreadPoolExecutor() as executor:
                members_checked, incidents_found = await loop.run_in_executor(executor, monitor.run_single_check)

            bot.bot_status.last_check = datetime.utcnow()
            bot.bot_status.checks_completed += 1

        except Exception as e:
            logger.error(f"Помилка: {e}")
            await bot.send_error_notification(str(e))

        logger.info(f"Наступна перевірка через {interval}с")
        await asyncio.sleep(interval)


async def run_bot(config):
    monitor = GuildMonitor(config)
    monitor.initialize()

    bot = GuildMonitorBot(config.discord)
    bot.monitor = monitor

    async with bot:
        task = asyncio.create_task(run_monitoring_loop(monitor, bot, config.check_interval))
        try:
            await bot.start(config.discord.bot_token)
        finally:
            task.cancel()
            monitor.shutdown()


def run_once(config):
    logger = logging.getLogger("main")

    monitor = GuildMonitor(config)
    monitor.initialize()

    try:
        members = monitor.update_guild_roster()
        logger.info(f"👥 {len(members)} членів")

        checked, incidents = monitor.run_single_check()
        logger.info(f" Перевірено: {checked}, інцидентів: {incidents}")
    finally:
        monitor.shutdown()


def main() -> int:
    args = parse_args()
    setup_logging(debug=args.debug)

    logger = logging.getLogger("main")
    logger.info("=" * 50)
    logger.info("Моніторинг русні vers 2.0")
    logger.info("🇺🇦 Knaipa Variativ")
    logger.info("=" * 50)

    try:
        config = load_config()
        logger.info(f" {config.guild.name} @ {config.guild.realm}")

        if args.once:
            run_once(config)
        else:
            asyncio.run(run_bot(config))

        return 0

    except ValueError as e:
        logger.error(f"Конфігурація: {e}")
        return 1
    except KeyboardInterrupt:
        logger.info("Завершення")
        return 0
    except Exception as e:
        logger.exception(f"Критична помилка: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
