import logging
import asyncio
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
from typing import TYPE_CHECKING

import discord

from src.styles import STYLE

if TYPE_CHECKING:
    from src.bot.client import GuildMonitorBot

logger = logging.getLogger(__name__)


async def forcecheck_command(interaction: discord.Interaction, bot: 'GuildMonitorBot'):
    await interaction.response.defer(ephemeral=True)

    if not bot.monitor:
        await interaction.followup.send("❌ Монітор не ініціалізовано", ephemeral=True)
        return

    try:
        await interaction.followup.send("🔄 Запускаю перевірку...", ephemeral=True)

        loop = asyncio.get_event_loop()
        with ThreadPoolExecutor() as executor:
            members_checked, incidents_found = await loop.run_in_executor(
                None, bot.monitor.run_single_check
            )

        bot.update_after_check(incidents_found)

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
        logger.error(f"/forcecheck помилка: {e}")
        await interaction.followup.send(f"❌ Помилка: {e}", ephemeral=True)
