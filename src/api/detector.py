class CyrillicDetector:
    """Виявлення кирилиці в тексті."""

    CYRILLIC_RANGES = [
        (0x0400, 0x04FF),
        (0x0500, 0x052F),
        (0x2DE0, 0x2DFF),
        (0xA640, 0xA69F),
    ]

    @classmethod
    def has_cyrillic(cls, text: str) -> bool:
        return any(
            any(start <= ord(char) <= end for start, end in cls.CYRILLIC_RANGES)
            for char in text
        )

    @classmethod
    def extract_cyrillic(cls, text: str) -> str:
        return ''.join(
            char for char in text
            if any(start <= ord(char) <= end for start, end in cls.CYRILLIC_RANGES)
        )

    @classmethod
    def cyrillic_percentage(cls, text: str) -> float:
        if not text:
            return 0.0
        cyrillic_count = sum(
            1 for char in text
            if any(start <= ord(char) <= end for start, end in cls.CYRILLIC_RANGES)
        )
        return cyrillic_count / len(text)
