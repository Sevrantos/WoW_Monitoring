"""
Модуль Discord бота.
Використовує discord.py для повноцінної інтеграції з Discord.
Підтримує slash команди, автоматичні сповіщення та живий статус.
"""

import logging
import asyncio
import os
from datetime import datetime, timedelta, timezone
from typing import List, Optional, TYPE_CHECKING, Callable, Awaitable

import discord
from discord import app_commands
from discord.ext import commands, tasks

from .models import Incident, WarnLevel, DungeonRole
from .config import DiscordConfig
from .styles import STYLE

if TYPE_CHECKING:
    from .monitor import GuildMonitor


logger = logging.getLogger(__name__)

# Київський часовий пояс (UTC+2, влітку UTC+3)
KYIV_OFFSET = timedelta(hours=2)


class BotStatus:
    """
    Клас для управління статусом бота.
    Зберігає інформацію про поточний стан моніторингу.
    """
    
    def __init__(self):
        self.is_active: bool = False
        self.last_check: Optional[datetime] = None
        self.members_count: int = 0
        self.incidents_today: int = 0
        self.total_incidents: int = 0
        self.last_incident: Optional[Incident] = None
        self.guild_name: str = ""
        self.started_at: Optional[datetime] = None
        self.checks_completed: int = 0
        
    def set_active(self, guild_name: str, members_count: int):
        """Встановлює статус активним."""
        self.is_active = True
        self.guild_name = guild_name
        self.members_count = members_count
        self.started_at = datetime.utcnow()
        
    def set_inactive(self):
        """Встановлює статус неактивним."""
        self.is_active = False
        
    def update_check(self, incidents_found: int = 0):
        """Оновлює статус після перевірки."""
        self.last_check = datetime.utcnow()
        self.checks_completed += 1
        self.incidents_today += incidents_found
        self.total_incidents += incidents_found
        
    def reset_daily_stats(self):
        """Скидає денну статистику (о 00:00 Київ)."""
        self.incidents_today = 0
        logger.info("🔄 Скинуто денну статистику інцидентів")


class EmbedBuilder:
    """
    Клас для створення Discord Embed повідомлень.
    Використовує стилі з styles.py для легкої кастомізації.
    """
    
    @classmethod
    def _get_role_emoji(cls, role: DungeonRole) -> str:
        """Повертає emoji для ролі."""
        return {
            DungeonRole.TANK: STYLE.emoji.TANK,
            DungeonRole.HEALER: STYLE.emoji.HEALER,
            DungeonRole.DPS: STYLE.emoji.DPS,
            DungeonRole.UNKNOWN: STYLE.emoji.UNKNOWN
        }.get(role, STYLE.emoji.UNKNOWN)
    
    @classmethod
    def _get_warn_color(cls, warn_level: Optional[WarnLevel]) -> int:
        """Повертає колір для рівня попередження."""
        if warn_level == WarnLevel.FIRST:
            return STYLE.colors.WARNING_1
        elif warn_level == WarnLevel.SECOND:
            return STYLE.colors.WARNING_2
        elif warn_level == WarnLevel.THIRD:
            return STYLE.colors.WARNING_3
        return STYLE.colors.INFO
    
    @classmethod
    def _get_warn_emoji(cls, warn_level: Optional[WarnLevel]) -> str:
        """Повертає emoji для рівня попередження."""
        if warn_level == WarnLevel.FIRST:
            return STYLE.emoji.WARNING_1
        elif warn_level == WarnLevel.SECOND:
            return STYLE.emoji.WARNING_2
        elif warn_level == WarnLevel.THIRD:
            return STYLE.emoji.WARNING_3
        return STYLE.emoji.WARNING
    
    @classmethod
    def _format_time_ago(cls, dt: Optional[datetime]) -> str:
        """Форматує час як 'X хв тому'."""
        if not dt:
            return STYLE.texts.TIME_WAITING
            
        time_ago = datetime.utcnow() - dt
        minutes_ago = int(time_ago.total_seconds() / 60)
        
        if minutes_ago == 0:
            return STYLE.texts.TIME_JUST_NOW
        elif minutes_ago < 60:
            return STYLE.texts.TIME_MINUTES_AGO.format(minutes=minutes_ago)
        else:
            hours = minutes_ago // 60
            return STYLE.texts.TIME_HOURS_AGO.format(hours=hours)
    
    @classmethod
    def _format_time_remaining(cls, seconds: int) -> str:
        """Форматує час до наступної перевірки."""
        if seconds <= 0:
            return STYLE.texts.TIME_NONE
            
        mins = seconds // 60
        secs = seconds % 60
        
        if mins > 0:
            return STYLE.texts.TIME_IN_MINUTES.format(minutes=mins, seconds=secs)
        else:
            return STYLE.texts.TIME_IN_SECONDS.format(seconds=secs)
    
    @classmethod
    def create_status_embed(cls, status: BotStatus, next_check_seconds: int = 0) -> discord.Embed:
        """Створює embed для статусу бота."""
        if status.is_active:
            color = STYLE.colors.ONLINE
            status_emoji = STYLE.emoji.ONLINE
            status_text = STYLE.texts.STATUS_ONLINE
        else:
            color = STYLE.colors.OFFLINE
            status_emoji = STYLE.emoji.OFFLINE
            status_text = STYLE.texts.STATUS_OFFLINE
        
        embed = discord.Embed(
            title=f"{STYLE.emoji.GUILD} {STYLE.texts.STATUS_TITLE.format(guild_name=status.guild_name)}",
            description=STYLE.texts.STATUS_DESCRIPTION,
            color=color
        )
        
        if STYLE.images.THUMBNAIL:
            embed.set_thumbnail(url=STYLE.images.THUMBNAIL)
        
        # Рядок 1
        embed.add_field(name=STYLE.texts.FIELD_STATUS, value=f"{status_emoji} {status_text}", inline=True)
        embed.add_field(name=STYLE.texts.FIELD_MEMBERS, value=f"**{status.members_count}**", inline=True)
        embed.add_field(name=STYLE.texts.FIELD_INCIDENTS_TODAY, value=f"**{status.incidents_today}**", inline=True)
        
        # Рядок 2
        embed.add_field(name=STYLE.texts.FIELD_LAST_CHECK, value=cls._format_time_ago(status.last_check), inline=True)
        
        if status.is_active and next_check_seconds > 0:
            next_text = cls._format_time_remaining(next_check_seconds)
        else:
            next_text = STYLE.texts.TIME_NONE
        embed.add_field(name=STYLE.texts.FIELD_NEXT_CHECK, value=next_text, inline=True)
        embed.add_field(name=STYLE.texts.FIELD_TOTAL_CHECKS, value=f"**{status.checks_completed}**", inline=True)
        
        current_time = datetime.utcnow().strftime("%d-%m-%Y %H:%M:%S")
        embed.set_footer(text=STYLE.texts.FOOTER_TEXT.format(timestamp=current_time), icon_url=STYLE.images.FOOTER_ICON)
        
        return embed
    
    @classmethod
    def create_incident_embed(cls, incident: Incident) -> discord.Embed:
        """Створює embed для сповіщення про інцидент."""
        color = cls._get_warn_color(incident.warn_level)
        warn_emoji = cls._get_warn_emoji(incident.warn_level)
        role_emoji = cls._get_role_emoji(incident.role)
        
        embed = discord.Embed(
            title=f"{warn_emoji} {STYLE.texts.INCIDENT_TITLE}",
            description=STYLE.texts.INCIDENT_DESCRIPTION.format(member_name=incident.guild_member_name),
            color=color,
            url=incident.raider_io_run_url if incident.raider_io_run_url else None
        )
        
        # Рядок 1
        embed.add_field(name=f"{STYLE.emoji.PLAYER} {STYLE.texts.FIELD_OFFENDER}", value=f"**{incident.guild_member_name}**", inline=True)
        embed.add_field(name=f"{role_emoji} {STYLE.texts.FIELD_ROLE}", value=incident.role.value.upper(), inline=True)
        embed.add_field(name=f"{STYLE.emoji.WARNING} {STYLE.texts.FIELD_WARNING}", value=f"#{incident.warn_level.value}" if incident.warn_level else "—", inline=True)
        
        # Рядок 2
        embed.add_field(name=f"{STYLE.emoji.DUNGEON} {STYLE.texts.FIELD_DUNGEON}", value=f"**{incident.dungeon_name}** +{incident.dungeon_level}", inline=True)
        embed.add_field(name=f"{STYLE.emoji.TIME} {STYLE.texts.FIELD_TIME}", value=incident.dungeon_completed_at.strftime("%d.%m.%Y %H:%M") if incident.dungeon_completed_at else "Невідомо", inline=True)
        embed.add_field(name=f"{STYLE.emoji.LINK} {STYLE.texts.FIELD_LINK}", value=f"[Raider.IO]({incident.raider_io_run_url})" if incident.raider_io_run_url else "—", inline=True)
        
        # Гравці з кирилицею
        if isinstance(incident.russian_players, list) and incident.russian_players:
            players_text = "\n".join([
                f"• **{p.get('name', '???')}** ({p.get('realm', '???')}) — {cls._get_role_emoji(DungeonRole(p.get('role', 'dps')))} {p.get('role', 'dps').upper()}"
                for p in incident.russian_players[:5]
            ])
            if len(incident.russian_players) > 5:
                players_text += f"\n... та ще {len(incident.russian_players) - 5}"
        else:
            players_text = "Немає даних"
            
        player_count = len(incident.russian_players) if isinstance(incident.russian_players, list) else 0
        embed.add_field(
            name=f"{STYLE.emoji.CYRILLIC} {STYLE.texts.FIELD_CYRILLIC_PLAYERS.format(count=player_count)}",
            value=players_text[:1024],
            inline=False
        )
        
        embed.set_footer(text=STYLE.texts.FOOTER_SIMPLE)
        
        return embed
    
    @classmethod
    def create_stats_embed(cls, total_incidents: int, unique_offenders: int, warn_counts: dict, top_offenders: List[tuple], days: int = 30) -> discord.Embed:
        """Створює embed зі статистикою."""
        color = STYLE.colors.OFFLINE if total_incidents > 0 else STYLE.colors.SUCCESS
        
        embed = discord.Embed(
            title="📊 Статистика порушень",
            description=f"За останні **{days}** днів",
            color=color,
            timestamp=datetime.utcnow()
        )
        
        embed.add_field(name=f"{STYLE.emoji.INCIDENT} Всього інцидентів", value=str(total_incidents), inline=True)
        embed.add_field(name=f"{STYLE.emoji.PLAYER} Унікальних порушників", value=str(unique_offenders), inline=True)
        
        warn_text = f"1-ше: {warn_counts.get('FIRST', 0)} | 2-ге: {warn_counts.get('SECOND', 0)} | 3-тє: {warn_counts.get('THIRD', 0)}"
        embed.add_field(name=f"{STYLE.emoji.WARNING} Попередження", value=warn_text, inline=False)
        
        if top_offenders:
            top_text = "\n".join([
                f"**{i+1}.** {name} — {count} інцидентів"
                for i, (name, count) in enumerate(top_offenders[:5])
            ])
            embed.add_field(name="🏆 Топ порушників", value=top_text, inline=False)
        
        embed.set_footer(text=STYLE.texts.FOOTER_SIMPLE)
        
        return embed
    
    @classmethod
    def create_test_embed(cls, member_name: str, realm: str, runs_count: int, cyrillic_found: int, runs_details: List[dict]) -> discord.Embed:
        """Створює embed для результатів перевірки персонажа."""
        if cyrillic_found > 0:
            color = STYLE.colors.WARNING_2
            status = f"⚠️ Знайдено {cyrillic_found} ранів з кирилицею"
        else:
            color = STYLE.colors.SUCCESS
            status = "✅ Кирилицю не знайдено"
        
        embed = discord.Embed(
            title=f"🔍 Перевірка: {member_name}",
            description=f"Сервер: **{realm}**\nПеревірено ранів: **{runs_count}**\n\n{status}",
            color=color
        )
        
        if runs_details:
            runs_text = ""
            for run in runs_details[:10]:
                if run['has_cyrillic']:
                    emoji = "🔴"
                    players = ", ".join(run['cyrillic_players'][:3])
                    if len(run['cyrillic_players']) > 3:
                        players += f" +{len(run['cyrillic_players']) - 3}"
                    runs_text += f"{emoji} **{run['dungeon']}** +{run['level']} — {players}\n"
                else:
                    runs_text += f"✅ {run['dungeon']} +{run['level']}\n"
            
            embed.add_field(name="Останні рани", value=runs_text[:1024] or "Немає даних", inline=False)
        
        embed.set_footer(text=STYLE.texts.FOOTER_SIMPLE)
        return embed


class GuildMonitorBot(commands.Bot):
    """
    Головний клас Discord бота.
    Підтримує живий статус, slash команди та сповіщення.
    """
    
    def __init__(self, config: DiscordConfig):
        """Ініціалізує бота."""
        intents = discord.Intents.default()
        intents.message_content = True
        intents.guilds = True
        
        super().__init__(
            command_prefix="!gm ",
            intents=intents,
            description="WoW Guild Monitor Bot - Моніторинг гільдії"
        )
        
        self.config = config
        self.monitor: Optional['GuildMonitor'] = None
        self.notification_channel: Optional[discord.TextChannel] = None
        
        # Живий статус
        self.bot_status = BotStatus()
        self.status_message: Optional[discord.Message] = None
        self.check_interval: int = 300
        self._next_check_time: Optional[datetime] = None
        
        # Налаштування очищення каналу
        self.clear_channel_on_start = os.getenv('CLEAR_CHANNEL_ON_START', 'true').lower() == 'true'
        
    async def setup_hook(self) -> None:
        """Реєструє slash команди при запуску."""
        await self.add_cog(MonitorCommands(self))
        
        try:
            if self.config.guild_id:
                guild = discord.Object(id=self.config.guild_id)
                self.tree.copy_global_to(guild=guild)
                await self.tree.sync(guild=guild)
                logger.info(f"Slash команди синхронізовано для сервера {self.config.guild_id}")
            else:
                await self.tree.sync()
                logger.info("Slash команди синхронізовано глобально")
        except Exception as e:
            logger.error(f"Помилка синхронізації команд: {e}")
        
    async def on_ready(self) -> None:
        """Викликається коли бот готовий."""
        logger.info(f"Бот запущено як {self.user} (ID: {self.user.id})")
        
        self.notification_channel = self.get_channel(self.config.channel_id)
        
        if self.notification_channel:
            logger.info(f"Канал сповіщень: #{self.notification_channel.name}")
        else:
            logger.error(f"Канал з ID {self.config.channel_id} не знайдено!")
        
        activity = discord.Activity(type=discord.ActivityType.watching, name="за руснею в гільдії 👀")
        await self.change_presence(activity=activity)
        
        # Запускаємо фонові задачі
        if not self.update_status_message.is_running():
            self.update_status_message.start()
        
        if not self.daily_reset_task.is_running():
            self.daily_reset_task.start()
    
    async def on_disconnect(self) -> None:
        """Викликається при відключенні."""
        self.bot_status.set_inactive()
        logger.warning("Бот відключено від Discord")
    
    async def close(self) -> None:
        """Викликається при закритті бота."""
        logger.info("Закриття бота - оновлюю статус на Офлайн...")
        self.bot_status.set_inactive()
        
        if self.status_message and self.notification_channel:
            try:
                embed = EmbedBuilder.create_status_embed(self.bot_status, 0)
                await self.status_message.edit(embed=embed)
            except Exception as e:
                logger.error(f"Не вдалося оновити статус при закритті: {e}")
        
        await super().close()
    
    @tasks.loop(seconds=30)
    async def update_status_message(self):
        """Оновлює статус-повідомлення кожні 30 секунд."""
        if not self.notification_channel or not self.bot_status.is_active:
            return
        
        try:
            if self._next_check_time:
                remaining = (self._next_check_time - datetime.utcnow()).total_seconds()
                next_check_seconds = max(0, int(remaining))
            else:
                next_check_seconds = self.check_interval
            
            embed = EmbedBuilder.create_status_embed(self.bot_status, next_check_seconds)
            
            if self.status_message:
                try:
                    await self.status_message.edit(embed=embed)
                except discord.NotFound:
                    self.status_message = await self.notification_channel.send(embed=embed)
            else:
                self.status_message = await self.notification_channel.send(embed=embed)
                
        except Exception as e:
            logger.error(f"Помилка оновлення статусу: {e}")

    @update_status_message.before_loop
    async def before_status_update(self):
        await self.wait_until_ready()
    
    @tasks.loop(minutes=1)
    async def daily_reset_task(self):
        """Скидає лічильник інцидентів о 00:00 за Києвом (22:00 UTC)."""
        now_utc = datetime.utcnow()
        # Київ = UTC+2 (зимовий час) або UTC+3 (літній)
        # Для простоти використовуємо UTC+2
        # 00:00 Київ = 22:00 UTC попереднього дня
        if now_utc.hour == 22 and now_utc.minute == 0:
            self.bot_status.reset_daily_stats()
            logger.info("🔄 Скинуто денну статистику (00:00 Київ)")

    @daily_reset_task.before_loop
    async def before_daily_reset(self):
        await self.wait_until_ready()
    
    async def send_startup_message(self, guild_name: str, member_count: int) -> bool:
        """Очищує канал і створює статус-повідомлення."""
        if not self.notification_channel:
            return False
        
        try:
            self.bot_status.set_active(guild_name, member_count)
            
            # Очищаємо канал якщо увімкнено
            if self.clear_channel_on_start:
                await self._cleanup_channel()
            
            # Створюємо статус-повідомлення
            status_embed = EmbedBuilder.create_status_embed(self.bot_status, self.check_interval)
            self.status_message = await self.notification_channel.send(embed=status_embed)
            
            logger.info(f"Створено статус-повідомлення ID: {self.status_message.id}")
            return True
            
        except Exception as e:
            logger.error(f"Помилка відправки startup повідомлення: {e}")
            return False
    
    async def _cleanup_channel(self, limit: int = 100):
        """Видаляє ВСІ повідомлення в каналі (не тільки бота)."""
        if not self.notification_channel:
            return
            
        try:
            deleted_count = 0
            
            # Спробуємо bulk delete (працює для повідомлень молодших 14 днів)
            try:
                messages = []
                async for message in self.notification_channel.history(limit=limit):
                    messages.append(message)
                
                if messages:
                    # Discord дозволяє bulk delete тільки для повідомлень молодших 14 днів
                    two_weeks_ago = datetime.utcnow() - timedelta(days=14)
                    recent_messages = [m for m in messages if m.created_at.replace(tzinfo=None) > two_weeks_ago]
                    old_messages = [m for m in messages if m.created_at.replace(tzinfo=None) <= two_weeks_ago]
                    
                    # Bulk delete для нових повідомлень
                    if recent_messages:
                        await self.notification_channel.delete_messages(recent_messages)
                        deleted_count += len(recent_messages)
                    
                    # Поодиноке видалення для старих
                    for msg in old_messages:
                        try:
                            await msg.delete()
                            deleted_count += 1
                            await asyncio.sleep(0.5)
                        except:
                            pass
                            
            except discord.Forbidden:
                # Немає прав на bulk delete, видаляємо по одному
                async for message in self.notification_channel.history(limit=limit):
                    try:
                        await message.delete()
                        deleted_count += 1
                        await asyncio.sleep(0.5)
                    except:
                        pass
            
            if deleted_count > 0:
                logger.info(f"🧹 Очищено канал: видалено {deleted_count} повідомлень")
                
        except discord.Forbidden:
            logger.warning("⚠️ Немає прав на видалення повідомлень в каналі")
        except Exception as e:
            logger.error(f"Помилка очищення каналу: {e}")
    
    def set_next_check_time(self, seconds: int):
        """Встановлює час наступної перевірки."""
        self._next_check_time = datetime.utcnow() + timedelta(seconds=seconds)
        self.check_interval = seconds
    
    def update_after_check(self, incidents_found: int = 0):
        """Оновлює статус після перевірки."""
        self.bot_status.update_check(incidents_found)
    
    async def send_incident_notification(self, incident: Incident) -> bool:
        """Відправляє сповіщення про інцидент ОДРАЗУ."""
        if not self.notification_channel:
            logger.error("Канал сповіщень не налаштовано")
            return False
        
        try:
            embed = EmbedBuilder.create_incident_embed(incident)
            officer_mention = f"<@&{self.config.officer_role_id}>"
            
            await self.notification_channel.send(
                content=f"{officer_mention} {STYLE.emoji.INCIDENT} {STYLE.texts.INCIDENT_TITLE}",
                embed=embed
            )
            
            self.bot_status.incidents_today += 1
            logger.info(f"Відправлено сповіщення про інцидент #{incident.id} ({incident.guild_member_name})")
            return True
            
        except Exception as e:
            logger.error(f"Помилка відправки в Discord: {e}")
            return False
    
    async def send_error_notification(self, error_message: str) -> bool:
        """Відправляє повідомлення про помилку."""
        if not self.notification_channel:
            return False
        
        try:
            embed = discord.Embed(
                title="❌ Помилка Guild Monitor",
                description=f"```{error_message[:1900]}```",
                color=STYLE.colors.OFFLINE,
                timestamp=datetime.utcnow()
            )
            
            await self.notification_channel.send(content=f"<@&{self.config.officer_role_id}>", embed=embed)
            return True
            
        except Exception as e:
            logger.error(f"Помилка відправки error повідомлення: {e}")
            return False


class MonitorCommands(commands.Cog):
    """Slash команди для моніторингу. Всі відповіді видно тільки тому хто викликав."""
    
    def __init__(self, bot: GuildMonitorBot):
        self.bot = bot
        
    @app_commands.command(name="stats", description="📊 Показати статистику порушень")
    @app_commands.describe(days="Період в днях (за замовчуванням 30)")
    async def stats(self, interaction: discord.Interaction, days: int = 30):
        """Показує статистику порушень."""
        await interaction.response.defer(ephemeral=True)
        
        if not self.bot.monitor:
            await interaction.followup.send("❌ Монітор не ініціалізовано", ephemeral=True)
            return
        
        try:
            from .monitor import IncidentAnalyzer
            analyzer = IncidentAnalyzer(
                self.bot.monitor.incident_repo,
                self.bot.monitor.member_repo
            )
            
            stats = analyzer.get_statistics(days)
            top_offenders = analyzer.get_top_offenders(5)
            
            embed = EmbedBuilder.create_stats_embed(
                total_incidents=stats['total_incidents'],
                unique_offenders=stats['unique_offenders'],
                warn_counts=stats['by_warn_level'],
                top_offenders=top_offenders,
                days=days
            )
            
            await interaction.followup.send(embed=embed, ephemeral=True)
            
        except Exception as e:
            logger.error(f"Помилка команди /stats: {e}")
            await interaction.followup.send(f"❌ Помилка: {e}", ephemeral=True)
    
    @app_commands.command(name="check", description="🔍 Перевірити гравця на кирилицю в M+ ранах")
    @app_commands.describe(
        name="Ім'я персонажа",
        realm="Сервер (наприклад: Terokkar, Outland, Kazzak)",
        region="Регіон (eu/us/kr/tw, за замовчуванням eu)"
    )
    async def check(self, interaction: discord.Interaction, name: str, realm: str, region: str = "eu"):
        """Перевіряє будь-якого гравця на наявність кирилиці в останніх M+ ранах."""
        await interaction.response.defer(ephemeral=True)
        
        if not self.bot.monitor:
            await interaction.followup.send("❌ Монітор не ініціалізовано", ephemeral=True)
            return
        
        try:
            region = region.lower().strip()
            if region not in ['eu', 'us', 'kr', 'tw']:
                await interaction.followup.send(f"❌ Невірний регіон **{region}**. Доступні: `eu`, `us`, `kr`, `tw`", ephemeral=True)
                return
            
            realm = realm.strip()
            name = name.strip()
            
            await interaction.followup.send(
                f"🔍 Перевіряю **{name}** на **{realm}** ({region.upper()})...\n*Це може зайняти до 30 секунд*",
                ephemeral=True
            )
            
            from .raider_io import CyrillicDetector
            
            # Отримуємо рани з вказаним сервером і регіоном
            runs = self.bot.monitor.raider_io.get_character_recent_runs(name, realm, region)
            
            if not runs:
                embed = discord.Embed(
                    title=f"❌ Не знайдено",
                    description=f"Не знайдено M+ ранів для **{name}** на **{realm}** ({region.upper()})\n\n"
                               f"**Можливі причини:**\n• Неправильне ім'я персонажа\n• Неправильний сервер\n• Гравець не робив M+",
                    color=STYLE.colors.OFFLINE
                )
                embed.set_footer(text=STYLE.texts.FOOTER_SIMPLE)
                await interaction.edit_original_response(content=None, embed=embed)
                return
            
            runs_details = []
            cyrillic_count = 0
            
            for run in runs[:10]:
                run_info = {'dungeon': run.dungeon_name, 'level': run.mythic_level, 'has_cyrillic': False, 'cyrillic_players': []}
                
                details = self.bot.monitor.raider_io.get_run_details(run.url)
                if details:
                    _, players = details
                    for player in players:
                        if CyrillicDetector.has_cyrillic(player.name):
                            run_info['has_cyrillic'] = True
                            run_info['cyrillic_players'].append(player.name)
                    if run_info['has_cyrillic']:
                        cyrillic_count += 1
                
                runs_details.append(run_info)
            
            embed = EmbedBuilder.create_test_embed(
                member_name=name,
                realm=f"{realm} ({region.upper()})",
                runs_count=len(runs_details),
                cyrillic_found=cyrillic_count,
                runs_details=runs_details
            )
            
            await interaction.edit_original_response(content=None, embed=embed)
            
        except Exception as e:
            logger.error(f"Помилка команди /check: {e}")
            await interaction.followup.send(f"❌ Помилка: {e}", ephemeral=True)
    
    @app_commands.command(name="recent", description="📋 Показати останні інциденти")
    @app_commands.describe(limit="Кількість інцидентів (за замовчуванням 10)")
    async def recent(self, interaction: discord.Interaction, limit: int = 10):
        """Показує останні інциденти."""
        await interaction.response.defer(ephemeral=True)
        
        if not self.bot.monitor:
            await interaction.followup.send("❌ Монітор не ініціалізовано", ephemeral=True)
            return
        
        try:
            incidents = self.bot.monitor.incident_repo.get_recent_incidents(days=30, limit=min(limit, 25))
            
            if not incidents:
                embed = discord.Embed(
                    title=f"{STYLE.emoji.CHECK} Інцидентів не знайдено",
                    description="За останні 30 днів порушень не було!",
                    color=STYLE.colors.SUCCESS
                )
                await interaction.followup.send(embed=embed, ephemeral=True)
                return
            
            embed = discord.Embed(
                title="📋 Останні інциденти",
                description=f"Показано {len(incidents)} записів",
                color=STYLE.colors.INFO,
                timestamp=datetime.utcnow()
            )
            
            incidents_text = "\n".join([
                f"• **{i.guild_member_name}** — {i.dungeon_name} +{i.dungeon_level} ({i.detected_at.strftime('%d.%m %H:%M')})"
                for i in incidents
            ])
            
            if len(incidents_text) > 4000:
                incidents_text = incidents_text[:4000] + "\n..."
            
            embed.add_field(name="Інциденти", value=incidents_text, inline=False)
            embed.set_footer(text=STYLE.texts.FOOTER_SIMPLE)
            
            await interaction.followup.send(embed=embed, ephemeral=True)
            
        except Exception as e:
            logger.error(f"Помилка команди /recent: {e}")
            await interaction.followup.send(f"❌ Помилка: {e}", ephemeral=True)
    
    @app_commands.command(name="forcecheck", description="🔄 Примусово запустити перевірку")
    @app_commands.checks.has_permissions(administrator=True)
    async def forcecheck(self, interaction: discord.Interaction):
        """Примусово запускає перевірку (тільки для адмінів)."""
        await interaction.response.defer(ephemeral=True)
        
        if not self.bot.monitor:
            await interaction.followup.send("❌ Монітор не ініціалізовано", ephemeral=True)
            return
        
        try:
            await interaction.followup.send("🔄 Запускаю примусову перевірку...\n*Це може зайняти кілька хвилин*", ephemeral=True)
            
            loop = asyncio.get_event_loop()
            from concurrent.futures import ThreadPoolExecutor
            
            with ThreadPoolExecutor() as executor:
                members_checked, incidents_found = await loop.run_in_executor(None, self.bot.monitor.run_single_check)
            
            self.bot.update_after_check(incidents_found)
            
            embed = discord.Embed(
                title=f"{STYLE.emoji.CHECK} Перевірку завершено",
                color=STYLE.colors.SUCCESS if incidents_found == 0 else STYLE.colors.WARNING_2,
                timestamp=datetime.utcnow()
            )
            
            embed.add_field(name=f"{STYLE.emoji.MEMBERS} Перевірено", value=str(members_checked), inline=True)
            embed.add_field(name=f"{STYLE.emoji.INCIDENT} Знайдено", value=str(incidents_found), inline=True)
            embed.set_footer(text=STYLE.texts.FOOTER_SIMPLE)
            
            await interaction.edit_original_response(content=None, embed=embed)
            
        except Exception as e:
            logger.error(f"Помилка команди /forcecheck: {e}")
            await interaction.followup.send(f"❌ Помилка: {e}", ephemeral=True)
    
    @app_commands.command(name="status", description="📡 Статус бота")
    async def status(self, interaction: discord.Interaction):
        """Показує статус бота."""
        embed = EmbedBuilder.create_status_embed(self.bot.bot_status, self.bot.check_interval)
        await interaction.response.send_message(embed=embed, ephemeral=True)
    
    @app_commands.command(name="help", description="❓ Показати довідку по командах")
    async def help_command(self, interaction: discord.Interaction):
        """Показує список команд."""
        embed = discord.Embed(
            title="📚 Команди Guild Monitor",
            description="Список доступних slash команд\n*Відповіді видно тільки вам*",
            color=STYLE.colors.INFO
        )
        
        commands_list = [
            ("`/check <ім'я> <сервер> [регіон]`", "🔍 Перевірити будь-якого гравця на кирилицю"),
            ("`/stats [дні]`", "📊 Статистика порушень за період"),
            ("`/recent [кількість]`", "📋 Останні інциденти"),
            ("`/status`", "📡 Статус бота"),
            ("`/forcecheck`", "🔄 Примусова перевірка (тільки адмін)"),
            ("`/help`", "❓ Ця довідка"),
        ]
        
        for cmd, desc in commands_list:
            embed.add_field(name=cmd, value=desc, inline=False)
        
        embed.add_field(
            name="💡 Приклади /check",
            value="```\n/check Ygwoods Terokkar eu\n/check Thrall Tarren-Mill eu\n/check Arthas Illidan us\n```",
            inline=False
        )
        
        embed.set_footer(text=STYLE.texts.FOOTER_SIMPLE)
        await interaction.response.send_message(embed=embed, ephemeral=True)
