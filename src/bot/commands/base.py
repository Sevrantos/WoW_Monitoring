from typing import TYPE_CHECKING

import discord
from discord import app_commands
from discord.ext import commands

from src.bot.commands.stats import stats_command
from src.bot.commands.check import check_command
from src.bot.commands.recent import recent_command
from src.bot.commands.forcecheck import forcecheck_command
from src.bot.commands.status_cmd import status_command
from src.bot.commands.help import help_command

if TYPE_CHECKING:
    from src.bot.client import GuildMonitorBot


class MonitorCommands(commands.Cog):
    """Slash команди моніторингу."""

    def __init__(self, bot: 'GuildMonitorBot'):
        self.bot = bot

    @app_commands.command(name="stats", description="📊 Статистика порушень")
    @app_commands.describe(days="Період в днях")
    async def stats(self, interaction: discord.Interaction, days: int = 30):
        await stats_command(interaction, self.bot, days)

    @app_commands.command(name="check", description="🔍 Перевірити гравця")
    @app_commands.describe(name="Ім'я", realm="Сервер", region="Регіон (eu/us/kr/tw)")
    async def check(self, interaction: discord.Interaction, name: str, realm: str, region: str = "eu"):
        await check_command(interaction, self.bot, name, realm, region)

    @app_commands.command(name="recent", description="📋 Останні інциденти")
    @app_commands.describe(limit="Кількість")
    async def recent(self, interaction: discord.Interaction, limit: int = 10):
        await recent_command(interaction, self.bot, limit)

    @app_commands.command(name="forcecheck", description="🔄 Примусова перевірка")
    @app_commands.checks.has_permissions(administrator=True)
    async def forcecheck(self, interaction: discord.Interaction):
        await forcecheck_command(interaction, self.bot)

    @app_commands.command(name="status", description="📡 Статус бота")
    async def status(self, interaction: discord.Interaction):
        await status_command(interaction, self.bot)

    @app_commands.command(name="help", description="❓ Довідка")
    async def help_cmd(self, interaction: discord.Interaction):
        await help_command(interaction)
