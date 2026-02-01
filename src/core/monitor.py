import re
import logging
import time
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Tuple, Callable, Any

from src.config.settings import AppConfig
from src.database.manager import DatabaseManager
from src.database.repositories.member import GuildMemberRepository
from src.database.repositories.incident import IncidentRepository
from src.database.repositories.checked_run import CheckedRunRepository
from src.api.client import RaiderIOClient
from src.api.detector import CyrillicDetector
from src.models.member import GuildMember
from src.models.incident import Incident
from src.models.enums import WarnLevel

logger = logging.getLogger(__name__)


class GuildMonitor:
    """Головний клас моніторингу гільдії."""

    def __init__(self, config: AppConfig):
        self.config = config
        self.db_manager = DatabaseManager(config.database)
        self.raider_io = RaiderIOClient()

        self.member_repo: Optional[GuildMemberRepository] = None
        self.incident_repo: Optional[IncidentRepository] = None
        self.checked_run_repo: Optional[CheckedRunRepository] = None

        self._last_roster_update = None
        self._incident_callback = None
        self._event_loop = None

    def set_incident_callback(self, callback: Callable, loop: Any) -> None:
        self._incident_callback = callback
        self._event_loop = loop

    def _notify_incident(self, incident: Incident) -> bool:
        if not self._incident_callback or not self._event_loop:
            return False
        try:
            import asyncio
            future = asyncio.run_coroutine_threadsafe(
                self._incident_callback(incident), self._event_loop
            )
            return future.result(timeout=10)
        except Exception as e:
            logger.error(f"Помилка сповіщення: {e}")
            return False

    def initialize(self) -> None:
        self.db_manager.connect()
        self.db_manager.init_database()
        self.member_repo = GuildMemberRepository(self.db_manager)
        self.incident_repo = IncidentRepository(self.db_manager)
        self.checked_run_repo = CheckedRunRepository(self.db_manager)
        logger.info("Monitor ініціалізовано")

    def shutdown(self) -> None:
        self.db_manager.disconnect()
        logger.info("Monitor зупинено")

    def update_guild_roster(self) -> List[GuildMember]:
        members = self.raider_io.get_guild_roster(
            self.config.guild.name,
            self.config.guild.realm,
            self.config.guild.region
        )
        saved = [self.member_repo.create_or_update(m) for m in members]
        self._last_roster_update = datetime.utcnow()
        return saved

    def _clean_name(self, name: str) -> str:
        return re.sub(r'-\d{6,}$', '', name)

    def check_member_runs(self, member: GuildMember) -> List[Incident]:
        incidents = []
        clean_name = self._clean_name(member.name)

        try:
            runs = self.raider_io.get_character_recent_runs(
                clean_name, member.realm, self.config.guild.region
            )
        except Exception:
            return []

        if not runs:
            return []

        cutoff = datetime.now(timezone.utc) - timedelta(days=self.config.check_days_back)

        for run in runs:
            if run.completed_at and run.completed_at < cutoff:
                continue

            if self.checked_run_repo.is_checked(run.url):
                continue

            run_details = self.raider_io.get_run_details(run.url)
            if not run_details:
                continue

            detailed_run, players = run_details
            cyrillic_players = [p for p in players if CyrillicDetector.has_cyrillic(p.name)]

            if cyrillic_players:
                member_role = self.raider_io.get_player_role_in_run(players, clean_name, member.realm)
                warn_count = self.incident_repo.get_warn_count(member.id)
                warn_level = self._get_warn_level(warn_count)

                incident = Incident(
                    guild_member_id=member.id,
                    guild_member_name=member.name,
                    detected_at=datetime.utcnow(),
                    dungeon_completed_at=detailed_run.completed_at,
                    dungeon_name=detailed_run.dungeon_name,
                    dungeon_level=detailed_run.mythic_level,
                    russian_players=[
                        {"name": p.name, "realm": p.realm, "role": p.role.value,
                         "class": p.character_class, "profile_url": p.profile_url}
                        for p in cyrillic_players
                    ],
                    role=member_role,
                    raider_io_run_url=run.url,
                    warn_level=warn_level
                )

                saved = self.incident_repo.create(incident)
                incidents.append(saved)

                if self._notify_incident(saved):
                    self.incident_repo.mark_as_notified(saved.id)

            self.checked_run_repo.mark_as_checked(run.url)

        return incidents

    def _get_warn_level(self, count: int) -> WarnLevel:
        if count >= 2:
            return WarnLevel.THIRD
        elif count == 1:
            return WarnLevel.SECOND
        return WarnLevel.FIRST

    def run_single_check(self) -> Tuple[int, int]:
        logger.info("🔍 Перевірка...")

        if not self._last_roster_update or datetime.utcnow() - self._last_roster_update > timedelta(hours=6):
            self.update_guild_roster()

        members = self.member_repo.get_all()
        total = len(members)
        all_incidents = []
        checked = 0
        step = max(1, total // 10)

        for i, member in enumerate(members):
            try:
                incidents = self.check_member_runs(member)
                all_incidents.extend(incidents)
                checked += 1

                if (i + 1) % step == 0:
                    pct = int((i + 1) / total * 100)
                    logger.info(f"{i + 1}/{total} ({pct}%) | Інцидентів: {len(all_incidents)}")

                time.sleep(0.5)
            except Exception as e:
                logger.error(f"❌ {member.name}: {e}")

        logger.info(f"Завершено: {checked} членів, {len(all_incidents)} інцидентів")
        return checked, len(all_incidents)
