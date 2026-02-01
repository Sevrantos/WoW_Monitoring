from dataclasses import dataclass
from typing import Optional


@dataclass
class DiscordConfig:
    bot_token: str
    channel_id: int
    officer_role_id: int
    guild_id: Optional[int] = None
