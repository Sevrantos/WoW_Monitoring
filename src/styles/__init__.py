from src.styles.colors import EmbedColors
from src.styles.emoji import EmbedEmoji
from src.styles.images import EmbedImages
from src.styles.texts import EmbedTexts


class BotStyle:
    colors = EmbedColors()
    emoji = EmbedEmoji()
    images = EmbedImages()
    texts = EmbedTexts()


STYLE = BotStyle()
