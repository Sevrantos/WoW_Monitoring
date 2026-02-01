from datetime import datetime
from typing import List, Optional, Tuple

from src.api.models import DungeonRun, PlayerInfo
from src.models.enums import DungeonRole
from src.models.member import GuildMember


class RaiderIOParser:
    """Парсер відповідей Raider.IO API."""

    @staticmethod
    def parse_guild_members(data: dict, region: str, realm: str) -> List[GuildMember]:
        if not data or 'members' not in data:
            return []

        return [
            GuildMember(
                name=m['character']['name'],
                realm=m['character']['realm'],
                class_name=m['character'].get('class', ''),
                raider_io_url=f"https://raider.io/characters/{region}/{realm}/{m['character']['name']}"
            )
            for m in data['members']
            if m.get('character')
        ]

    @staticmethod
    def parse_recent_runs(data: dict) -> List[DungeonRun]:
        if not data or 'mythic_plus_recent_runs' not in data:
            return []

        runs = []
        for run_data in data['mythic_plus_recent_runs']:
            try:
                completed_at = run_data.get('completed_at', '')
                runs.append(DungeonRun(
                    dungeon_name=run_data.get('dungeon', ''),
                    mythic_level=run_data.get('mythic_level', 0),
                    completed_at=datetime.fromisoformat(completed_at.replace('Z', '+00:00')) if completed_at else datetime.utcnow(),
                    score=run_data.get('score', 0.0),
                    url=run_data.get('url', ''),
                    affixes=[a.get('name', '') for a in run_data.get('affixes', [])]
                ))
            except (ValueError, KeyError):
                continue
        return runs

    @staticmethod
    def parse_run_details(data: dict, run_url: str) -> Optional[Tuple[DungeonRun, List[PlayerInfo]]]:
        if not data:
            return None

        try:
            completed_at = data.get('completed_at', '')
            run = DungeonRun(
                dungeon_name=data.get('dungeon', {}).get('name', ''),
                mythic_level=data.get('mythic_level', 0),
                completed_at=datetime.fromisoformat(completed_at.replace('Z', '+00:00')) if completed_at else datetime.utcnow(),
                score=data.get('score', 0.0),
                url=run_url,
                affixes=[a.get('name', '') for a in data.get('affixes', [])]
            )
        except (ValueError, KeyError):
            return None

        players = []
        for p in data.get('roster', []):
            char = p.get('character', {})
            role_str = p.get('role', 'dps').lower()
            role = {'tank': DungeonRole.TANK, 'healer': DungeonRole.HEALER, 'dps': DungeonRole.DPS}.get(role_str, DungeonRole.UNKNOWN)

            realm = char.get('realm', {})
            region = char.get('region', {})

            players.append(PlayerInfo(
                name=char.get('name', ''),
                realm=realm.get('name', '') if isinstance(realm, dict) else realm,
                region=region.get('short_name', '') if isinstance(region, dict) else region,
                role=role,
                character_class=char.get('class', {}).get('name', '') if isinstance(char.get('class'), dict) else char.get('class', ''),
                spec=char.get('spec', {}).get('name', '') if isinstance(char.get('spec'), dict) else char.get('spec', '')
            ))

        return run, players
