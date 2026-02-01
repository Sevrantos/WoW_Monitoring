"""
Модуль стилів для Discord повідомлень.
Змінюй значення тут для кастомізації вигляду бота.
"""

from dataclasses import dataclass
from typing import Optional


@dataclass
class EmbedColors:
    """Кольори для embed повідомлень (hex формат)."""
    ONLINE = 0x5865F2       # Discord blurple - статус онлайн
    OFFLINE = 0xED4245      # Червоний - статус офлайн
    WARNING_1 = 0xFEE75C    # Жовтий - перше попередження
    WARNING_2 = 0xFFA500    # Оранжевий - друге попередження
    WARNING_3 = 0xED4245    # Червоний - третє попередження
    INFO = 0x5865F2         # Синій - інформаційні повідомлення
    SUCCESS = 0x57F287      # Зелений - успіх


@dataclass
class EmbedEmoji:
    """
    Emoji для повідомлень.
    
    Для кастомних Discord emoji використовуй формат:
    "<:назва:ID>" - наприклад "<:tank:123456789>"
    
    Щоб отримати ID кастомного emoji:
    1. Напиши в Discord: \:назва_emoji:
    2. Отримаєш: <:назва:123456789>
    """
    # Статуси
    ONLINE = "🟢"
    OFFLINE = "🔴"
    
    # Ролі в данжі
    TANK = "🛡️"
    HEALER = "💚"
    DPS = "⚔️"
    UNKNOWN = "❓"
    
    # Попередження
    WARNING = "⚠️"
    WARNING_1 = "⚠️"
    WARNING_2 = "🔶"
    WARNING_3 = "🔴"
    
    # Інші
    GUILD = "🛡️"
    MEMBERS = "👥"
    INCIDENT = "🚨"
    DUNGEON = "🏰"
    TIME = "📅"
    LINK = "🔗"
    CHECK = "✅"
    CLOCK = "⏰"
    SEARCH = "🔍"
    PLAYER = "👤"
    CYRILLIC = "🔴"


@dataclass 
class EmbedImages:
    """URL картинок для embed повідомлень."""
    # Thumbnail (маленька картинка справа вгорі)
    THUMBNAIL = "https://media.discordapp.net/attachments/1466390378063204501/1467204200365690911/de5e6cdc798fd78f7597adc3594d0057.jpg?ex=697f87e4&is=697e3664&hm=ea60d5841713023db63d93c7a595cc82785ca157c9d42ebf11755490f9b5a8df&=&format=webp"
    
    # Іконка в footer
    FOOTER_ICON = "https://flagcdn.com/48x36/ua.png"
    
    # Банер (велика картинка внизу) - опціонально
    BANNER: Optional[str] = None


@dataclass
class EmbedTexts:
    """Тексти для повідомлень (легко перекладати/міняти)."""
    # Статус
    STATUS_TITLE = "Guild Monitor: {guild_name}"
    STATUS_DESCRIPTION = "Автоматичний моніторинг гільдії на предмет гри з кирилицею"
    STATUS_ONLINE = "Онлайн"
    STATUS_OFFLINE = "Офлайн"
    
    # Поля статусу
    FIELD_STATUS = "Статус:"
    FIELD_MEMBERS = "Членів гільдії:"
    FIELD_INCIDENTS_TODAY = "Інцидентів сьогодні:"
    FIELD_LAST_CHECK = "Остання перевірка:"
    FIELD_NEXT_CHECK = "Наступна перевірка:"
    FIELD_TOTAL_CHECKS = "Всього перевірок:"
    
    # Інцидент
    INCIDENT_TITLE = "Виявлено порушення!"
    INCIDENT_DESCRIPTION = "Член гільдії **{member_name}** грав з гравцями з кирилицею в ніках."
    
    # Поля інциденту
    FIELD_OFFENDER = "Порушник"
    FIELD_ROLE = "Роль"
    FIELD_WARNING = "Попередження"
    FIELD_DUNGEON = "Данж"
    FIELD_DATETIME = "Час"
    FIELD_LINK = "Посилання"
    FIELD_CYRILLIC_PLAYERS = "Гравці з кирилицею"
    
    # Footer
    FOOTER_TEXT = "🇺🇦 Слава Україні! | Оновлено: {timestamp} (UTC)"
    FOOTER_SIMPLE = "WoW Guild Monitor | Слава Україні! 🇺🇦"
    
    # Час
    TIME_JUST_NOW = "Щойно"
    TIME_MINUTES_AGO = "{minutes} хв тому"
    TIME_HOURS_AGO = "{hours} год тому"
    TIME_IN_MINUTES = "через {minutes} хв {seconds} сек"
    TIME_IN_SECONDS = "через {seconds} сек"
    TIME_WAITING = "Очікує..."
    TIME_NONE = "—"


class BotStyle:
    """
    Головний клас стилів.
    Імпортуй цей клас для доступу до всіх налаштувань.
    
    Приклад використання:
        from styles import BotStyle
        
        color = BotStyle.colors.ONLINE
        emoji = BotStyle.emoji.TANK
        text = BotStyle.texts.STATUS_TITLE.format(guild_name="My Guild")
    """
    colors = EmbedColors()
    emoji = EmbedEmoji()
    images = EmbedImages()
    texts = EmbedTexts()


# Для зручності - прямий доступ
STYLE = BotStyle()
