"""
Модуль для роботи з базою даних PostgreSQL.
Реалізує патерн Repository для управління даними.
"""

import json
import logging
from datetime import datetime
from typing import Optional, List
from contextlib import contextmanager

import psycopg2
from psycopg2.extras import RealDictCursor, Json
from psycopg2 import pool

from .config import DatabaseConfig
from .models import (
    GuildMember, 
    Incident, 
    DungeonRole, 
    WarnLevel,
    CREATE_TABLES_SQL,
    GET_WARN_COUNT_SQL
)


logger = logging.getLogger(__name__)


class DatabaseManager:
    """
    Менеджер підключень до бази даних.
    Використовує пул з'єднань для оптимальної продуктивності.
    """
    
    def __init__(self, config: DatabaseConfig, min_connections: int = 1, max_connections: int = 10):
        """
        Ініціалізує менеджер бази даних.
        
        Args:
            config: Конфігурація бази даних
            min_connections: Мінімальна кількість з'єднань у пулі
            max_connections: Максимальна кількість з'єднань у пулі
        """
        self.config = config
        self._pool: Optional[pool.ThreadedConnectionPool] = None
        self.min_connections = min_connections
        self.max_connections = max_connections
        
    def connect(self) -> None:
        """Створює пул з'єднань до бази даних."""
        try:
            self._pool = pool.ThreadedConnectionPool(
                self.min_connections,
                self.max_connections,
                host=self.config.host,
                port=self.config.port,
                database=self.config.database,
                user=self.config.user,
                password=self.config.password
            )
            logger.info(f"Підключено до бази даних: {self.config.host}:{self.config.port}/{self.config.database}")
        except psycopg2.Error as e:
            logger.error(f"Помилка підключення до бази даних: {e}")
            raise
            
    def disconnect(self) -> None:
        """Закриває всі з'єднання в пулі."""
        if self._pool:
            self._pool.closeall()
            logger.info("Всі з'єднання до бази даних закрито")
            
    @contextmanager
    def get_connection(self):
        """
        Контекстний менеджер для отримання з'єднання з пулу.
        Автоматично повертає з'єднання в пул після використання.
        
        Yields:
            psycopg2.connection: З'єднання до бази даних
        """
        conn = None
        try:
            conn = self._pool.getconn()
            yield conn
        finally:
            if conn:
                self._pool.putconn(conn)
                
    def init_database(self) -> None:
        """Створює необхідні таблиці в базі даних."""
        with self.get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(CREATE_TABLES_SQL)
                conn.commit()
        logger.info("Таблиці бази даних створено/оновлено")


class GuildMemberRepository:
    """
    Репозиторій для роботи з членами гільдії.
    Реалізує CRUD операції для таблиці guild_members.
    """
    
    def __init__(self, db_manager: DatabaseManager):
        """
        Args:
            db_manager: Менеджер бази даних
        """
        self.db = db_manager
        
    def create_or_update(self, member: GuildMember) -> GuildMember:
        """
        Створює нового члена гільдії або оновлює існуючого.
        
        Args:
            member: Об'єкт члена гільдії
            
        Returns:
            GuildMember: Збережений об'єкт з ID
        """
        query = """
            INSERT INTO guild_members (name, realm, class_name, raider_io_url, updated_at)
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (name, realm) 
            DO UPDATE SET 
                class_name = EXCLUDED.class_name,
                raider_io_url = EXCLUDED.raider_io_url,
                updated_at = EXCLUDED.updated_at
            RETURNING id, created_at
        """
        
        with self.db.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(query, (
                    member.name,
                    member.realm,
                    member.class_name,
                    member.raider_io_url,
                    datetime.utcnow()
                ))
                result = cursor.fetchone()
                conn.commit()
                
        member.id = result['id']
        member.created_at = result['created_at']
        return member
    
    def find_by_name_and_realm(self, name: str, realm: str) -> Optional[GuildMember]:
        """
        Знаходить члена гільдії за ім'ям та сервером.
        
        Args:
            name: Ім'я персонажа
            realm: Назва сервера
            
        Returns:
            Optional[GuildMember]: Знайдений член або None
        """
        query = "SELECT * FROM guild_members WHERE name = %s AND realm = %s"
        
        with self.db.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(query, (name, realm))
                row = cursor.fetchone()
                
        if not row:
            return None
            
        return GuildMember(
            id=row['id'],
            name=row['name'],
            realm=row['realm'],
            class_name=row['class_name'],
            raider_io_url=row['raider_io_url'],
            created_at=row['created_at'],
            updated_at=row['updated_at']
        )
    
    def get_all(self) -> List[GuildMember]:
        """
        Отримує всіх членів гільдії.
        
        Returns:
            List[GuildMember]: Список всіх членів
        """
        query = "SELECT * FROM guild_members ORDER BY name"
        
        with self.db.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(query)
                rows = cursor.fetchall()
                
        # Використовуємо list comprehension для створення списку об'єктів
        return [
            GuildMember(
                id=row['id'],
                name=row['name'],
                realm=row['realm'],
                class_name=row['class_name'],
                raider_io_url=row['raider_io_url'],
                created_at=row['created_at'],
                updated_at=row['updated_at']
            )
            for row in rows
        ]


class IncidentRepository:
    """
    Репозиторій для роботи з інцидентами.
    Зберігає та отримує записи про порушення.
    """
    
    def __init__(self, db_manager: DatabaseManager):
        """
        Args:
            db_manager: Менеджер бази даних
        """
        self.db = db_manager
        
    def create(self, incident: Incident) -> Incident:
        """
        Створює новий запис про інцидент.
        
        Args:
            incident: Об'єкт інциденту
            
        Returns:
            Incident: Збережений об'єкт з ID
        """
        query = """
            INSERT INTO incidents (
                guild_member_id, guild_member_name, detected_at, dungeon_completed_at,
                dungeon_name, dungeon_level, russian_players, role,
                raider_io_run_url, warn_level, notes, notified
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id
        """
        
        with self.db.get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(query, (
                    incident.guild_member_id,
                    incident.guild_member_name,
                    incident.detected_at,
                    incident.dungeon_completed_at,
                    incident.dungeon_name,
                    incident.dungeon_level,
                    Json(incident.russian_players),
                    incident.role.value,
                    incident.raider_io_run_url,
                    incident.warn_level.value if incident.warn_level else None,
                    incident.notes,
                    incident.notified
                ))
                incident.id = cursor.fetchone()[0]
                conn.commit()
                
        logger.info(f"Створено інцидент #{incident.id} для {incident.guild_member_name}")
        return incident
    
    def mark_as_notified(self, incident_id: int) -> None:
        """
        Позначає інцидент як такий, про який відправлено повідомлення.
        
        Args:
            incident_id: ID інциденту
        """
        query = "UPDATE incidents SET notified = TRUE WHERE id = %s"
        
        with self.db.get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(query, (incident_id,))
                conn.commit()
                
    def get_warn_count(self, member_id: int) -> int:
        """
        Отримує кількість попереджень для гравця.
        
        Args:
            member_id: ID члена гільдії
            
        Returns:
            int: Кількість попереджень
        """
        with self.db.get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(GET_WARN_COUNT_SQL, (member_id,))
                result = cursor.fetchone()
                return result[0] if result else 0
            
    def get_recent_incidents(self, days: int = 30, limit: int = 100) -> List[Incident]:
        """
        Отримує останні інциденти.
        
        Args:
            days: За скільки днів отримати
            limit: Максимальна кількість записів
            
        Returns:
            List[Incident]: Список інцидентів
        """
        query = """
            SELECT * FROM incidents
            WHERE detected_at >= NOW() - INTERVAL '%s days'
            ORDER BY detected_at DESC
            LIMIT %s
        """
        
        with self.db.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(query, (days, limit))
                rows = cursor.fetchall()
                
        # List comprehension для перетворення рядків у об'єкти
        return [
            Incident(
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
            for row in rows
        ]
    
    def get_member_incidents(self, member_id: int) -> List[Incident]:
        """
        Отримує всі інциденти конкретного члена гільдії.
        
        Args:
            member_id: ID члена гільдії
            
        Returns:
            List[Incident]: Список інцидентів гравця
        """
        query = """
            SELECT * FROM incidents
            WHERE guild_member_id = %s
            ORDER BY detected_at DESC
        """
        
        with self.db.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(query, (member_id,))
                rows = cursor.fetchall()
                
        return [
            Incident(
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
            for row in rows
        ]


class CheckedRunRepository:
    """
    Репозиторій для відстеження вже перевірених ранів.
    Запобігає дублюванню повідомлень.
    """
    
    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager
        
    def is_checked(self, run_url: str) -> bool:
        """
        Перевіряє, чи ран вже був оброблений.
        
        Args:
            run_url: URL рану на Raider.IO
            
        Returns:
            bool: True якщо вже оброблений
        """
        query = "SELECT 1 FROM checked_runs WHERE run_url = %s"
        
        with self.db.get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(query, (run_url,))
                return cursor.fetchone() is not None
            
    def mark_as_checked(self, run_url: str) -> None:
        """
        Позначає ран як оброблений.
        
        Args:
            run_url: URL рану на Raider.IO
        """
        query = """
            INSERT INTO checked_runs (run_url)
            VALUES (%s)
            ON CONFLICT (run_url) DO NOTHING
        """
        
        with self.db.get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(query, (run_url,))
                conn.commit()
