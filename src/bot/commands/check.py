import logging
from typing import TYPE_CHECKING

import discord

from src.api.detector import CyrillicDetector
from src.styles import STYLE
from src.bot.embeds.check import create_check_embed

if TYPE_CHECKING:
    from src.bot.client import GuildMonitorBot

logger = logging.getLogger(__name__)


async def check_command(
    interaction: discord.Interaction,
    bot: 'GuildMonitorBot',
    name: str,
    realm: str,
    region: str = "eu"
):
    await interaction.response.defer(ephemeral=True)

    if not bot.monitor:
        await interaction.followup.send("❌ Монітор не ініціалізовано", ephemeral=True)
        return

    try:
        region = region.lower().strip()
        if region not in ['eu', 'us', 'kr', 'tw']:
            await interaction.followup.send(f"❌ Невірний регіон **{region}**", ephemeral=True)
            return

        realm = realm.strip()
        name = name.strip()

        await interaction.followup.send(
            f"🔍 Перевіряю **{name}** на **{realm}** ({region.upper()})...",
            ephemeral=True
        )

        runs = bot.monitor.raider_io.get_character_recent_runs(name, realm, region)

        if not runs:
            embed = discord.Embed(
                title="❌ Не знайдено",
                description=f"M+ рани для **{name}** на **{realm}** не знайдено",
                color=STYLE.colors.OFFLINE
            )
            await interaction.edit_original_response(content=None, embed=embed)
            return

        runs_details = []
        cyrillic_count = 0

        for run in runs[:10]:
            run_info = {'dungeon': run.dungeon_name, 'level': run.mythic_level, 'has_cyrillic': False, 'cyrillic_players': []}

            details = bot.monitor.raider_io.get_run_details(run.url)
            if details:
                _, players = details
                for player in players:
                    if CyrillicDetector.has_cyrillic(player.name):
                        run_info['has_cyrillic'] = True
                        run_info['cyrillic_players'].append(player.name)
                if run_info['has_cyrillic']:
                    cyrillic_count += 1

            runs_details.append(run_info)

        embed = create_check_embed(
            member_name=name,
            realm=f"{realm} ({region.upper()})",
            runs_count=len(runs_details),
            cyrillic_found=cyrillic_count,
            runs_details=runs_details
        )
        await interaction.edit_original_response(content=None, embed=embed)

    except Exception as e:
        logger.error(f"/check помилка: {e}")
        await interaction.followup.send(f"❌ Помилка: {e}", ephemeral=True)
