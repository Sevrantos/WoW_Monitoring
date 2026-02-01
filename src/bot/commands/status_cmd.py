from typing import TYPE_CHECKING

import discord

from src.bot.embeds.status import create_status_embed

if TYPE_CHECKING:
    from src.bot.client import GuildMonitorBot


async def status_command(interaction: discord.Interaction, bot: 'GuildMonitorBot'):
    embed = create_status_embed(bot.bot_status, bot.check_interval)
    await interaction.response.send_message(embed=embed, ephemeral=True)
