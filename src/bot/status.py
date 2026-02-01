import logging
from datetime import datetime
from typing import Optional

from src.models.incident import Incident

logger = logging.getLogger(__name__)


class BotStatus:
    """Статус бота та статистика."""

    def __init__(self):
        self.is_active: bool = False
        self.last_check: Optional[datetime] = None
        self.members_count: int = 0
        self.incidents_today: int = 0
        self.total_incidents: int = 0
        self.last_incident: Optional[Incident] = None
        self.guild_name: str = ""
        self.started_at: Optional[datetime] = None
        self.checks_completed: int = 0

    def set_active(self, guild_name: str, members_count: int) -> None:
        self.is_active = True
        self.guild_name = guild_name
        self.members_count = members_count
        self.started_at = datetime.utcnow()

    def set_inactive(self) -> None:
        self.is_active = False

    def update_check(self, incidents_found: int = 0) -> None:
        self.last_check = datetime.utcnow()
        self.checks_completed += 1
        self.incidents_today += incidents_found
        self.total_incidents += incidents_found

    def reset_daily_stats(self) -> None:
        self.incidents_today = 0
        logger.info("🔄 Денну статистику скинуто")
