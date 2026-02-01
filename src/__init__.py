"""
WoW Guild Monitor - Моніторинг гільдії на предмет гри з гравцями з кирилицею.

Цей пакет надає інструменти для:
- Отримання даних про гільдію з Raider.IO
- Виявлення гравців з кирилицею в ніках
- Discord бот з slash командами та сповіщеннями
- Зберігання історії інцидентів у PostgreSQL
"""

# Базові імпорти (без циклічних залежностей)
from .config import AppConfig, load_config
from .models import Incident, GuildMember, DungeonRole, WarnLevel

# Ці імпорти доступні при явному зверненні
# from .monitor import GuildMonitor, IncidentAnalyzer
# from .discord_notifier import GuildMonitorBot, IncidentEmbed, MonitorCommands
# from .raider_io import RaiderIOClient, CyrillicDetector


__version__ = "1.0.0"
__author__ = "Guild Monitor Team"

__all__ = [
    "AppConfig",
    "load_config",
    "Incident",
    "GuildMember",
    "DungeonRole",
    "WarnLevel",
]
