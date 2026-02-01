from datetime import datetime
from typing import Optional

from src.models.enums import DungeonRole, WarnLevel
from src.styles import STYLE


class EmbedUtils:
    """Утилітні методи для embeds."""

    @staticmethod
    def get_role_emoji(role: DungeonRole) -> str:
        return {
            DungeonRole.TANK: STYLE.emoji.TANK,
            DungeonRole.HEALER: STYLE.emoji.HEALER,
            DungeonRole.DPS: STYLE.emoji.DPS,
            DungeonRole.UNKNOWN: STYLE.emoji.UNKNOWN
        }.get(role, STYLE.emoji.UNKNOWN)

    @staticmethod
    def get_warn_color(warn_level: Optional[WarnLevel]) -> int:
        if warn_level == WarnLevel.FIRST:
            return STYLE.colors.WARNING_1
        elif warn_level == WarnLevel.SECOND:
            return STYLE.colors.WARNING_2
        elif warn_level == WarnLevel.THIRD:
            return STYLE.colors.WARNING_3
        return STYLE.colors.INFO

    @staticmethod
    def get_warn_emoji(warn_level: Optional[WarnLevel]) -> str:
        if warn_level == WarnLevel.FIRST:
            return STYLE.emoji.WARNING_1
        elif warn_level == WarnLevel.SECOND:
            return STYLE.emoji.WARNING_2
        elif warn_level == WarnLevel.THIRD:
            return STYLE.emoji.WARNING_3
        return STYLE.emoji.WARNING

    @staticmethod
    def format_time_ago(dt: Optional[datetime]) -> str:
        if not dt:
            return STYLE.texts.TIME_WAITING

        minutes = int((datetime.utcnow() - dt).total_seconds() / 60)

        if minutes == 0:
            return STYLE.texts.TIME_JUST_NOW
        elif minutes < 60:
            return STYLE.texts.TIME_MINUTES_AGO.format(minutes=minutes)
        else:
            return STYLE.texts.TIME_HOURS_AGO.format(hours=minutes // 60)

    @staticmethod
    def format_time_remaining(seconds: int) -> str:
        if seconds <= 0:
            return STYLE.texts.TIME_NONE

        mins, secs = divmod(seconds, 60)
        if mins > 0:
            return STYLE.texts.TIME_IN_MINUTES.format(minutes=mins, seconds=secs)
        return STYLE.texts.TIME_IN_SECONDS.format(seconds=secs)
