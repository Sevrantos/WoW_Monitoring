#!/usr/bin/env python3
"""
Головна точка входу для WoW Guild Monitor.
Запускає Discord бота з інтегрованим моніторингом.

Запуск:
    python main.py              # Звичайний запуск
    python main.py --once       # Одноразова перевірка (без бота)
    python main.py --debug      # Запуск з детальним логуванням

Змінні оточення:
    Див. README.md або .env.example
"""

import sys
import os
import logging
import asyncio
import argparse
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor

# Завантажуємо .env файл
from dotenv import load_dotenv
load_dotenv()

from src.config import load_config
from src.monitor import GuildMonitor
from src.discord_notifier import GuildMonitorBot


def setup_logging(debug: bool = False) -> None:
    """
    Налаштовує логування для додатку.
    
    Args:
        debug: Чи включити детальне логування
    """
    # Створюємо директорію для логів
    os.makedirs("logs", exist_ok=True)
    
    level = logging.DEBUG if debug else logging.INFO
    
    # Формат логів
    log_format = "%(asctime)s | %(levelname)-8s | %(name)-25s | %(message)s"
    date_format = "%Y-%m-%d %H:%M:%S"
    
    # Налаштування кореневого логера
    logging.basicConfig(
        level=level,
        format=log_format,
        datefmt=date_format,
        handlers=[
            logging.StreamHandler(sys.stdout),  # Вивід в консоль
            logging.FileHandler(                 # Запис у файл
                f"logs/monitor_{datetime.now().strftime('%Y%m%d')}.log",
                encoding='utf-8'
            )
        ]
    )
    
    # Зменшуємо рівень логування для бібліотек
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("requests").setLevel(logging.WARNING)
    logging.getLogger("discord").setLevel(logging.WARNING)
    logging.getLogger("discord.http").setLevel(logging.WARNING)


def parse_arguments() -> argparse.Namespace:
    """
    Парсить аргументи командного рядка.
    
    Returns:
        argparse.Namespace: Розпарсені аргументи
    """
    parser = argparse.ArgumentParser(
        description="WoW Guild Monitor - Моніторинг гільдії на предмет гри з гравцями з кирилицею",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Приклади використання:
  python main.py                   # Запустити бота з моніторингом
  python main.py --once            # Виконати одноразову перевірку (без бота)
  python main.py --debug           # Запустити з детальним логуванням

Для налаштування використовуйте змінні оточення або файл .env
        """
    )
    
    parser.add_argument(
        "--once",
        action="store_true",
        help="Виконати одноразову перевірку замість запуску бота"
    )
    
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Включити детальне логування (DEBUG рівень)"
    )
    
    parser.add_argument(
        "--version",
        action="version",
        version="WoW Guild Monitor v1.0.0"
    )
    
    return parser.parse_args()


async def run_monitoring_loop(monitor: GuildMonitor, bot: GuildMonitorBot, interval: int):
    """
    Асинхронний цикл моніторингу.
    Запускається паралельно з Discord ботом.
    
    Args:
        monitor: Об'єкт моніторингу
        bot: Discord бот
        interval: Інтервал перевірки в секундах
    """
    logger = logging.getLogger("monitoring_loop")
    
    # Чекаємо поки бот буде готовий
    await bot.wait_until_ready()
    logger.info("Бот готовий, запускаю цикл моніторингу")
    
    # Встановлюємо інтервал перевірки в боті
    bot.check_interval = interval
    
    # Встановлюємо callback для real-time сповіщень
    loop = asyncio.get_event_loop()
    monitor.set_incident_callback(bot.send_incident_notification, loop)
    logger.info("Real-time сповіщення активовано")
    
    # Оновлюємо ростер при старті
    with ThreadPoolExecutor() as executor:
        members = await loop.run_in_executor(
            executor,
            monitor.update_guild_roster
        )
    
    # Відправляємо повідомлення про запуск
    await bot.send_startup_message(
        monitor.config.guild.name,
        len(members)
    )
    
    # Головний цикл моніторингу
    while not bot.is_closed():
        try:
            # Встановлюємо час наступної перевірки
            bot.set_next_check_time(interval)
            
            logger.info("🔄 Запускаю перевірку...")
            
            # Запускаємо перевірку в окремому потоці (щоб не блокувати бота)
            # Сповіщення відправляються одразу через callback
            with ThreadPoolExecutor() as executor:
                members_checked, incidents_found = await loop.run_in_executor(
                    executor,
                    monitor.run_single_check
                )
            
            logger.info(f"✅ Перевірка завершена: {members_checked} членів, {incidents_found} інцидентів")
            
            # Оновлюємо статус бота (інциденти вже враховані через callback)
            bot.bot_status.last_check = datetime.utcnow()
            bot.bot_status.checks_completed += 1
            
        except Exception as e:
            logger.error(f"❌ Помилка в циклі моніторингу: {e}")
            await bot.send_error_notification(str(e))
        
        # Чекаємо до наступної перевірки
        logger.info(f"⏰ Наступна перевірка через {interval} секунд")
        await asyncio.sleep(interval)


async def run_bot(config):
    """
    Запускає Discord бота з моніторингом.
    
    Args:
        config: Конфігурація додатку
    """
    logger = logging.getLogger("main")
    
    # Створюємо монітор
    monitor = GuildMonitor(config)
    monitor.initialize()
    
    # Створюємо бота
    bot = GuildMonitorBot(config.discord)
    bot.monitor = monitor  # Передаємо монітор боту для slash команд
    
    # Запускаємо цикл моніторингу як фонову задачу
    async with bot:
        # Створюємо задачу моніторингу
        monitoring_task = asyncio.create_task(
            run_monitoring_loop(monitor, bot, config.check_interval)
        )
        
        try:
            # Запускаємо бота
            await bot.start(config.discord.bot_token)
        finally:
            # Зупиняємо моніторинг при виході
            monitoring_task.cancel()
            monitor.shutdown()


def run_once(config):
    """
    Виконує одноразову перевірку без запуску бота.
    
    Args:
        config: Конфігурація додатку
    """
    logger = logging.getLogger("main")
    
    # Створюємо монітор
    monitor = GuildMonitor(config)
    monitor.initialize()
    
    try:
        # Оновлюємо ростер
        members = monitor.update_guild_roster()
        logger.info(f"Знайдено {len(members)} членів гільдії")
        
        # Виконуємо перевірку
        members_checked, incidents_found = monitor.run_single_check()
        
        logger.info(f"Перевірено: {members_checked} членів")
        logger.info(f"Знайдено інцидентів: {incidents_found}")
        
    finally:
        monitor.shutdown()


def main() -> int:
    """
    Головна функція додатку.
    
    Returns:
        int: Код виходу (0 - успіх, 1 - помилка)
    """
    # Парсимо аргументи
    args = parse_arguments()
    
    # Налаштовуємо логування
    setup_logging(debug=args.debug)
    
    logger = logging.getLogger("main")
    
    logger.info("=" * 60)
    logger.info("WoW Guild Monitor v1.0.0")
    logger.info("Слава Україні! 🇺🇦")
    logger.info("=" * 60)
    
    try:
        # Завантажуємо конфігурацію
        logger.info("Завантаження конфігурації...")
        config = load_config()
        
        logger.info(f"Гільдія: {config.guild.name}")
        logger.info(f"Сервер: {config.guild.realm} ({config.guild.region.upper()})")
        logger.info(f"Інтервал перевірки: {config.check_interval} сек")
        
        if args.once:
            # Одноразова перевірка без бота
            logger.info("Режим: одноразова перевірка")
            run_once(config)
        else:
            # Запуск бота з моніторингом
            logger.info("Режим: Discord бот з моніторингом")
            asyncio.run(run_bot(config))
            
        return 0
        
    except ValueError as e:
        logger.error(f"Помилка конфігурації: {e}")
        return 1
    except KeyboardInterrupt:
        logger.info("Отримано сигнал завершення (Ctrl+C)")
        return 0
    except Exception as e:
        logger.exception(f"Критична помилка: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
