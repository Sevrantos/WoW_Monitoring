import re
import logging
from typing import Dict, Optional, List, Tuple

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from src.api.models import DungeonRun, PlayerInfo
from src.api.parser import RaiderIOParser
from src.models.member import GuildMember
from src.models.enums import DungeonRole

logger = logging.getLogger(__name__)


class RaiderIOClient:
    """Клієнт Raider.IO API."""

    BASE_URL = "https://raider.io/api/v1"

    def __init__(self, timeout: int = 30, max_retries: int = 3):
        self.timeout = timeout
        self.session = self._create_session(max_retries)

    def _create_session(self, max_retries: int) -> requests.Session:
        session = requests.Session()
        retry = Retry(
            total=max_retries,
            backoff_factor=0.5,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET"]
        )
        adapter = HTTPAdapter(max_retries=retry)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        session.headers.update({'User-Agent': 'WoW-Guild-Monitor/1.0'})
        return session

    def _request(self, endpoint: str, params: Dict = None, silent: bool = False) -> Optional[Dict]:
        url = f"{self.BASE_URL}/{endpoint}"
        try:
            response = self.session.get(url, params=params, timeout=self.timeout)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as e:
            if response.status_code not in (400, 404) or not silent:
                logger.error(f"API помилка {url}: {e}")
            return None
        except requests.exceptions.RequestException as e:
            if not silent:
                logger.error(f"Request помилка {url}: {e}")
            return None

    def get_guild_roster(self, guild_name: str, realm: str, region: str) -> List[GuildMember]:
        data = self._request('guilds/profile', {
            'region': region, 'realm': realm, 'name': guild_name, 'fields': 'members'
        })
        members = RaiderIOParser.parse_guild_members(data, region, realm)
        logger.info(f"👥 Ростер: {len(members)} членів")
        return members

    def get_character_recent_runs(self, name: str, realm: str, region: str) -> List[DungeonRun]:
        data = self._request('characters/profile', {
            'region': region, 'realm': realm, 'name': name, 'fields': 'mythic_plus_recent_runs'
        }, silent=True)
        return RaiderIOParser.parse_recent_runs(data)

    def get_run_details(self, run_url: str) -> Optional[Tuple[DungeonRun, List[PlayerInfo]]]:
        match = re.search(r'/mythic-plus-runs/([\w-]+)/(\d+)', run_url)
        if not match:
            return None

        data = self._request('mythic-plus/run-details', {
            'season': match.group(1), 'id': match.group(2)
        })
        return RaiderIOParser.parse_run_details(data, run_url)

    def find_cyrillic_players(self, players: List[PlayerInfo]) -> List[PlayerInfo]:
        return [p for p in players if p.has_cyrillic]

    def get_player_role_in_run(self, players: List[PlayerInfo], name: str, realm: str) -> DungeonRole:
        player = next(
            (p for p in players if p.name.lower() == name.lower() and p.realm.lower() == realm.lower()),
            None
        )
        return player.role if player else DungeonRole.UNKNOWN
