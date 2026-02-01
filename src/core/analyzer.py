from typing import List, Tuple

from src.database.repositories.incident import IncidentRepository
from src.database.repositories.member import GuildMemberRepository
from src.models.enums import DungeonRole, WarnLevel


class IncidentAnalyzer:
    """Аналіз інцидентів та статистика."""

    def __init__(self, incident_repo: IncidentRepository, member_repo: GuildMemberRepository):
        self.incident_repo = incident_repo
        self.member_repo = member_repo

    def get_top_offenders(self, limit: int = 10) -> List[Tuple[str, int]]:
        members = self.member_repo.get_all()
        stats = [
            (m.name, len(self.incident_repo.get_member_incidents(m.id)))
            for m in members
        ]
        stats = [(name, count) for name, count in stats if count > 0]
        stats.sort(key=lambda x: x[1], reverse=True)
        return stats[:limit]

    def get_statistics(self, days: int = 30) -> dict:
        incidents = self.incident_repo.get_recent_incidents(days=days)

        if not incidents:
            return {
                "total_incidents": 0,
                "unique_offenders": 0,
                "by_warn_level": {},
                "by_role": {},
                "by_dungeon": {}
            }

        return {
            "total_incidents": len(incidents),
            "unique_offenders": len(set(i.guild_member_name for i in incidents)),
            "by_warn_level": {
                level.name: len([i for i in incidents if i.warn_level == level])
                for level in WarnLevel
            },
            "by_role": {
                role.value: len([i for i in incidents if i.role == role])
                for role in DungeonRole
            },
            "by_dungeon": {
                dungeon: len([i for i in incidents if i.dungeon_name == dungeon])
                for dungeon in set(i.dungeon_name for i in incidents)
            }
        }
