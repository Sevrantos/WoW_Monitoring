from enum import Enum


class DungeonRole(Enum):
    TANK = "tank"
    HEALER = "healer"
    DPS = "dps"
    UNKNOWN = "unknown"


class WarnLevel(Enum):
    FIRST = 1
    SECOND = 2
    THIRD = 3
