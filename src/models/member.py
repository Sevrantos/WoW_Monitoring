from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class GuildMember:
    """Член гільдії."""
    id: Optional[int] = None
    name: str = ""
    realm: str = ""
    class_name: str = ""
    raider_io_url: str = ""
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
