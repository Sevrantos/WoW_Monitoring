import os
from dataclasses import dataclass

from src.config.database import DatabaseConfig
from src.config.discord import DiscordConfig
from src.config.guild import GuildConfig


@dataclass
class AppConfig:
    database: DatabaseConfig
    discord: DiscordConfig
    guild: GuildConfig
    check_interval: int
    check_days_back: int
    debug: bool = False


def load_config() -> AppConfig:
    """Завантажує конфігурацію з змінних оточення."""
    required = [
        'POSTGRES_HOST', 'POSTGRES_DB', 'POSTGRES_USER', 'POSTGRES_PASSWORD',
        'DISCORD_BOT_TOKEN', 'DISCORD_CHANNEL_ID', 'DISCORD_OFFICER_ROLE_ID',
        'GUILD_NAME', 'GUILD_REALM', 'GUILD_REGION'
    ]

    missing = [var for var in required if not os.getenv(var)]
    if missing:
        raise ValueError(f"Відсутні змінні: {', '.join(missing)}")

    guild_id = os.getenv('DISCORD_GUILD_ID')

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
            guild_id=int(guild_id) if guild_id else None
        ),
        guild=GuildConfig(
            name=os.getenv('GUILD_NAME', ''),
            realm=os.getenv('GUILD_REALM', ''),
            region=os.getenv('GUILD_REGION', 'eu')
        ),
        check_interval=int(os.getenv('CHECK_INTERVAL', '300')),
        check_days_back=int(os.getenv('CHECK_DAYS_BACK', '2')),
        debug=os.getenv('DEBUG', 'false').lower() == 'true'
    )
