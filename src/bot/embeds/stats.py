from datetime import datetime
from typing import List, Tuple

import discord

from src.styles import STYLE


def create_stats_embed(
    total_incidents: int,
    unique_offenders: int,
    warn_counts: dict,
    top_offenders: List[Tuple[str, int]],
    days: int = 30
) -> discord.Embed:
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
