from datetime import datetime
from typing import TYPE_CHECKING

import discord

from src.styles import STYLE
from src.bot.embeds.builder import EmbedUtils

if TYPE_CHECKING:
    from src.bot.status import BotStatus


def create_status_embed(status: 'BotStatus', next_check_seconds: int = 0) -> discord.Embed:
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
        description=f"```py\n{STYLE.texts.STATUS_DESCRIPTION}\n```",
        color=color
    )

    if STYLE.images.THUMBNAIL:
        embed.set_thumbnail(url=STYLE.images.THUMBNAIL)

    if STYLE.images.BANNER:
        embed.set_image(url=STYLE.images.BANNER)

    embed.add_field(name=STYLE.texts.FIELD_STATUS, value=f"{status_emoji} {status_text}", inline=True)
    embed.add_field(name=STYLE.texts.FIELD_MEMBERS, value=f"**{status.members_count}**", inline=True)
    embed.add_field(name=STYLE.texts.FIELD_INCIDENTS_TODAY, value=f"**{status.incidents_today}**", inline=True)

    embed.add_field(name=STYLE.texts.FIELD_LAST_CHECK, value=EmbedUtils.format_time_ago(status.last_check), inline=True)
    next_text = EmbedUtils.format_time_remaining(next_check_seconds) if status.is_active and next_check_seconds > 0 else STYLE.texts.TIME_NONE
    embed.add_field(name=STYLE.texts.FIELD_NEXT_CHECK, value=next_text, inline=True)
    embed.add_field(name=STYLE.texts.FIELD_TOTAL_CHECKS, value=f"**{status.checks_completed}**", inline=True)

    embed.set_footer(
        text=STYLE.texts.FOOTER_TEXT.format(timestamp=datetime.utcnow().strftime("%d-%m-%Y %H:%M:%S")),
        icon_url=STYLE.images.FOOTER_ICON
    )

    return embed
