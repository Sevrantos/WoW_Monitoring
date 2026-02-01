import logging
from typing import List

from psycopg2.extras import RealDictCursor, Json

from src.database.manager import DatabaseManager
from src.database.schema import GET_WARN_COUNT_SQL
from src.models.incident import Incident
from src.models.enums import DungeonRole, WarnLevel

logger = logging.getLogger(__name__)


class IncidentRepository:
    def __init__(self, db: DatabaseManager):
        self.db = db

    def create(self, incident: Incident) -> Incident:
        query = """
            INSERT INTO incidents (
                guild_member_id, guild_member_name, detected_at, dungeon_completed_at,
                dungeon_name, dungeon_level, russian_players, role,
                raider_io_run_url, warn_level, notes, notified
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id
        """
        with self.db.get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(query, (
                    incident.guild_member_id, incident.guild_member_name,
                    incident.detected_at, incident.dungeon_completed_at,
                    incident.dungeon_name, incident.dungeon_level,
                    Json(incident.russian_players), incident.role.value,
                    incident.raider_io_run_url,
                    incident.warn_level.value if incident.warn_level else None,
                    incident.notes, incident.notified
                ))
                incident.id = cursor.fetchone()[0]
                conn.commit()

        logger.info(f"🚨 Інцидент #{incident.id}: {incident.guild_member_name}")
        return incident

    def mark_as_notified(self, incident_id: int) -> None:
        query = "UPDATE incidents SET notified = TRUE WHERE id = %s"
        with self.db.get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(query, (incident_id,))
                conn.commit()

    def get_warn_count(self, member_id: int) -> int:
        with self.db.get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(GET_WARN_COUNT_SQL, (member_id,))
                result = cursor.fetchone()
                return result[0] if result else 0

    def get_recent_incidents(self, days: int = 30, limit: int = 100) -> List[Incident]:
        query = """
            SELECT * FROM incidents
            WHERE detected_at >= NOW() - INTERVAL '%s days'
            ORDER BY detected_at DESC LIMIT %s
        """
        with self.db.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(query, (days, limit))
                rows = cursor.fetchall()

        return [self._row_to_incident(row) for row in rows]

    def get_member_incidents(self, member_id: int) -> List[Incident]:
        query = "SELECT * FROM incidents WHERE guild_member_id = %s ORDER BY detected_at DESC"
        with self.db.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(query, (member_id,))
                rows = cursor.fetchall()

        return [self._row_to_incident(row) for row in rows]

    def _row_to_incident(self, row: dict) -> Incident:
        return Incident(
            id=row['id'],
            guild_member_id=row['guild_member_id'],
            guild_member_name=row['guild_member_name'],
            detected_at=row['detected_at'],
            dungeon_completed_at=row['dungeon_completed_at'],
            dungeon_name=row['dungeon_name'],
            dungeon_level=row['dungeon_level'],
            russian_players=row['russian_players'],
            role=DungeonRole(row['role']),
            raider_io_run_url=row['raider_io_run_url'],
            warn_level=WarnLevel(row['warn_level']) if row['warn_level'] else None,
            notes=row['notes'],
            notified=row['notified']
        )
