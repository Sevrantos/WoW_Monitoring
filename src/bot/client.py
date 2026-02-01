import os
import logging
import asyncio
from datetime import datetime, timedelta
from typing import Optional, TYPE_CHECKING

import discord
from discord.ext import commands, tasks

from src.config.discord import DiscordConfig
from src.bot.status import BotStatus
from src.bot.commands.base import MonitorCommands
from src.bot.embeds.status import create_status_embed
from src.bot.embeds.incident import create_incident_embed
from src.models.incident import Incident
from src.styles import STYLE

if TYPE_CHECKING:
    from src.core.monitor import GuildMonitor

logger = logging.getLogger(__name__)


class GuildMonitorBot(commands.Bot):
    """Discord бот для моніторингу гільдії."""

    def __init__(self, config: DiscordConfig):
        intents = discord.Intents.default()
        intents.message_content = True
        intents.guilds = True

        super().__init__(command_prefix="!gm ", intents=intents)

        self.config = config
        self.monitor: Optional['GuildMonitor'] = None
        self.notification_channel: Optional[discord.TextChannel] = None
        self.bot_status = BotStatus()
        self.status_message: Optional[discord.Message] = None
        self.check_interval: int = 300
        self._next_check_time: Optional[datetime] = None
        self.clear_channel_on_start = os.getenv('CLEAR_CHANNEL_ON_START', 'true').lower() == 'true'

    async def setup_hook(self) -> None:
        await self.add_cog(MonitorCommands(self))
        try:
            if self.config.guild_id:
                guild = discord.Object(id=self.config.guild_id)
                self.tree.copy_global_to(guild=guild)
                await self.tree.sync(guild=guild)
                logger.info(f"Команди синхронізовано (guild: {self.config.guild_id})")
            else:
                await self.tree.sync()
                logger.info("Команди синхронізовано (global)")
        except Exception as e:
            logger.error(f"Синхронізація команд: {e}")

    async def on_ready(self) -> None:
        logger.info(f"🤖 Бот онлайн: {self.user}")
        self.notification_channel = self.get_channel(self.config.channel_id)

        if self.notification_channel:
            logger.info(f"Канал: #{self.notification_channel.name}")
        else:
            logger.error(f"Канал {self.config.channel_id} не знайдено!")

        activity = discord.Activity(type=discord.ActivityType.watching, name="за руснею 👀")
        await self.change_presence(activity=activity)

        if not self.update_status_task.is_running():
            self.update_status_task.start()
        if not self.daily_reset_task.is_running():
            self.daily_reset_task.start()

    async def on_disconnect(self) -> None:
        self.bot_status.set_inactive()

    async def close(self) -> None:
        self.bot_status.set_inactive()
        if self.status_message and self.notification_channel:
            try:
                embed = create_status_embed(self.bot_status, 0)
                await self.status_message.edit(embed=embed)
            except:
                pass
        await super().close()

    @tasks.loop(seconds=30)
    async def update_status_task(self):
        if not self.notification_channel or not self.bot_status.is_active:
            return

        try:
            remaining = 0
            if self._next_check_time:
                remaining = max(0, int((self._next_check_time - datetime.utcnow()).total_seconds()))

            embed = create_status_embed(self.bot_status, remaining)

            if self.status_message:
                try:
                    await self.status_message.edit(embed=embed)
                except discord.NotFound:
                    self.status_message = await self.notification_channel.send(embed=embed)
            else:
                self.status_message = await self.notification_channel.send(embed=embed)
        except Exception as e:
            logger.error(f"Оновлення статусу: {e}")

    @update_status_task.before_loop
    async def before_status_update(self):
        await self.wait_until_ready()

    @tasks.loop(minutes=1)
    async def daily_reset_task(self):
        if datetime.utcnow().hour == 22 and datetime.utcnow().minute == 0:
            self.bot_status.reset_daily_stats()

    @daily_reset_task.before_loop
    async def before_daily_reset(self):
        await self.wait_until_ready()

    async def send_startup_message(self, guild_name: str, member_count: int) -> bool:
        if not self.notification_channel:
            return False

        try:
            self.bot_status.set_active(guild_name, member_count)

            if self.clear_channel_on_start:
                await self._cleanup_channel()

            embed = create_status_embed(self.bot_status, self.check_interval)
            self.status_message = await self.notification_channel.send(embed=embed)
            logger.info(f"Статус-повідомлення: {self.status_message.id}")
            return True
        except Exception as e:
            logger.error(f"Startup: {e}")
            return False

    async def _cleanup_channel(self, limit: int = 100):
        if not self.notification_channel:
            return

        try:
            messages = []
            async for msg in self.notification_channel.history(limit=limit):
                messages.append(msg)

            if not messages:
                return

            two_weeks = datetime.utcnow() - timedelta(days=14)
            recent = [m for m in messages if m.created_at.replace(tzinfo=None) > two_weeks]
            old = [m for m in messages if m.created_at.replace(tzinfo=None) <= two_weeks]

            if recent:
                await self.notification_channel.delete_messages(recent)

            for msg in old:
                try:
                    await msg.delete()
                    await asyncio.sleep(0.5)
                except:
                    pass

            logger.info(f"Очищено {len(messages)} повідомлень")
        except discord.Forbidden:
            logger.warning("Немає прав на видалення")
        except Exception as e:
            logger.error(f"Очищення: {e}")

    def set_next_check_time(self, seconds: int) -> None:
        self._next_check_time = datetime.utcnow() + timedelta(seconds=seconds)
        self.check_interval = seconds

    def update_after_check(self, incidents_found: int = 0) -> None:
        self.bot_status.update_check(incidents_found)

    async def send_incident_notification(self, incident: Incident) -> bool:
        if not self.notification_channel:
            return False

        try:
            embed = create_incident_embed(incident)
            mention = f"<@&{self.config.officer_role_id}>"

            await self.notification_channel.send(
                content=f"{mention} {STYLE.emoji.INCIDENT} {STYLE.texts.INCIDENT_TITLE}",
                embed=embed
            )

            self.bot_status.incidents_today += 1
            logger.info(f"Сповіщення: #{incident.id} ({incident.guild_member_name})")
            return True
        except Exception as e:
            logger.error(f"Сповіщення: {e}")
            return False

    async def send_error_notification(self, error_message: str) -> bool:
        if not self.notification_channel:
            return False

        try:
            embed = discord.Embed(
                title="Помилка",
                description=f"```{error_message[:1900]}```",
                color=STYLE.colors.OFFLINE,
                timestamp=datetime.utcnow()
            )
            await self.notification_channel.send(
                content=f"<@&{self.config.officer_role_id}>",
                embed=embed
            )
            return True
        except Exception as e:
            logger.error(f"Error notification: {e}")
            return False
