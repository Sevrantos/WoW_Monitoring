"""
Головний модуль моніторингу гільдії.
Координує роботу всіх компонентів системи.
"""

import re
import logging
import time
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Tuple

from .config import AppConfig
from .database import (
    DatabaseManager,
    GuildMemberRepository,
    IncidentRepository,
    CheckedRunRepository
)
from .raider_io import RaiderIOClient, PlayerInfo, CyrillicDetector
from .models import GuildMember, Incident, DungeonRole, WarnLevel


logger = logging.getLogger(__name__)


class GuildMonitor:
    """
    Головний клас моніторингу гільдії.
    Об'єднує всі компоненти та координує їх роботу.
    """
    
    def __init__(self, config: AppConfig):
        """
        Ініціалізує монітор з конфігурацією.
        
        Args:
            config: Конфігурація додатку
        """
        self.config = config
        
        # Ініціалізація компонентів
        self.db_manager = DatabaseManager(config.database)
        self.raider_io = RaiderIOClient()
        
        # Репозиторії
        self.member_repo: Optional[GuildMemberRepository] = None
        self.incident_repo: Optional[IncidentRepository] = None
        self.checked_run_repo: Optional[CheckedRunRepository] = None
        
        # Стан
        self._running = False
        self._last_roster_update = None
        
        # Callback для real-time сповіщень
        self._incident_callback = None
        self._event_loop = None
        
    def set_incident_callback(self, callback, loop):
        """
        Встановлює callback для відправки сповіщень в реальному часі.
        
        Args:
            callback: Async функція яка приймає Incident
            loop: asyncio event loop для виклику async callback
        """
        self._incident_callback = callback
        self._event_loop = loop
        
    def _notify_incident(self, incident: Incident) -> bool:
        """
        Викликає callback для сповіщення про інцидент.
        Безпечно викликає async функцію з синхронного коду.
        """
        if not self._incident_callback or not self._event_loop:
            return False
            
        try:
            import asyncio
            future = asyncio.run_coroutine_threadsafe(
                self._incident_callback(incident),
                self._event_loop
            )
            # Чекаємо результат з таймаутом
            result = future.result(timeout=10)
            return result
        except Exception as e:
            logger.error(f"Помилка відправки сповіщення: {e}")
            return False
        
    def initialize(self) -> None:
        """Ініціалізує всі компоненти системи."""
        logger.info("Ініціалізація Guild Monitor...")
        
        # Підключення до бази даних
        self.db_manager.connect()
        self.db_manager.init_database()
        
        # Ініціалізація репозиторіїв
        self.member_repo = GuildMemberRepository(self.db_manager)
        self.incident_repo = IncidentRepository(self.db_manager)
        self.checked_run_repo = CheckedRunRepository(self.db_manager)
        
        logger.info("Guild Monitor ініціалізовано успішно")
        
    def shutdown(self) -> None:
        """Коректно завершує роботу системи."""
        logger.info("Завершення роботи Guild Monitor...")
        self._running = False
        self.db_manager.disconnect()
        logger.info("Guild Monitor завершено")
        
    def update_guild_roster(self) -> List[GuildMember]:
        """
        Оновлює список членів гільдії з Raider.IO.
        
        Returns:
            List[GuildMember]: Оновлений список членів
        """
        logger.info(f"Оновлення ростеру гільдії {self.config.guild.name}...")
        
        # Отримуємо ростер з Raider.IO
        members = self.raider_io.get_guild_roster(
            self.config.guild.name,
            self.config.guild.realm,
            self.config.guild.region
        )
        
        # Зберігаємо/оновлюємо в базі даних з list comprehension
        saved_members = [
            self.member_repo.create_or_update(member)
            for member in members
        ]
        
        self._last_roster_update = datetime.utcnow()
        logger.info(f"Ростер оновлено: {len(saved_members)} членів гільдії")
        
        return saved_members
    
    def _clean_character_name(self, name: str) -> str:
        """
        Очищає ім'я персонажа від Battle.net ID суфіксу.
        Наприклад: "Anteldruid-290047736" -> "Anteldruid"
        
        Args:
            name: Оригінальне ім'я
            
        Returns:
            str: Очищене ім'я
        """
        # Видаляємо суфікс типу -123456789 (тільки якщо це числа після дефіса)
        cleaned = re.sub(r'-\d{6,}$', '', name)
        return cleaned
    
    def check_member_runs(self, member: GuildMember) -> List[Incident]:

        incidents = []
        
        # Очищаємо ім'я від можливого Battle.net ID
        clean_name = self._clean_character_name(member.name)
        
        # Якщо ім'я було очищено (містило Battle.net ID), логуємо це
        if clean_name != member.name:
            logger.debug(f"Очищено ім'я: {member.name} -> {clean_name}")
        
        # Отримуємо останні прогони
        try:
            runs = self.raider_io.get_character_recent_runs(
                clean_name,
                member.realm,
                self.config.guild.region
            )
        except Exception as e:
            logger.warning(f"Не вдалося отримати рани для {clean_name}: {e}")
            return []  # Тепер return всередині except блоку
        
        # Якщо ранів немає - повертаємо пустий список
        if not runs:
            return []
        
        # Визначаємо дату, до якої перевіряємо рани
        cutoff_date = datetime.now(timezone.utc) - timedelta(days=self.config.check_days_back)
        
        for run in runs:
            # Фільтруємо по даті - пропускаємо старі рани
            if run.completed_at and run.completed_at < cutoff_date:
                logger.debug(f"Пропускаємо старий ран: {run.dungeon_name} від {run.completed_at}")
                continue
            
            # Перевіряємо, чи вже оброблений цей ран
            if self.checked_run_repo.is_checked(run.url):
                continue
                
            # Отримуємо деталі рану з групою
            run_details = self.raider_io.get_run_details(run.url)
            
            if not run_details:
                continue
                
            detailed_run, players = run_details
            
            # Шукаємо гравців з кирилицею (використовуємо list comprehension)
            cyrillic_players = [
                player for player in players
                if CyrillicDetector.has_cyrillic(player.name)
            ]
            
            # Якщо знайдено гравців з кирилицею
            if cyrillic_players:
                # Визначаємо роль нашого гравця
                member_role = self.raider_io.get_player_role_in_run(
                    players, 
                    clean_name, 
                    member.realm
                )
                
                # Визначаємо рівень попередження
                warn_count = self.incident_repo.get_warn_count(member.id)
                warn_level = self._determine_warn_level(warn_count)
                
                # Створюємо запис про інцидент
                incident = Incident(
                    guild_member_id=member.id,
                    guild_member_name=member.name,
                    detected_at=datetime.utcnow(),
                    dungeon_completed_at=detailed_run.completed_at,
                    dungeon_name=detailed_run.dungeon_name,
                    dungeon_level=detailed_run.mythic_level,
                    russian_players=[
                        {
                            "name": p.name,
                            "realm": p.realm,
                            "role": p.role.value,
                            "class": p.character_class,
                            "profile_url": p.profile_url
                        }
                        for p in cyrillic_players
                    ],
                    role=member_role,
                    raider_io_run_url=run.url,
                    warn_level=warn_level
                )
                
                # Зберігаємо в базу
                saved_incident = self.incident_repo.create(incident)
                incidents.append(saved_incident)
                
                logger.warning(
                    f"🚨 ІНЦИДЕНТ: {member.name} грав з {len(cyrillic_players)} "
                    f"гравцями з кирилицею в {detailed_run.dungeon_name} +{detailed_run.mythic_level}"
                )
                
                # ОДРАЗУ відправляємо сповіщення в Discord
                if self._notify_incident(saved_incident):
                    self.incident_repo.mark_as_notified(saved_incident.id)
                    logger.info(f"✅ Сповіщення відправлено для інциденту #{saved_incident.id}")
            
            # Позначаємо ран як оброблений
            self.checked_run_repo.mark_as_checked(run.url)
            
        return incidents
     
    def _determine_warn_level(self, current_warn_count: int) -> WarnLevel:
        """
        Визначає рівень попередження на основі кількості попередніх.
        
        Args:
            current_warn_count: Поточна кількість попереджень
            
        Returns:
            WarnLevel: Рівень попередження
        """
        if current_warn_count >= 2:
            return WarnLevel.THIRD
        elif current_warn_count == 1:
            return WarnLevel.SECOND
        else:
            return WarnLevel.FIRST
    
    def process_incidents(self, incidents: List[Incident]) -> List[Incident]:
        """
        Обробляє виявлені інциденти.
        Повертає список необроблених інцидентів для подальшої обробки ботом.
        
        Args:
            incidents: Список інцидентів для обробки
            
        Returns:
            List[Incident]: Список інцидентів, які потребують нотифікації
        """
        # Повертаємо тільки ті інциденти, про які ще не було сповіщення
        # Нотифікації тепер обробляються асинхронно в main.py через Discord бота
        unnotified = [incident for incident in incidents if not incident.notified]
        
        if unnotified:
            logger.info(f"Знайдено {len(unnotified)} інцидентів для сповіщення")
        
        return unnotified
    
    def run_single_check(self) -> Tuple[int, int]:
        """
        Виконує одну ітерацію перевірки.
        
        Returns:
            Tuple[int, int]: (кількість перевірених членів, кількість інцидентів)
        """
        logger.info("🔍 Запуск перевірки...")
        
        # Оновлюємо ростер кожні 6 годин
        if (not self._last_roster_update or 
            datetime.utcnow() - self._last_roster_update > timedelta(hours=6)):
            self.update_guild_roster()
        
        # Отримуємо всіх членів гільдії
        members = self.member_repo.get_all()
        total_members = len(members)
        
        all_incidents = []
        members_checked = 0
        members_with_runs = 0
        
        # Прогрес-логування кожні 10%
        progress_step = max(1, total_members // 10)
        
        for i, member in enumerate(members):
            try:
                incidents = self.check_member_runs(member)
                all_incidents.extend(incidents)
                members_checked += 1
                
                if incidents:
                    members_with_runs += 1
                
                # Логуємо прогрес кожні 10%
                if (i + 1) % progress_step == 0 or i == total_members - 1:
                    percent = int((i + 1) / total_members * 100)
                    logger.info(
                        f"📊 Прогрес: {i + 1}/{total_members} ({percent}%) | "
                        f"Інцидентів: {len(all_incidents)}"
                    )
                
                # Невелика затримка між запитами
                time.sleep(0.5)
                
            except Exception as e:
                logger.error(f"❌ Помилка при перевірці {member.name}: {e}")
                continue
        
        logger.info(
            f"✅ Перевірка завершена: {members_checked} членів, "
            f"{len(all_incidents)} нових інцидентів"
        )
        
        return members_checked, len(all_incidents)
    
    def run(self) -> None:
        """
        Запускає безперервний моніторинг (синхронний режим).
        Використовується тільки для режиму --once або тестування.
        Для роботи з Discord ботом використовуйте main.py.
        """
        self._running = True
        
        # Ініціалізація
        self.initialize()
        
        # Оновлюємо ростер при старті
        members = self.update_guild_roster()
        
        logger.info(
            f"Guild Monitor запущено. Інтервал перевірки: {self.config.check_interval} сек"
        )
        logger.info(f"Знайдено {len(members)} членів гільдії")
        
        try:
            while self._running:
                try:
                    self.run_single_check()
                except Exception as e:
                    logger.error(f"Помилка під час перевірки: {e}")
                
                # Чекаємо до наступної перевірки
                logger.info(f"Наступна перевірка через {self.config.check_interval} сек")
                time.sleep(self.config.check_interval)
                
        except KeyboardInterrupt:
            logger.info("Отримано сигнал завершення")
        finally:
            self.shutdown()


class IncidentAnalyzer:
    """
    Клас для аналізу інцидентів та генерації звітів.
    """
    
    def __init__(self, incident_repo: IncidentRepository, member_repo: GuildMemberRepository):
        """
        Args:
            incident_repo: Репозиторій інцидентів
            member_repo: Репозиторій членів гільдії
        """
        self.incident_repo = incident_repo
        self.member_repo = member_repo
    
    def get_top_offenders(self, limit: int = 10) -> List[Tuple[str, int]]:
        """
        Отримує топ порушників за кількістю інцидентів.
        
        Args:
            limit: Максимальна кількість записів
            
        Returns:
            List[Tuple[str, int]]: Список (ім'я, кількість інцидентів)
        """
        # Отримуємо всіх членів та їхні інциденти
        members = self.member_repo.get_all()
        
        # Підраховуємо інциденти для кожного члена з list comprehension
        offender_stats = [
            (member.name, len(self.incident_repo.get_member_incidents(member.id)))
            for member in members
        ]
        
        # Фільтруємо тих, хто має інциденти, та сортуємо
        offender_stats = [
            (name, count) for name, count in offender_stats if count > 0
        ]
        offender_stats.sort(key=lambda x: x[1], reverse=True)
        
        return offender_stats[:limit]
    
    def get_statistics(self, days: int = 30) -> dict:
        """
        Отримує статистику за вказаний період.
        
        Args:
            days: Кількість днів для аналізу
            
        Returns:
            dict: Словник зі статистикою
        """
        incidents = self.incident_repo.get_recent_incidents(days=days)
        
        if not incidents:
            return {
                "total_incidents": 0,
                "unique_offenders": 0,
                "by_warn_level": {},
                "by_role": {},
                "by_dungeon": {}
            }
        
        # Статистика з використанням list comprehension та словників
        return {
            "total_incidents": len(incidents),
            "unique_offenders": len(set(i.guild_member_name for i in incidents)),
            "by_warn_level": {
                level.name: len([i for i in incidents if i.warn_level == level])
                for level in WarnLevel
            },
            "by_role": {
                role.value: len([i for i in incidents if i.role == role])
                for role in DungeonRole
            },
            "by_dungeon": {
                dungeon: len([i for i in incidents if i.dungeon_name == dungeon])
                for dungeon in set(i.dungeon_name for i in incidents)
            }
        }
