import discord

from src.models.incident import Incident
from src.models.enums import DungeonRole
from src.styles import STYLE
from src.bot.embeds.builder import EmbedUtils


def create_incident_embed(incident: Incident) -> discord.Embed:
    color = EmbedUtils.get_warn_color(incident.warn_level)
    warn_emoji = EmbedUtils.get_warn_emoji(incident.warn_level)
    role_emoji = EmbedUtils.get_role_emoji(incident.role)

    embed = discord.Embed(
        title=f"{warn_emoji} {STYLE.texts.INCIDENT_TITLE}",
        #description=STYLE.texts.INCIDENT_DESCRIPTION.format(member_name=incident.guild_member_name),
        description=f"```ansi\n\x1b[0;37mЧлен гільдії \x1b[0;31m{incident.guild_member_name}\x1b[0;37m грав з русаками.\n```",
        color=color,
        url=incident.raider_io_run_url if incident.raider_io_run_url else None
    )

    embed.add_field(name=f"{STYLE.emoji.PLAYER} {STYLE.texts.FIELD_OFFENDER}", value=f"**{incident.guild_member_name}**", inline=True)
    embed.add_field(name=f"{role_emoji} {STYLE.texts.FIELD_ROLE}", value=incident.role.value.upper(), inline=True)
    embed.add_field(name=f"{STYLE.emoji.WARNING} {STYLE.texts.FIELD_WARNING}", value=f"#{incident.warn_level.value}" if incident.warn_level else "—", inline=True)

    embed.add_field(name=f"{STYLE.emoji.DUNGEON} {STYLE.texts.FIELD_DUNGEON}", value=f"**{incident.dungeon_name}** +{incident.dungeon_level}", inline=True)
    time_str = incident.dungeon_completed_at.strftime("%d.%m.%Y %H:%M") if incident.dungeon_completed_at else "Невідомо"
    embed.add_field(name=f"{STYLE.emoji.TIME} {STYLE.texts.FIELD_TIME}", value=time_str, inline=True)
    link_str = f"[Raider.IO]({incident.raider_io_run_url})" if incident.raider_io_run_url else "—"
    embed.add_field(name=f"{STYLE.emoji.LINK} {STYLE.texts.FIELD_LINK}", value=link_str, inline=True)

    if isinstance(incident.russian_players, list) and incident.russian_players:
        players_text = "\n".join([
            f"• **{p.get('name', '???')}** ({p.get('realm', '???')}) — {EmbedUtils.get_role_emoji(DungeonRole(p.get('role', 'dps')))} {p.get('role', 'dps').upper()}"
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
