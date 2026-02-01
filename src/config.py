"""
Модуль конфігурації додатку.
Завантажує налаштування з змінних оточення.
"""

import os
from dataclasses import dataclass
from typing import Optional


@dataclass
class DatabaseConfig:
    """Конфігурація бази даних PostgreSQL."""
    host: str
    port: int
    database: str
    user: str
    password: str
    
    @property
    def connection_string(self) -> str:
        """Повертає строку підключення до бази даних."""
        return f"postgresql://{self.user}:{self.password}@{self.host}:{self.port}/{self.database}"


@dataclass
class DiscordConfig:
    """Конфігурація Discord бота."""
    bot_token: str  # Токен бота
    channel_id: int  # ID каналу для сповіщень
    officer_role_id: int  # ID ролі офіцера для пінгу
    guild_id: Optional[int] = None  # ID Discord серверу (для slash команд)


@dataclass
class GuildConfig:
    """Конфігурація гільдії WoW."""
    name: str  # Назва гільдії
    realm: str  # Сервер (реалм)
    region: str  # Регіон (eu, us, kr, tw)


@dataclass
class AppConfig:
    """Головна конфігурація додатку."""
    database: DatabaseConfig
    discord: DiscordConfig
    guild: GuildConfig
    check_interval: int  # Інтервал перевірки в секундах
    check_days_back: int  # За скільки днів перевіряти рани
    debug: bool = False


def load_config() -> AppConfig:
    """
    Завантажує конфігурацію з змінних оточення.
    
    Returns:
        AppConfig: Об'єкт з усіма налаштуваннями
        
    Raises:
        ValueError: Якщо обов'язкові змінні не встановлені
    """
    # Перевірка обов'язкових змінних
    required_vars = [
        'POSTGRES_HOST', 'POSTGRES_DB', 'POSTGRES_USER', 'POSTGRES_PASSWORD',
        'DISCORD_BOT_TOKEN', 'DISCORD_CHANNEL_ID', 'DISCORD_OFFICER_ROLE_ID',
        'GUILD_NAME', 'GUILD_REALM', 'GUILD_REGION'
    ]
    
    missing = [var for var in required_vars if not os.getenv(var)]
    
    if missing:
        raise ValueError(f"Відсутні обов'язкові змінні оточення: {', '.join(missing)}")
    
    return AppConfig(
        database=DatabaseConfig(
            host=os.getenv('POSTGRES_HOST', 'localhost'),
            port=int(os.getenv('POSTGRES_PORT', '5432')),
            database=os.getenv('POSTGRES_DB', 'guild_monitor'),
            user=os.getenv('POSTGRES_USER', 'postgres'),
            password=os.getenv('POSTGRES_PASSWORD', '')
        ),
        discord=DiscordConfig(
            bot_token=os.getenv('DISCORD_BOT_TOKEN', ''),
            channel_id=int(os.getenv('DISCORD_CHANNEL_ID', '0')),
            officer_role_id=int(os.getenv('DISCORD_OFFICER_ROLE_ID', '0')),
            guild_id=int(os.getenv('DISCORD_GUILD_ID', '0')) if os.getenv('DISCORD_GUILD_ID') else None
        ),
        guild=GuildConfig(
            name=os.getenv('GUILD_NAME', ''),
            realm=os.getenv('GUILD_REALM', ''),
            region=os.getenv('GUILD_REGION', 'eu')
        ),
        check_interval=int(os.getenv('CHECK_INTERVAL', '300')),  # 5 хвилин за замовчуванням
        check_days_back=int(os.getenv('CHECK_DAYS_BACK', '2')),  # 2 дні за замовчуванням
        debug=os.getenv('DEBUG', 'false').lower() == 'true'
    )
