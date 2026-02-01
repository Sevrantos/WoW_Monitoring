"""
Модуль моделей бази даних.
Визначає схему таблиць та ORM моделі для PostgreSQL.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, List
from enum import Enum


class DungeonRole(Enum):
    """Ролі в данжі M+."""
    TANK = "tank"
    HEALER = "healer"
    DPS = "dps"
    UNKNOWN = "unknown"


class WarnLevel(Enum):
    """Рівні попереджень для гравців."""
    FIRST = 1  # Перше попередження
    SECOND = 2  # Друге попередження
    THIRD = 3  # Третє попередження (може бути кіком з гільдії)


@dataclass
class GuildMember:
    """
    Модель члена гільдії.
    Зберігає базову інформацію про гравця.
    """
    id: Optional[int] = None
    name: str = ""  # Ім'я персонажа
    realm: str = ""  # Сервер
    class_name: str = ""  # Клас персонажа
    raider_io_url: str = ""  # Посилання на профіль Raider.IO
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class Incident:
    """
    Модель інциденту (гра з руснею).
    Зберігає детальну інформацію про порушення.
    """
    id: Optional[int] = None
    guild_member_id: int = 0  # FK до GuildMember
    guild_member_name: str = ""  # Ім'я члена гільдії для зручності
    detected_at: datetime = field(default_factory=datetime.utcnow)  # Час виявлення
    dungeon_completed_at: Optional[datetime] = None  # Час завершення данжу
    dungeon_name: str = ""  # Назва данжу
    dungeon_level: int = 0  # Рівень ключа M+
    russian_players: str = ""  # JSON список гравців з кирилицею
    role: DungeonRole = DungeonRole.UNKNOWN  # Роль члена гільдії в данжі
    raider_io_run_url: str = ""  # Посилання на ран в Raider.IO
    warn_level: Optional[WarnLevel] = None  # Рівень попередження
    notes: str = ""  # Додаткові нотатки
    notified: bool = False  # Чи було відправлено повідомлення в Discord


@dataclass
class DungeonRun:
    """
    Модель прогону данжу з Raider.IO.
    Використовується для парсингу відповіді API.
    """
    dungeon_name: str
    mythic_level: int
    completed_at: datetime
    score: float
    url: str
    affixes: List[str] = field(default_factory=list)
    
    # Інформація про групу
    tank: Optional[dict] = None
    healer: Optional[dict] = None
    dps: List[dict] = field(default_factory=list)


# SQL для створення таблиць
CREATE_TABLES_SQL = """
-- Таблиця членів гільдії
CREATE TABLE IF NOT EXISTS guild_members (
    id SERIAL PRIMARY KEY,
    name VARCHAR(50) NOT NULL,
    realm VARCHAR(100) NOT NULL,
    class_name VARCHAR(50),
    raider_io_url VARCHAR(500),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(name, realm)
);

-- Індекс для швидкого пошуку за ім'ям
CREATE INDEX IF NOT EXISTS idx_guild_members_name ON guild_members(name);

-- Таблиця інцидентів (порушень)
CREATE TABLE IF NOT EXISTS incidents (
    id SERIAL PRIMARY KEY,
    guild_member_id INTEGER REFERENCES guild_members(id) ON DELETE CASCADE,
    guild_member_name VARCHAR(50) NOT NULL,
    detected_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    dungeon_completed_at TIMESTAMP WITH TIME ZONE,
    dungeon_name VARCHAR(100) NOT NULL,
    dungeon_level INTEGER NOT NULL,
    russian_players JSONB NOT NULL DEFAULT '[]',
    role VARCHAR(20) NOT NULL DEFAULT 'unknown',
    raider_io_run_url VARCHAR(500),
    warn_level INTEGER,
    notes TEXT,
    notified BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Індекси для швидкого пошуку
CREATE INDEX IF NOT EXISTS idx_incidents_member ON incidents(guild_member_id);
CREATE INDEX IF NOT EXISTS idx_incidents_detected ON incidents(detected_at);
CREATE INDEX IF NOT EXISTS idx_incidents_notified ON incidents(notified);

-- Таблиця для відстеження вже перевірених ранів (щоб не дублювати)
CREATE TABLE IF NOT EXISTS checked_runs (
    id SERIAL PRIMARY KEY,
    run_url VARCHAR(500) UNIQUE NOT NULL,
    checked_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Індекс для швидкої перевірки чи ран вже оброблений
CREATE INDEX IF NOT EXISTS idx_checked_runs_url ON checked_runs(run_url);
"""

# SQL для отримання статистики попереджень гравця
GET_WARN_COUNT_SQL = """
SELECT COUNT(*) as warn_count
FROM incidents
WHERE guild_member_id = %s
AND warn_level IS NOT NULL
"""

# SQL для отримання останніх інцидентів
GET_RECENT_INCIDENTS_SQL = """
SELECT 
    i.*,
    gm.name as member_name,
    gm.realm as member_realm,
    gm.class_name
FROM incidents i
JOIN guild_members gm ON i.guild_member_id = gm.id
WHERE i.detected_at >= NOW() - INTERVAL '%s days'
ORDER BY i.detected_at DESC
LIMIT %s
"""
