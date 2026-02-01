"""
Модуль для роботи з Raider.IO API.
Отримує інформацію про гільдію, її членів та їхні M+ прогони.
"""

import re
import logging
from datetime import datetime
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass, field

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .models import GuildMember, DungeonRun, DungeonRole


logger = logging.getLogger(__name__)


# Регулярний вираз для визначення кирилиці в ніках
CYRILLIC_PATTERN = re.compile(r'[\u0400-\u04FF]')


@dataclass
class PlayerInfo:
    """Інформація про гравця з Raider.IO."""
    name: str
    realm: str
    region: str
    role: DungeonRole
    character_class: str = ""
    spec: str = ""
    
    @property
    def has_cyrillic(self) -> bool:
        """Перевіряє, чи містить нік кирилицю."""
        return bool(CYRILLIC_PATTERN.search(self.name))
    
    @property
    def profile_url(self) -> str:
        """Генерує URL профілю на Raider.IO."""
        return f"https://raider.io/characters/{self.region}/{self.realm}/{self.name}"


class RaiderIOClient:
    """
    Клієнт для роботи з Raider.IO API.
    Документація API: https://raider.io/api
    """
    
    BASE_URL = "https://raider.io/api/v1"
    
    def __init__(self, timeout: int = 30, max_retries: int = 3):
        """
        Ініціалізує клієнт з налаштуваннями для HTTP запитів.
        
        Args:
            timeout: Таймаут запитів у секундах
            max_retries: Максимальна кількість повторних спроб
        """
        self.timeout = timeout
        self.session = self._create_session(max_retries)
        
    def _create_session(self, max_retries: int) -> requests.Session:
        """
        Створює сесію з налаштуваннями retry.
        
        Args:
            max_retries: Кількість повторних спроб
            
        Returns:
            requests.Session: Налаштована сесія
        """
        session = requests.Session()
        
        # Налаштування retry стратегії
        retry_strategy = Retry(
            total=max_retries,
            backoff_factor=0.5,  # Чекати 1, 2, 4 секунди між спробами
            status_forcelist=[429, 500, 502, 503, 504],  # Повторювати при цих кодах
            allowed_methods=["GET"]
        )
        
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        
        # User-Agent для ідентифікації
        session.headers.update({
            'User-Agent': 'WoW-Guild-Monitor/1.0 (Discord Bot)'
        })
        
        return session
    
    def _make_request(self, endpoint: str, params: Dict = None, silent_errors: bool = False) -> Optional[Dict]:
        """
        Виконує GET запит до API.
        
        Args:
            endpoint: Шлях до endpoint'у
            params: Параметри запиту
            silent_errors: Якщо True, не логувати 400/404 помилки (для персонажів без профілю)
            
        Returns:
            Optional[Dict]: JSON відповідь або None при помилці
        """
        url = f"{self.BASE_URL}/{endpoint}"
        
        try:
            response = self.session.get(url, params=params, timeout=self.timeout)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as e:
            # 400/404 - персонаж не знайдений (тихо пропускаємо)
            if response.status_code in (400, 404) and silent_errors:
                pass  # Тихо ігноруємо - це нормально для неактивних гравців
            else:
                logger.error(f"Помилка запиту до {url}: {e}")
            return None
        except requests.exceptions.RequestException as e:
            if not silent_errors:
                logger.error(f"Помилка запиту до {url}: {e}")
            return None
    
    def get_guild_roster(self, guild_name: str, realm: str, region: str) -> List[GuildMember]:
        """
        Отримує список членів гільдії.
        
        Args:
            guild_name: Назва гільдії
            realm: Сервер
            region: Регіон (eu, us, kr, tw)
            
        Returns:
            List[GuildMember]: Список членів гільдії
        """
        params = {
            'region': region,
            'realm': realm,
            'name': guild_name,
            'fields': 'members'
        }
        
        data = self._make_request('guilds/profile', params)
        
        if not data or 'members' not in data:
            logger.warning(f"Не вдалося отримати ростер гільдії {guild_name}")
            return []
        
        # List comprehension для перетворення даних API у об'єкти GuildMember
        members = [
            GuildMember(
                name=member['character']['name'],
                realm=member['character']['realm'],
                class_name=member['character'].get('class', ''),
                raider_io_url=f"https://raider.io/characters/{region}/{realm}/{member['character']['name']}"
            )
            for member in data['members']
            if member.get('character')  # Фільтруємо записи без даних про персонажа
        ]
        
        logger.info(f"Отримано {len(members)} членів гільдії {guild_name}")
        return members
    
    def get_character_recent_runs(
        self, 
        name: str, 
        realm: str, 
        region: str
    ) -> List[DungeonRun]:
        """
        Отримує останні M+ прогони персонажа.
        
        Args:
            name: Ім'я персонажа
            realm: Сервер
            region: Регіон
            
        Returns:
            List[DungeonRun]: Список прогонів
        """
        params = {
            'region': region,
            'realm': realm,
            'name': name,
            'fields': 'mythic_plus_recent_runs'
        }
        
        # silent_errors=True - тихо пропускаємо персонажів без M+ профілю
        data = self._make_request('characters/profile', params, silent_errors=True)
        
        if not data or 'mythic_plus_recent_runs' not in data:
            return []
        
        runs = []
        for run_data in data['mythic_plus_recent_runs']:
            try:
                run = DungeonRun(
                    dungeon_name=run_data.get('dungeon', ''),
                    mythic_level=run_data.get('mythic_level', 0),
                    completed_at=datetime.fromisoformat(
                        run_data.get('completed_at', '').replace('Z', '+00:00')
                    ) if run_data.get('completed_at') else datetime.utcnow(),
                    score=run_data.get('score', 0.0),
                    url=run_data.get('url', ''),
                    affixes=[a.get('name', '') for a in run_data.get('affixes', [])]
                )
                runs.append(run)
            except (ValueError, KeyError) as e:
                logger.warning(f"Помилка парсингу рану: {e}")
                continue
                
        return runs
    
    def get_run_details(self, run_url: str) -> Optional[Tuple[DungeonRun, List[PlayerInfo]]]:
        """
        Отримує детальну інформацію про прогін, включаючи склад групи.
        
        Args:
            run_url: URL прогону на Raider.IO
            
        Returns:
            Optional[Tuple[DungeonRun, List[PlayerInfo]]]: 
                Кортеж (прогін, список гравців) або None
        """
        # Витягуємо season, id з URL для API запиту
        # Формат URL: https://raider.io/mythic-plus-runs/season-tww-1/12345-14-the-stonevault
        match = re.search(r'/mythic-plus-runs/([\w-]+)/(\d+)', run_url)
        
        if not match:
            logger.warning(f"Не вдалося розпарсити URL рану: {run_url}")
            return None
        
        season = match.group(1)
        run_id = match.group(2)
        
        params = {
            'season': season,
            'id': run_id
        }
        
        data = self._make_request('mythic-plus/run-details', params)
        
        if not data:
            return None
        
        # Парсимо інформацію про прогін
        try:
            run = DungeonRun(
                dungeon_name=data.get('dungeon', {}).get('name', ''),
                mythic_level=data.get('mythic_level', 0),
                completed_at=datetime.fromisoformat(
                    data.get('completed_at', '').replace('Z', '+00:00')
                ) if data.get('completed_at') else datetime.utcnow(),
                score=data.get('score', 0.0),
                url=run_url,
                affixes=[a.get('name', '') for a in data.get('affixes', [])]
            )
        except (ValueError, KeyError) as e:
            logger.error(f"Помилка парсингу деталей рану: {e}")
            return None
        
        # Парсимо склад групи
        players = []
        roster = data.get('roster', [])
        
        for player_data in roster:
            character = player_data.get('character', {})
            
            # Визначаємо роль гравця
            role_str = player_data.get('role', 'dps').lower()
            role = {
                'tank': DungeonRole.TANK,
                'healer': DungeonRole.HEALER,
                'dps': DungeonRole.DPS
            }.get(role_str, DungeonRole.UNKNOWN)
            
            player = PlayerInfo(
                name=character.get('name', ''),
                realm=character.get('realm', {}).get('name', '') if isinstance(character.get('realm'), dict) else character.get('realm', ''),
                region=character.get('region', {}).get('short_name', '') if isinstance(character.get('region'), dict) else character.get('region', ''),
                role=role,
                character_class=character.get('class', {}).get('name', '') if isinstance(character.get('class'), dict) else character.get('class', ''),
                spec=character.get('spec', {}).get('name', '') if isinstance(character.get('spec'), dict) else character.get('spec', '')
            )
            players.append(player)
        
        return run, players
    
    def find_cyrillic_players(self, players: List[PlayerInfo]) -> List[PlayerInfo]:
        """
        Знаходить гравців з кирилицею в ніках.
        Використовує list comprehension для фільтрації.
        
        Args:
            players: Список гравців
            
        Returns:
            List[PlayerInfo]: Гравці з кириличними ніками
        """
        return [player for player in players if player.has_cyrillic]
    
    def get_player_role_in_run(
        self, 
        players: List[PlayerInfo], 
        player_name: str, 
        player_realm: str
    ) -> DungeonRole:
        """
        Знаходить роль конкретного гравця в групі.
        
        Args:
            players: Список всіх гравців в групі
            player_name: Ім'я шуканого гравця
            player_realm: Сервер шуканого гравця
            
        Returns:
            DungeonRole: Роль гравця
        """
        # Використовуємо next() з генератором для пошуку
        matching_player = next(
            (p for p in players 
             if p.name.lower() == player_name.lower() 
             and p.realm.lower() == player_realm.lower()),
            None
        )
        
        return matching_player.role if matching_player else DungeonRole.UNKNOWN


class CyrillicDetector:
    """
    Допоміжний клас для виявлення кирилиці.
    Підтримує різні режими перевірки.
    """
    
    # Діапазони кирилиці в Unicode
    CYRILLIC_RANGES = [
        (0x0400, 0x04FF),  # Основна кирилиця
        (0x0500, 0x052F),  # Розширена кирилиця
        (0x2DE0, 0x2DFF),  # Розширена кирилиця-A
        (0xA640, 0xA69F),  # Розширена кирилиця-B
    ]
    
    @classmethod
    def has_cyrillic(cls, text: str) -> bool:
        """
        Перевіряє, чи містить текст кириличні символи.
        
        Args:
            text: Текст для перевірки
            
        Returns:
            bool: True якщо містить кирилицю
        """
        return any(
            any(start <= ord(char) <= end for start, end in cls.CYRILLIC_RANGES)
            for char in text
        )
    
    @classmethod
    def extract_cyrillic(cls, text: str) -> str:
        """
        Витягує тільки кириличні символи з тексту.
        
        Args:
            text: Вхідний текст
            
        Returns:
            str: Тільки кириличні символи
        """
        return ''.join(
            char for char in text
            if any(start <= ord(char) <= end for start, end in cls.CYRILLIC_RANGES)
        )
    
    @classmethod
    def cyrillic_percentage(cls, text: str) -> float:
        """
        Обчислює відсоток кириличних символів у тексті.
        
        Args:
            text: Текст для аналізу
            
        Returns:
            float: Відсоток від 0.0 до 1.0
        """
        if not text:
            return 0.0
            
        cyrillic_count = sum(
            1 for char in text
            if any(start <= ord(char) <= end for start, end in cls.CYRILLIC_RANGES)
        )
        
        return cyrillic_count / len(text)
