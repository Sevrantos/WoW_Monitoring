import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional

from src.models.enums import DungeonRole

CYRILLIC_PATTERN = re.compile(r'[\u0400-\u04FF]')


@dataclass
class PlayerInfo:
    name: str
    realm: str
    region: str
    role: DungeonRole
    character_class: str = ""
    spec: str = ""

    @property
    def has_cyrillic(self) -> bool:
        return bool(CYRILLIC_PATTERN.search(self.name))

    @property
    def profile_url(self) -> str:
        return f"https://raider.io/characters/{self.region}/{self.realm}/{self.name}"


@dataclass
class DungeonRun:
    dungeon_name: str
    mythic_level: int
    completed_at: datetime
    score: float
    url: str
    affixes: List[str] = field(default_factory=list)
    tank: Optional[dict] = None
    healer: Optional[dict] = None
    dps: List[dict] = field(default_factory=list)
