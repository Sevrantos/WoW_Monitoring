import logging
from typing import TYPE_CHECKING

import discord
from discord import app_commands

from src.core.analyzer import IncidentAnalyzer
from src.bot.embeds.stats import create_stats_embed

if TYPE_CHECKING:
    from src.bot.client import GuildMonitorBot

logger = logging.getLogger(__name__)


async def stats_command(interaction: discord.Interaction, bot: 'GuildMonitorBot', days: int = 30):
    await interaction.response.defer(ephemeral=True)

    if not bot.monitor:
        await interaction.followup.send("❌ Монітор не ініціалізовано", ephemeral=True)
        return

    try:
        analyzer = IncidentAnalyzer(bot.monitor.incident_repo, bot.monitor.member_repo)
        stats = analyzer.get_statistics(days)
        top_offenders = analyzer.get_top_offenders(5)

        embed = create_stats_embed(
            total_incidents=stats['total_incidents'],
            unique_offenders=stats['unique_offenders'],
            warn_counts=stats['by_warn_level'],
            top_offenders=top_offenders,
            days=days
        )
        await interaction.followup.send(embed=embed, ephemeral=True)

    except Exception as e:
        logger.error(f"/stats помилка: {e}")
        await interaction.followup.send(f"❌ Помилка: {e}", ephemeral=True)
