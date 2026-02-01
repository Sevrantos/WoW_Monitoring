import logging
from datetime import datetime
from typing import TYPE_CHECKING

import discord

from src.styles import STYLE

if TYPE_CHECKING:
    from src.bot.client import GuildMonitorBot

logger = logging.getLogger(__name__)


async def recent_command(interaction: discord.Interaction, bot: 'GuildMonitorBot', limit: int = 10):
    await interaction.response.defer(ephemeral=True)

    if not bot.monitor:
        await interaction.followup.send("❌ Монітор не ініціалізовано", ephemeral=True)
        return

    try:
        incidents = bot.monitor.incident_repo.get_recent_incidents(days=30, limit=min(limit, 25))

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

        embed.add_field(name="Інциденти", value=incidents_text[:4000], inline=False)
        embed.set_footer(text=STYLE.texts.FOOTER_SIMPLE)

        await interaction.followup.send(embed=embed, ephemeral=True)

    except Exception as e:
        logger.error(f"/recent помилка: {e}")
        await interaction.followup.send(f"❌ Помилка: {e}", ephemeral=True)
