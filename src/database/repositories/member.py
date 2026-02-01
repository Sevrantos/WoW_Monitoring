from datetime import datetime
from typing import Optional, List

from psycopg2.extras import RealDictCursor

from src.database.manager import DatabaseManager
from src.models.member import GuildMember


class GuildMemberRepository:
    def __init__(self, db: DatabaseManager):
        self.db = db

    def create_or_update(self, member: GuildMember) -> GuildMember:
        query = """
            INSERT INTO guild_members (name, realm, class_name, raider_io_url, updated_at)
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (name, realm) DO UPDATE SET
                class_name = EXCLUDED.class_name,
                raider_io_url = EXCLUDED.raider_io_url,
                updated_at = EXCLUDED.updated_at
            RETURNING id, created_at
        """
        with self.db.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(query, (
                    member.name, member.realm, member.class_name,
                    member.raider_io_url, datetime.utcnow()
                ))
                result = cursor.fetchone()
                conn.commit()

        member.id = result['id']
        member.created_at = result['created_at']
        return member

    def find_by_name_and_realm(self, name: str, realm: str) -> Optional[GuildMember]:
        query = "SELECT * FROM guild_members WHERE name = %s AND realm = %s"
        with self.db.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(query, (name, realm))
                row = cursor.fetchone()

        if not row:
            return None

        return GuildMember(
            id=row['id'], name=row['name'], realm=row['realm'],
            class_name=row['class_name'], raider_io_url=row['raider_io_url'],
            created_at=row['created_at'], updated_at=row['updated_at']
        )

    def get_all(self) -> List[GuildMember]:
        query = "SELECT * FROM guild_members ORDER BY name"
        with self.db.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(query)
                rows = cursor.fetchall()

        return [
            GuildMember(
                id=row['id'], name=row['name'], realm=row['realm'],
                class_name=row['class_name'], raider_io_url=row['raider_io_url'],
                created_at=row['created_at'], updated_at=row['updated_at']
            )
            for row in rows
        ]
