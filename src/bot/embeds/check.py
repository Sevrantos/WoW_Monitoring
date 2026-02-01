from typing import List

import discord

from src.styles import STYLE


def create_check_embed(
    member_name: str,
    realm: str,
    runs_count: int,
    cyrillic_found: int,
    runs_details: List[dict]
) -> discord.Embed:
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
                players = ", ".join(run['cyrillic_players'][:3])
                if len(run['cyrillic_players']) > 3:
                    players += f" +{len(run['cyrillic_players']) - 3}"
                runs_text += f"🔴 **{run['dungeon']}** +{run['level']} — {players}\n"
            else:
                runs_text += f"✅ {run['dungeon']} +{run['level']}\n"

        embed.add_field(name="Останні рани", value=runs_text[:1024] or "Немає даних", inline=False)

    embed.set_footer(text=STYLE.texts.FOOTER_SIMPLE)
    return embed
