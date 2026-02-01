from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, List, Dict, Any

from src.models.enums import DungeonRole, WarnLevel


@dataclass
class Incident:
    """Інцидент гри з русаками"""
    id: Optional[int] = None
    guild_member_id: int = 0
    guild_member_name: str = ""
    detected_at: datetime = field(default_factory=datetime.utcnow)
    dungeon_completed_at: Optional[datetime] = None
    dungeon_name: str = ""
    dungeon_level: int = 0
    russian_players: List[Dict[str, Any]] = field(default_factory=list)
    role: DungeonRole = DungeonRole.UNKNOWN
    raider_io_run_url: str = ""
    warn_level: Optional[WarnLevel] = None
    notes: str = ""
    notified: bool = False
